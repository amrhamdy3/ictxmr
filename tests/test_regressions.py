#!/usr/bin/env python3
"""Regression tests for defects found and fixed in this project.

Each test here failed before its fix. They are offline and need nothing but
the standard library.

    python3 tests/test_regressions.py
"""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from xmrpanel import __version__, cpu, network, server  # noqa: E402


class TestCpuinfoWithoutCoresLine(unittest.TestCase):
    """/proc/cpuinfo does not always carry a "cpu cores" line.

    Containers and some virtual machines ship one without it. The parser used
    to split the file on that string and index the result, which raised
    IndexError and took the panel down before it could show anything.
    """

    CPUINFO = (
        "processor\t: 0\n"
        "vendor_id\t: GenuineIntel\n"
        "model name\t: Intel(R) Xeon(R) Platinum 8375C CPU @ 2.90GHz\n"
        "flags\t\t: fpu vme aes avx2 hypervisor\n"
        "\n"
        "processor\t: 1\n"
        "vendor_id\t: GenuineIntel\n"
        "model name\t: Intel(R) Xeon(R) Platinum 8375C CPU @ 2.90GHz\n"
        "flags\t\t: fpu vme aes avx2 hypervisor\n"
    )

    def _detect(self, text):
        original = cpu._read
        cpu._read = lambda path, default="": text if path == "/proc/cpuinfo" else original(path, default)
        try:
            info = cpu.CpuInfo(os_name="Linux", arch="x86_64")
            cpu._detect_linux(info)
            return info
        finally:
            cpu._read = original

    def test_does_not_crash(self):
        info = self._detect(self.CPUINFO)
        self.assertGreaterEqual(info.physical_cores, 1)
        self.assertEqual(info.logical_cores, os.cpu_count() or 1)

    def test_falls_back_to_logical_cores(self):
        info = self._detect(self.CPUINFO)
        self.assertEqual(info.physical_cores, info.logical_cores)

    def test_uses_the_cores_line_when_present(self):
        text = self.CPUINFO + "cpu cores\t: 4\n"
        self.assertEqual(cpu._cpuinfo_core_count(text), 4)

    def test_garbage_cores_line_is_ignored(self):
        text = self.CPUINFO + "cpu cores\t: many\n"
        self.assertEqual(cpu._cpuinfo_core_count(text), 0)


class TestDaemonList(unittest.TestCase):
    def test_no_duplicate_nodes(self):
        self.assertEqual(len(network.DAEMON_RPCS), len(set(network.DAEMON_RPCS)))

    def test_every_node_is_https(self):
        for url in network.DAEMON_RPCS:
            self.assertTrue(url.startswith("https://"), url)


class TestOneVersionNumber(unittest.TestCase):
    def test_the_panel_reports_the_package_version(self):
        """server.py carried its own VERSION literal, so a release bump had to
        touch two files and the two could drift apart."""
        self.assertEqual(server.VERSION, __version__)


