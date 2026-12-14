#!/usr/bin/env python3
"""Tests for the portable package builder and its verifier.

These build a small fake package in a temporary directory: no network, no
download of the embeddable interpreter, nothing written outside the temp dir.

    python3 tests/test_packaging.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_spec = importlib.util.spec_from_file_location(
    "build_windows_portable", os.path.join(ROOT, "tools", "build_windows_portable.py"))
build_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_mod)


def make_stage(base: str, files: dict) -> str:
    stage = os.path.join(base, "ICTXMR")
    for rel, data in files.items():
        path = os.path.join(stage, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
    return stage


def make_package_zip(base: str, files: dict, out_name: str = "pkg.zip") -> str:
    """A package archive shaped like the real one: ICTXMR/<file>, plus BUILD-INFO.txt."""
    stage = make_stage(base, files)
    listing = build_mod.build_listing(stage)
    info = {"app": "ICTXMR test", "content_sha256": build_mod.content_hash(listing)}
    with open(os.path.join(stage, "BUILD-INFO.txt"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(info, indent=2) + "\n\nfiles (sha256, path):\n")
        for rel, file_sha in listing:
            fh.write("%s  %s\n" % (file_sha, rel))
    out = os.path.join(base, out_name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _dirs, names in os.walk(stage):
            for name in sorted(names):
                path = os.path.join(dirpath, name)
                zf.write(path, build_mod.posix_rel(path, base))
    return out


class TestListing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_paths_use_forward_slashes_on_every_platform(self):
        """This is the check that keeps the content hash from depending on the OS.

        os.path.relpath writes backslashes on Windows. Before the fix that went
        into the manifest, so the same commit gave a different content hash on
        Windows and on Linux.
        """
        stage = make_stage(self.tmp, {"runtime/python.exe": b"x", "panel.py": b"y"})
        listing = build_mod.build_listing(stage)
        self.assertTrue(listing)
        for rel, _sha in listing:
            self.assertNotIn("\\", rel, "backslash in manifest path: %r" % rel)
        self.assertIn("runtime/python.exe", [rel for rel, _sha in listing])

    def test_build_info_is_not_part_of_its_own_hash(self):
        stage = make_stage(self.tmp, {"panel.py": b"y", "BUILD-INFO.txt": b"{}"})
        self.assertEqual([rel for rel, _sha in build_mod.build_listing(stage)], ["panel.py"])

    def test_pycache_is_skipped(self):
        stage = make_stage(self.tmp, {"panel.py": b"y", "xmrpanel/__pycache__/a.pyc": b"z"})
        self.assertEqual([rel for rel, _sha in build_mod.build_listing(stage)], ["panel.py"])

    def test_content_hash_is_order_independent(self):
        listing = [("b", "2"), ("a", "1")]
        self.assertEqual(build_mod.content_hash(listing), build_mod.content_hash(list(reversed(listing))))

    def test_content_hash_changes_with_a_file(self):
        one = build_mod.content_hash([("a", "1")])
        two = build_mod.content_hash([("a", "2")])
        self.assertNotEqual(one, two)

    def test_content_hash_matches_a_hand_computed_value(self):
        listing = [("panel.py", hashlib.sha256(b"y").hexdigest())]
        expected = hashlib.sha256(("%s  panel.py\n" % hashlib.sha256(b"y").hexdigest()).encode()).hexdigest()
        self.assertEqual(build_mod.content_hash(listing), expected)


class TestVerifier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_clean_package_verifies(self):
        zf = make_package_zip(self.tmp, {"panel.py": b"y", "runtime/python.exe": b"x"})
        self.assertEqual(build_mod.verify_zip(zf, quiet=True), 0)

    def test_expected_hash_is_enforced(self):
        zf = make_package_zip(self.tmp, {"panel.py": b"y"})
        listing = build_mod.build_listing(os.path.join(self.tmp, "ICTXMR"))
        good = build_mod.content_hash(listing)
        self.assertEqual(build_mod.verify_zip(zf, good, quiet=True), 0)
        self.assertEqual(build_mod.verify_zip(zf, "0" * 64, quiet=True), 1)

    def test_build_info_with_crlf_is_read(self):
        """The manifest was written with CRLF on Windows, and a verifier that split
        on LF alone read nothing and reported a match it had never checked."""
        zf = make_package_zip(self.tmp, {"panel.py": b"y"})
        rewritten = os.path.join(self.tmp, "crlf.zip")
        with zipfile.ZipFile(zf) as src, zipfile.ZipFile(rewritten, "w") as dst:
            for item in src.infolist():
                data = src.read(item.filename)
                if item.filename.endswith("BUILD-INFO.txt"):
                    data = data.replace(b"\n", b"\r\n")
                dst.writestr(item, data)
        listing = build_mod.build_listing(os.path.join(self.tmp, "ICTXMR"))
        expected = build_mod.content_hash(listing)
        self.assertEqual(build_mod.verify_zip(rewritten, expected, quiet=True), 0)

    def test_package_without_build_info_is_refused(self):
        out = os.path.join(self.tmp, "no-manifest.zip")
        with zipfile.ZipFile(out, "w") as zf:
            zf.writestr("ICTXMR/panel.py", b"y")
        self.assertEqual(build_mod.verify_zip(out, quiet=True), 1)

    def test_unreadable_build_info_is_refused(self):
        out = os.path.join(self.tmp, "bad-manifest.zip")
        with zipfile.ZipFile(out, "w") as zf:
            zf.writestr("ICTXMR/panel.py", b"y")
            zf.writestr("ICTXMR/BUILD-INFO.txt", b"not json at all\n")
        self.assertEqual(build_mod.verify_zip(out, quiet=True), 1)

    def test_altered_package_is_refused(self):
        zf = make_package_zip(self.tmp, {"panel.py": b"y"})
        tampered = os.path.join(self.tmp, "tampered.zip")
        with zipfile.ZipFile(zf) as src, zipfile.ZipFile(tampered, "w") as dst:
            for item in src.infolist():
                data = src.read(item.filename)
                if item.filename.endswith("panel.py"):
                    data = b"not the same bytes"
                dst.writestr(item, data)
        self.assertEqual(build_mod.verify_zip(tampered, quiet=True), 1)


class TestPinnedRuntime(unittest.TestCase):
    def test_python_archive_is_pinned_to_a_sha256(self):
        self.assertRegex(build_mod.PY_SHA256, r"^[0-9a-f]{64}$")

    def test_version_comes_from_the_package_not_a_literal(self):
        self.assertRegex(build_mod.version_from_sources(), r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main(verbosity=2)
