#!/usr/bin/env python3
"""Build the portable Windows x64 package, or verify one that was already built.

Result: dist/ICTXMR-<version>-windows-x64-portable.zip containing

    ICTXMR/
      ICTXMR.cmd          double-click launcher (no installer, no admin rights)
      START-HERE.txt      four lines, Arabic and English
      panel.py
      xmrpanel/...
      README.md  LICENSE  THIRD-PARTY-NOTICES.md  BUILD-INFO.txt
      runtime/            official CPython embeddable amd64 runtime

plus dist/SHA256SUMS, one line per artifact, so a download can be checked with
`sha256sum -c SHA256SUMS`.

Nothing here needs Windows to build, and nothing is compiled: the package is a
copy of the Python sources plus the official embeddable interpreter.

    python3 tools/build_windows_portable.py
    python3 tools/build_windows_portable.py --verify-zip dist/ICTXMR-1.0.0-windows-x64-portable.zip

Two hashes are published, and they answer different questions:

  content_sha256  a hash of the package *contents*: every file path (always
                  written with forward slashes) and the SHA-256 of its bytes.
                  It is the same on every operating system, so it is the value
                  that shows the build is reproducible. It is recorded inside
                  BUILD-INFO.txt and printed by --verify-zip.
  SHA-256 of the .zip  the hash of the archive you actually downloaded. It is
                  what you check a download against. Two builds of the same
                  commit on the same runner image give the same bytes, but the
                  bytes can differ between operating systems because the zlib
                  that compresses the archive differs. The content hash is the
                  one that does not move.

See docs/BUILD-AND-VERIFY.md for the steps a stranger follows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY_VERSION = "3.12.8"
PY_URL = "https://www.python.org/ftp/python/%s/python-%s-embed-amd64.zip" % (PY_VERSION, PY_VERSION)
# Pinned so a changed or replaced interpreter archive stops the build instead of
# being packaged quietly. Override with --python-sha256 only when you have
# checked the new file against python.org yourself.
PY_SHA256 = "8d3f33be9eb810f23c102f08475af2854e50484b8e4e06275e937be61ce3d2fb"
UA = "ictxmr-build/1.0"
APP_FILES = ["panel.py", "README.md", "LICENSE", "THIRD-PARTY-NOTICES.md"]
APP_DIRS = ["xmrpanel"]
PACKAGE_DIR = "ICTXMR"
BUILD_INFO = "BUILD-INFO.txt"

START_HERE = """ICTXMR - portable Windows x64
================================
1. فك ضغط الملف في أي مكان (مش لازم تسطّب حاجة).
2. افتح المجلد واضغط دبل كليك على ICTXMR.cmd.
3. اللوحة هتفتح في المتصفح: حط عنوان محفظة مونيرو، دوس تسطيب XMRig، وبعدها تشغيل.

1. Unzip anywhere (nothing to install).
2. Double-click ICTXMR.cmd.
3. The panel opens in your browser: paste a Monero address, press Install XMRig, then Start.