class TestStartShowsItsProgress(unittest.TestCase):
    """A first start is slow, and the panel used to say nothing while it ran.

    The XMRig download and unpack happen before anything can hash, the first
    RandomX setup and the pool handshake take seconds more, and every one of
    those steps used to be silent. Worse, with XMRig not installed the Start
    button was simply disabled, so pressing it did nothing at all and no
    message explained why. A slow start and a broken one looked identical.

    These tests drive the start path the way the button does and require that
    every step is visible in /api/state and that every failure ends with a
    sentence in both languages.
    """

    def setUp(self):
        import tempfile
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_core import GOOD_ADDRESS
        self.address = GOOD_ADDRESS
        self.tmp = tempfile.mkdtemp()
        self.panel = server.Panel(self.tmp, port=0)
        self.panel.store.update({
            "wallet": self.address,
            "consent_given": True,
            "pool": {"host": "pool.example", "port": 3333, "tls": False, "preset": "custom"},
        })
        self._orig_install = server.install
        self.addCleanup(setattr, server, "install", self._orig_install)

    def _fake_binary(self, root):
        path = os.path.join(root, "bin", "xmrig")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        return path

    def _wait(self, timeout=10.0):
        thread = self.panel._job_thread
        if thread is not None:
            thread.join(timeout)

    def test_start_without_a_binary_installs_it_and_shows_the_download(self):
        """The button used to be disabled here, which is why it looked dead."""
        import threading
        entered = threading.Event()
        release = threading.Event()

        def slow_install(root, progress=None, stage=None):
            entered.set()
            if progress:
                progress(1024 * 1024, 11 * 1024 * 1024)
            release.wait(5)
            return {"path": self._fake_binary(root), "version": "6.27.0",
                    "sha256": "0" * 64, "asset": "xmrig-6.27.0-linux-static-x64.tar.gz"}

        server.install = slow_install
        self.panel.miner.start = lambda *a, **k: {"ok": True, "pid": 1, "api_port": 1}
        self.panel.miner.status = lambda: {"state": "running", "api_ok": True,
                                           "pool": "pool.example:3333", "hashrate": {},
                                           "shares": {}, "error": None}

        res = self.panel.begin_start(consent=True)
        self.assertTrue(res["ok"], res)
        self.assertTrue(entered.wait(5), "the install step never ran")
        shown = self.panel.snapshot()["start_job"]
        self.assertTrue(shown["active"])
        self.assertEqual(shown["stage"], "downloading")
        self.assertEqual(shown["download"]["done"], 1024 * 1024)
        self.assertEqual(shown["download"]["total"], 11 * 1024 * 1024)
        self.assertTrue(shown["stage_text"]["ar"])
        release.set()
        self._wait()
        done = self.panel.snapshot()["start_job"]
        self.assertFalse(done["active"])
        self.assertEqual(done["stage"], "running")
        self.assertTrue(done["ok"])

    def test_a_failed_install_is_reported_not_swallowed(self):
        def broken_install(root, progress=None, stage=None):
            raise RuntimeError("connection reset by peer")

        server.install = broken_install
        self.panel.begin_start(consent=True)
        self._wait()
        job = self.panel.snapshot()["start_job"]
        self.assertFalse(job["active"])
        self.assertEqual(job["stage"], "failed")
        self.assertFalse(job["ok"])
        self.assertTrue(job["error"]["ar"].strip())
        self.assertTrue(job["error"]["en"].strip())
        self.assertIn("connection reset", job["error"]["en"])

    def test_a_refused_spawn_is_reported(self):
        server.install = lambda root, progress=None, stage=None: {
            "path": self._fake_binary(root), "version": "6.27.0", "sha256": "0" * 64, "asset": "x"}
        self.panel.miner.start = lambda *a, **k: {"ok": False, "error": {
            "en": "Could not start XMRig: permission denied",
            "ar": "مقدرتش أشغّل XMRig: permission denied"}}
        self.panel.begin_start(consent=True)
        self._wait()
        job = self.panel.snapshot()["start_job"]
        self.assertEqual(job["stage"], "failed")
        self.assertIn("permission denied", job["error"]["ar"])

    def test_a_miner_that_dies_on_start_is_reported(self):
        server.install = lambda root, progress=None, stage=None: {
            "path": self._fake_binary(root), "version": "6.27.0", "sha256": "0" * 64, "asset": "x"}
        self.panel.miner.start = lambda *a, **k: {"ok": True, "pid": 1, "api_port": 1}
        self.panel.miner.status = lambda: {"state": "exited", "api_ok": False, "pool": None,
                                           "hashrate": {}, "shares": {},
                                           "error": {"en": "XMRig exited with code 1. See the log.",
                                                     "ar": "XMRig قفل بكود 1. شوف اللوج."}}
        self.panel.begin_start(consent=True)
        self._wait()
        job = self.panel.snapshot()["start_job"]
        self.assertEqual(job["stage"], "failed")
        self.assertIn("قفل بكود 1", job["error"]["ar"])

    def test_a_bad_address_is_answered_at_once_with_no_job(self):
        self.panel.store.update({"wallet": "0xnotamoneroaddress"})
        res = self.panel.begin_start(consent=True)
        self.assertFalse(res["ok"])
        self.assertTrue(res["error"]["ar"].strip())
        self.assertFalse(self.panel.job.active)

    def test_every_failure_carries_both_languages(self):
        """The panel is Arabic by default; an English-only error is a blank line."""
        cases = []

        def raise_install(root, progress=None, stage=None):
            raise RuntimeError("boom")

        cases.append(raise_install)

        for fake in cases:
            server.install = fake
            panel = server.Panel(self.tmp, port=0)
            panel.store.update({"wallet": self.address, "consent_given": True,
                                "pool": {"host": "pool.example", "port": 3333}})
            panel.begin_start(consent=True)
            if panel._job_thread:
                panel._job_thread.join(10)
            job = panel.snapshot()["start_job"]
            self.assertEqual(job["stage"], "failed")
            for key in ("en", "ar"):
                self.assertTrue(job["error"][key].strip(), "%s message is empty: %r" % (key, job))

    def test_state_does_not_wait_for_the_network(self):
        """/api/state runs on the browser's polling thread. It used to fetch the
        public endpoints there, and with both Monero daemon nodes unreachable
        that one call blocked for 16 seconds - a frozen page."""
        import time
        self.panel.network.get = lambda force=False: time.sleep(5)
        self.panel.network._data = None
        self.panel.network._load_cache = lambda: None
        started = time.time()
        snap = self.panel.snapshot()
        elapsed = time.time() - started
        self.assertLess(elapsed, 1.0, "snapshot waited %.1fs on the network" % elapsed)
        self.assertIn("network", snap)
        self.assertFalse(snap["network"]["ok"])

    def test_install_reports_the_steps_around_the_download(self):
        """install() names its stages, so the panel can show verifying/unpacking
        instead of one long unexplained pause."""
        import hashlib
        import json
        from xmrpanel import xmrig as xmrig_mod

        name = xmrig_mod.asset_candidates()[0]
        blob = b"not a real archive"
        digest = hashlib.sha256(blob).hexdigest()
        payload = {"tag_name": "v9.9.9", "assets": [
            {"name": name, "browser_download_url": xmrig_mod.TRUSTED_DOWNLOAD_PREFIXES[0] + "v9.9.9/" + name},
            {"name": "SHA256SUMS", "browser_download_url": xmrig_mod.TRUSTED_DOWNLOAD_PREFIXES[0] + "v9.9.9/SHA256SUMS"}]}

        def fake_http(url, timeout=60, progress=None):
            if url == xmrig_mod.RELEASE_API:
                return json.dumps(payload).encode()
            if url.endswith("SHA256SUMS"):
                return (digest + "  " + name + "\n").encode()
            if progress:
                progress(len(blob), len(blob))
            return blob

        orig = xmrig_mod._http
        xmrig_mod._http = fake_http
        self.addCleanup(setattr, xmrig_mod, "_http", orig)
        stages, progress_seen = [], []
        with self.assertRaises(Exception):
            xmrig_mod.install(self.tmp, progress=lambda d, t: progress_seen.append((d, t)),
                              stage=stages.append)
        self.assertIn("verifying", stages)
        self.assertIn("unpacking", stages)
        self.assertEqual(progress_seen[0], (len(blob), len(blob)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