محتاج إنترنت عشان ينزّل XMRig أول مرة ويقرأ سعر XMR وصعوبة الشبكة.
Internet is needed the first time for the XMRig download and for live price/difficulty.
"""

LAUNCHER = """@echo off
setlocal
cd /d "%~dp0"
title ICTXMR
echo ============================================================
echo  ICTXMR - Monero miner panel  ^|  created by Amr Hamdy
echo  The panel opens in your browser. Ctrl+C stops panel and miner.
echo ============================================================
echo.
"%~dp0runtime\\python.exe" "%~dp0panel.py" %*
echo.
echo ICTXMR stopped. Press any key to close this window.
pause >nul
"""


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: str) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as fh:
        shutil.copyfileobj(resp, fh)


def posix_rel(path: str, base: str) -> str:
    """A relative path that reads the same on every platform.

    os.path.relpath returns backslashes on Windows. Writing those into the
    manifest made the content hash depend on the operating system that built
    the package, which is exactly what the hash is supposed to rule out.
    """
    return os.path.relpath(path, base).replace(os.sep, "/")


def build_listing(stage: str) -> list:
    """[(relative path with forward slashes, sha256)] for every packaged file.

    BUILD-INFO.txt is left out: it records this list, so it cannot be part of
    the hash it carries.
    """
    listing = []
    for dirpath, dirnames, files in os.walk(stage):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for name in sorted(files):
            path = os.path.join(dirpath, name)
            rel = posix_rel(path, stage)
            if rel == BUILD_INFO:
                continue
            listing.append((rel, sha256(path)))
    return sorted(listing)


def content_hash(listing) -> str:
    """One hash over the package contents, independent of the operating system."""
    digest = hashlib.sha256()
    for rel, file_sha in sorted(listing):
        digest.update(("%s  %s\n" % (file_sha, rel)).encode("utf-8"))
    return digest.hexdigest()


def source_commit() -> str:
    try:
        out = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, timeout=15)
        if out.returncode == 0:
            commit = out.stdout.decode().strip()
            dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain"],
                                   capture_output=True, timeout=15).stdout.strip()
            return commit + (" (working tree had uncommitted changes)" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def version_from_sources() -> str:
    with open(os.path.join(ROOT, "xmrpanel", "__init__.py"), encoding="utf-8") as fh:
        init = fh.read()
    for line in init.splitlines():
        if line.startswith("__version__"):
            return line.split("=", 1)[1].strip().strip("\"'")
    return "0.0.0"


def build(out_dir: str, python_sha256: str = "") -> dict:
    version = version_from_sources()
    build_dir = os.path.join(ROOT, "build")
    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    py_zip = os.path.join(build_dir, os.path.basename(PY_URL))
    if not os.path.isfile(py_zip):
        print("downloading", PY_URL)
        download(PY_URL, py_zip)
    py_sha = sha256(py_zip)
    print("embeddable python %s sha256=%s" % (PY_VERSION, py_sha))
    expected_py = (python_sha256 or PY_SHA256).lower()
    if py_sha != expected_py:
        print("REFUSING: the interpreter archive does not match the pinned SHA-256 "
              "(got %s, expected %s)" % (py_sha, expected_py), file=sys.stderr)
        raise SystemExit(2)

    stage = os.path.join(build_dir, PACKAGE_DIR)
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    for name in APP_FILES:
        src = os.path.join(ROOT, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(stage, name))
    for name in APP_DIRS:
        shutil.copytree(os.path.join(ROOT, name), os.path.join(stage, name),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    runtime = os.path.join(stage, "runtime")
    os.makedirs(runtime)
    with zipfile.ZipFile(py_zip) as zf:
        for info in zf.infolist():
            if info.filename.startswith("/") or ".." in info.filename.split("/"):
                raise SystemExit("unexpected member in python zip: %s" % info.filename)
        zf.extractall(runtime)

    with open(os.path.join(stage, "ICTXMR.cmd"), "w", newline="\r\n", encoding="utf-8") as fh:
        fh.write(LAUNCHER)
    with open(os.path.join(stage, "START-HERE.txt"), "w", newline="\r\n", encoding="utf-8") as fh:
        fh.write(START_HERE)

    listing = build_listing(stage)
    content_sha = content_hash(listing)
    print("content sha256:", content_sha)

    info = {
        "app": "ICTXMR %s" % version,
        "created_by": "Amr Hamdy",
        "source_commit": source_commit(),
        "built_on": {"os": platform.system(), "arch": platform.machine(),
                     "python": platform.python_version()},
        "content_sha256": content_sha,
        "content_sha256_meaning": ("SHA-256 over every packaged path (forward slashes) and its file "
                                   "SHA-256, sorted. Same value on every operating system; excludes "
                                   "this file."),
        "zip_sha256_note": ("The .zip itself is listed in SHA256SUMS next to it. Its bytes can differ "
                            "between operating systems because zlib differs; the content hash above "
                            "does not."),
        "python_runtime": {"version": PY_VERSION, "source": PY_URL, "sha256": py_sha},
        "xmrig": "not bundled; downloaded at first run from the official release, SHA-256 verified",
    }
    with open(os.path.join(stage, BUILD_INFO), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(info, indent=2) + "\n\n")
        fh.write("files (sha256, path):\n")
        for rel, file_sha in listing:
            fh.write("%s  %s\n" % (file_sha, rel))

    out = os.path.join(out_dir, "ICTXMR-%s-windows-x64-portable.zip" % version)
    if os.path.exists(out):
        os.remove(out)
    # Deterministic archive: fixed timestamps, fixed entry order and no build
    # clock, so the same sources give the same archive on the same platform.
    fixed_time = (2026, 1, 1, 0, 0, 0)
    entries = []
    for dirpath, dirnames, files in os.walk(stage):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for name in files:
            path = os.path.join(dirpath, name)
            entries.append((posix_rel(path, os.path.dirname(stage)), path))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, path in sorted(entries):
            zinfo = zipfile.ZipInfo(arcname, date_time=fixed_time)
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            zinfo.external_attr = (0o644 & 0xFFFF) << 16
            with open(path, "rb") as fh:
                zf.writestr(zinfo, fh.read())

    zip_sha = sha256(out)
    sums_path = os.path.join(out_dir, "SHA256SUMS")
    with open(sums_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%s  %s\n" % (zip_sha, os.path.basename(out)))

    print("wrote %s %d bytes" % (out, os.path.getsize(out)))
    print("zip sha256:", zip_sha)
    print("wrote %s" % sums_path)
    print(json.dumps(info, indent=2))
    return {"zip": out, "zip_sha256": zip_sha, "content_sha256": content_sha,
            "bytes": os.path.getsize(out), "sums": sums_path, "version": version}


def read_build_info(text: str) -> dict:
    """Parse the JSON head of a BUILD-INFO.txt, whatever line endings it has.

    On Windows the file used to be written with CRLF, and a verifier that split
    on "\n\n" then read nothing and reported a match it had never checked.
    """
    normalised = text.replace("\r\n", "\n").replace("\r", "\n")
    head = normalised.split("\n\nfiles (sha256, path):", 1)[0]
    return json.loads(head)


def verify_zip(path: str, expect_content_sha256: str = "", quiet: bool = False) -> int:
    """Recompute the content hash from an existing package and compare it."""
    def say(message: str) -> None:
        if not quiet:
            print(message)

    with zipfile.ZipFile(path) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        listing = []
        recorded = None
        build_info_seen = False
        for name in names:
            parts = name.split("/")
            rel = "/".join(parts[1:]) if len(parts) > 1 else name
            if rel == BUILD_INFO:
                build_info_seen = True
                with zf.open(name) as fh:
                    text = fh.read().decode("utf-8", "replace")
                try:
                    recorded = read_build_info(text).get("content_sha256")
                except ValueError:
                    recorded = None
                continue
            listing.append((rel, hashlib.sha256(zf.read(name)).hexdigest()))
    got = content_hash(listing)
    say("file:            %s" % path)
    say("files:           %d" % len(listing))
    say("content sha256:  %s" % got)
    say("recorded in pkg: %s" % (recorded or "missing"))
    ok = True
    if not build_info_seen:
        say("REFUSED: the package has no BUILD-INFO.txt, so there is nothing to check it against.")
        ok = False
    elif not recorded:
        say("REFUSED: BUILD-INFO.txt is present but does not record a content hash.")
        ok = False
    elif recorded != got:
        say("MISMATCH: the package's own BUILD-INFO.txt records a different content hash.")
        ok = False
    if expect_content_sha256 and expect_content_sha256.lower() != got:
        say("MISMATCH: expected %s" % expect_content_sha256.lower())
        ok = False
    say("RESULT: %s" % ("content hash matches" if ok else "content hash does NOT match"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Build or verify the ICTXMR portable Windows package")
    ap.add_argument("--python-sha256", default="",
                    help="expected SHA-256 of the embeddable zip (default: the pinned value in this file)")
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "dist"))
    ap.add_argument("--verify-zip", default="",
                    help="do not build; recompute the content hash of an existing package")
    ap.add_argument("--expect-content-sha256", default="",
                    help="with --verify-zip, fail unless the content hash is this value")
    args = ap.parse_args()
    if args.verify_zip:
        return verify_zip(args.verify_zip, args.expect_content_sha256)
    build(args.out_dir, args.python_sha256)
    return 0


if __name__ == "__main__":
    sys.exit(main())
