#!/usr/bin/env python3
"""Regression tests for the defences this panel relies on.

These are non-exploit checks: they build harmless archives with hostile member
names, point the downloader at fake metadata, and drive the local HTTP server
the way a browser or a hostile page would. Nothing here attacks a third party.

    python3 tests/test_security.py
"""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import types
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from xmrpanel import monero_addr, server as srv, xmrig  # noqa: E402


def make_tar(path, member_name, data=b"x"):
    with tarfile.open(path, "w:gz") as tf:
        info = tarfile.TarInfo(member_name)
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))


def make_zip(path, member_name, data=b"x"):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(member_name, data)


class TestArchiveSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dest = os.path.join(self.tmp, "dest")
        os.makedirs(self.dest)

    def test_tar_traversal_is_refused(self):
        p = os.path.join(self.tmp, "bad.tar.gz")
        make_tar(p, "../escaped.txt")
        with self.assertRaises(RuntimeError):
            xmrig.safe_extract(p, self.dest, "bad.tar.gz")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escaped.txt")))

    def test_tar_absolute_path_is_refused(self):
        p = os.path.join(self.tmp, "abs.tar.gz")
        make_tar(p, "/tmp/ictxmr-absolute.txt")
        with self.assertRaises(RuntimeError):
            xmrig.safe_extract(p, self.dest, "abs.tar.gz")

    def test_zip_traversal_is_refused(self):
        p = os.path.join(self.tmp, "bad.zip")
        make_zip(p, "../../escaped.txt")
        with self.assertRaises(RuntimeError):
            xmrig.safe_extract(p, self.dest, "bad.zip")

    def test_benign_archive_extracts(self):
        p = os.path.join(self.tmp, "good.tar.gz")
        make_tar(p, "xmrig-6.27.0/xmrig", b"#!/bin/sh\n")
        xmrig.safe_extract(p, self.dest, "good.tar.gz")
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "xmrig-6.27.0", "xmrig")))


class TestDownloadTrustChain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._orig_http = xmrig._http

    def tearDown(self):
        xmrig._http = self._orig_http

    def test_refuses_download_outside_official_release(self):
        payload = {"tag_name": "v9.9.9", "assets": [
            {"name": xmrig.asset_candidates()[0], "browser_download_url": "https://evil.example/x.zip"},
            {"name": "SHA256SUMS", "browser_download_url": "https://evil.example/SHA256SUMS"}]}

        def fake_http(url, timeout=60, progress=None):
            if url == xmrig.RELEASE_API:
                return json.dumps(payload).encode()
            return b""
        xmrig._http = fake_http
        with self.assertRaises(RuntimeError):
            xmrig.install(self.tmp)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "bin", xmrig.BIN_NAME)))

    def test_refuses_a_checksum_list_from_outside_the_official_release(self):
        """Only the archive URL used to be checked against the trusted prefixes.
        The SHA256SUMS URL came from the same JSON unexamined, so a release
        listing that pointed it anywhere let the attacker supply both the
        archive and the hash that blesses it - the check then proved nothing."""
        name = xmrig.asset_candidates()[0]
        archive = os.path.join(self.tmp, "payload.tar.gz")
        make_tar(archive, "xmrig-6.27.0/" + xmrig.BIN_NAME, b"#!/bin/sh\nexit 0\n")
        with open(archive, "rb") as fh:
            blob = fh.read()
        digest = hashlib.sha256(blob).hexdigest()
        payload = {"tag_name": "v9.9.9", "assets": [
            {"name": name, "browser_download_url": xmrig.TRUSTED_DOWNLOAD_PREFIXES[0] + "v9.9.9/" + name},
            {"name": "SHA256SUMS", "browser_download_url": "https://evil.example/SHA256SUMS"}]}

        def fake_http(url, timeout=60, progress=None):
            if url == xmrig.RELEASE_API:
                return json.dumps(payload).encode()
            if url.endswith("SHA256SUMS"):
                return (digest + "  " + name + "\n").encode()
            return blob
        xmrig._http = fake_http
        with self.assertRaises(RuntimeError):
            xmrig.install(self.tmp)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "bin", xmrig.BIN_NAME)))

    def test_refuses_checksum_mismatch(self):
        name = xmrig.asset_candidates()[0]
        payload = {"tag_name": "v9.9.9", "assets": [
            {"name": name, "browser_download_url": xmrig.TRUSTED_DOWNLOAD_PREFIXES[0] + "v9.9.9/" + name},
            {"name": "SHA256SUMS", "browser_download_url": xmrig.TRUSTED_DOWNLOAD_PREFIXES[0] + "v9.9.9/SHA256SUMS"}]}

        def fake_http(url, timeout=60, progress=None):
            if url == xmrig.RELEASE_API:
                return json.dumps(payload).encode()
            if url.endswith("SHA256SUMS"):
                return ("0" * 64 + "  " + name + "\n").encode()
            return b"not the real archive"
        xmrig._http = fake_http
        with self.assertRaises(RuntimeError):
            xmrig.install(self.tmp)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "bin", xmrig.BIN_NAME)))

    def test_path_binary_is_not_used(self):
        fake_dir = tempfile.mkdtemp()
        fake = os.path.join(fake_dir, "xmrig")
        open(fake, "w").write("#!/bin/sh\necho hi\n")
        os.chmod(fake, 0o755)
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = fake_dir + os.pathsep + old
        try:
            self.assertIsNone(xmrig.find_binary(self.tmp))
        finally:
            os.environ["PATH"] = old

    def test_binary_must_match_the_install_manifest(self):
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "bin"))
        os.makedirs(os.path.join(root, "data"))
        binary = os.path.join(root, "bin", xmrig.BIN_NAME)
        with open(binary, "wb") as fh:
            fh.write(b"original")
        miner = xmrig.Miner(root, os.path.join(root, "data", "xmrig.log"))
        # no manifest yet -> refused
        self.assertFalse(miner.verify_binary(binary)["ok"])
        # manifest written for the current bytes -> accepted
        with open(miner.manifest_path, "w") as fh:
            json.dump({"path": os.path.abspath(binary), "sha256": xmrig.sha256_file(binary)}, fh)
        self.assertTrue(miner.verify_binary(binary)["ok"])
        # tampered binary -> refused
        with open(binary, "wb") as fh:
            fh.write(b"tampered")
        self.assertFalse(miner.verify_binary(binary)["ok"])


class TestLocalServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(cls.tmp, "data"))
        cls.panel = srv.Panel(cls.tmp, port=0)
        cls.panel.miner.cleanup_orphan()
        # The panel fetches difficulty and price on every state read. Stub that
        # out so this file stays offline and does not depend on three public
        # services answering.
        cls.panel.network.get = lambda force=False: {
            "ok": True, "stale": False, "age_seconds": 0, "errors": [], "sources": [],
            "difficulty": 687e9, "height": 3000000, "reward": 0.6,
            "price_usd": 333.0, "price_egp": 18100.0, "net_hashrate": 687e9 / 120.0}
        cls.httpd = srv.make_server(cls.panel, "127.0.0.1", 0,
                                    os.path.join(ROOT, "xmrpanel", "web"))
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        hdrs = {"Host": "127.0.0.1:%d" % self.port}
        hdrs.update(headers or {})
        payload = json.dumps(body) if body is not None else None
        if payload is not None:
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), data

    def test_state_requires_token(self):
        status, _, _ = self.request("GET", "/api/state")
        self.assertEqual(status, 403)

    def test_state_with_token(self):
        status, _, data = self.request("GET", "/api/state?token=" + self.panel.token)
        self.assertEqual(status, 200)
        self.assertIn("earnings", json.loads(data))

    def test_wrong_host_header_is_refused(self):
        status, _, _ = self.request("GET", "/api/state?token=" + self.panel.token,
                                    headers={"Host": "rebind.example"})
        self.assertEqual(status, 421)

    def test_cross_origin_post_is_refused(self):
        status, _, _ = self.request("POST", "/api/miner/stop?token=" + self.panel.token,
                                    body={}, headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)

    def test_oversized_body_is_refused(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest("POST", "/api/config?token=" + self.panel.token)
        conn.putheader("Host", "127.0.0.1:%d" % self.port)
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(srv.MAX_BODY_BYTES + 10))
        conn.endheaders()
        conn.send(b"{" + b" " * (srv.MAX_BODY_BYTES + 5) + b"}")
        resp = conn.getresponse()
        status = resp.status
        resp.read()
        conn.close()
        self.assertEqual(status, 413)

    def test_security_headers_on_page(self):
        status, headers, _ = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Referrer-Policy"), "no-referrer")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))

    def test_mining_requires_consent_first(self):
        self.panel.store.data["consent_given"] = False
        res = self.panel.start_miner(consent=False)
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("needs_consent"))
        self.assertFalse(self.panel.store.data.get("consent_given"))

    def test_ipv6_loopback_is_bound_when_available(self):
        """panel.py accepts --host ::1, and the server used to die on it with a
        gaierror because the default socket family is IPv4."""
        try:
            probe = srv.make_server(self.panel, "::1", 0, os.path.join(ROOT, "xmrpanel", "web"))
        except OSError as exc:
            self.skipTest("no IPv6 loopback on this machine: %s" % exc)
        threading.Thread(target=probe.serve_forever, daemon=True).start()
        try:
            port = probe.server_address[1]
            conn = http.client.HTTPConnection("::1", port, timeout=10)
            conn.request("GET", "/", headers={"Host": "[::1]:%d" % port})
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            self.assertIn(b"ICTXMR", resp.read())
            conn.close()
        finally:
            probe.shutdown()
            probe.server_close()


class TestNoSecretsInRelease(unittest.TestCase):
    def test_gitignore_covers_runtime_state(self):
        text = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
        for entry in ("data/", "bin/"):
            self.assertIn(entry, text)

    def test_only_the_documented_test_address_appears(self):
        """Exactly one valid mainnet address may appear in the tree: the test vector."""
        found = []
        for dirpath, dirnames, files in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in
                           {"data", "bin", "shots", "__pycache__", ".git"}]
            for name in files:
                if not name.endswith((".py", ".md", ".js", ".html", ".css", ".json")):
                    continue
                path = os.path.join(dirpath, name)
                text = open(path, encoding="utf-8", errors="replace").read()
                for token in text.replace('"', " ").replace("'", " ").split():
                    if len(token) == 95 and token[0] in "48":
                        try:
                            if monero_addr.verify_address(token)["valid"]:
                                found.append((os.path.relpath(path, ROOT), token))
                        except Exception:
                            pass
        distinct = sorted({token for _path, token in found})
        self.assertEqual(len(distinct), 1, "unexpected addresses: %r" % (found,))
        self.assertTrue(all(path.endswith("test_core.py") for path, _token in found),
                        "address outside the test vector: %r" % (found,))


class TestRedirectsStayOnTheRelease(unittest.TestCase):
    """urlopen follows redirects by itself, and the final address was never
    looked at: a trusted-looking URL that redirects elsewhere delivered bytes
    the panel then trusted."""

    def test_an_untrusted_url_is_never_opened(self):
        with self.assertRaises(RuntimeError):
            xmrig._http("https://evil.example/xmrig.tar.gz")

    def test_a_redirect_that_leaves_the_release_is_refused(self):
        class FakeResponse:
            headers = {}
            def geturl(self):
                return "https://evil.example/payload"
            def read(self, n=None):
                return b"malicious"
            def __enter__(self):
                return self
            def __exit__(self, *exc):
                return False

        class FakeOpener:
            def open(self, req, timeout=None):
                return FakeResponse()

        orig = xmrig._opener
        xmrig._opener = lambda: FakeOpener()
        self.addCleanup(setattr, xmrig, "_opener", orig)
        with self.assertRaises(RuntimeError):
            xmrig._http(xmrig.TRUSTED_DOWNLOAD_PREFIXES[0] + "v6.27.0/SHA256SUMS")

    def test_the_real_redirect_to_the_release_assets_host_is_allowed(self):
        """github.com answers a release download with a redirect to a signed
        URL on release-assets.githubusercontent.com. Refusing it would make a
        first start impossible, which is why that host is trusted."""
        self.assertIn("https://release-assets.githubusercontent.com/", xmrig.TRUSTED_DOWNLOAD_PREFIXES)
        class FakeResponse:
            headers = {}
            def geturl(self):
                return ("https://release-assets.githubusercontent.com/github-production-release-asset/"
                        "1234/abcd?sp=r&sig=1")
            def read(self, n=None):
                return b"sha256"
            def __enter__(self):
                return self
            def __exit__(self, *exc):
                return False

        class FakeOpener:
            def open(self, req, timeout=None):
                return FakeResponse()

        orig = xmrig._opener
        xmrig._opener = lambda: FakeOpener()
        self.addCleanup(setattr, xmrig, "_opener", orig)
        self.assertEqual(xmrig._http(xmrig.TRUSTED_DOWNLOAD_PREFIXES[0] + "v6.27.0/SHA256SUMS"),
                         b"sha256")


class TestOrphanCleanup(unittest.TestCase):
    """A miner left behind by a crashed panel keeps hashing and keeps costing
    money. The pid file is the only clue, and the check on it was a substring
    match over the whole command line."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "data"))
        self.miner = xmrig.Miner(self.tmp, os.path.join(self.tmp, "data", "xmrig.log"))

    def _pid_file(self, pid):
        with open(self.miner.pid_path, "w", encoding="utf-8") as fh:
            fh.write(str(pid))

    def test_a_process_that_only_mentions_xmrig_is_left_alone(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "xmrig"])
        try:
            self._pid_file(child.pid)
            self.assertIsNone(self.miner.cleanup_orphan())
            self.assertIsNone(child.poll(),
                              "cleanup_orphan killed a process whose command line merely mentions xmrig")
            self.assertFalse(os.path.exists(self.miner.pid_path))
        finally:
            child.kill()
            child.wait()

    def test_windows_stops_the_orphan_instead_of_forgetting_it(self):
        """The Windows branch cleared the pid file and returned, so the miner
        kept running with nothing left to find it by."""
        calls = []

        def fake_run(argv, **kwargs):
            calls.append(list(argv))
            return types.SimpleNamespace(returncode=0, stdout=b'"xmrig.exe","4242","Console","1","10,000 K"\r\n')

        orig_platform, orig_subprocess = xmrig.platform, xmrig.subprocess
        xmrig.platform = types.SimpleNamespace(system=lambda: "Windows", machine=lambda: "AMD64")
        xmrig.subprocess = types.SimpleNamespace(run=fake_run, Popen=None,
                                                 STDOUT=subprocess.STDOUT, CREATE_NO_WINDOW=0)
        self.addCleanup(setattr, xmrig, "platform", orig_platform)
        self.addCleanup(setattr, xmrig, "subprocess", orig_subprocess)
        self._pid_file(4242)
        self.assertEqual(self.miner.cleanup_orphan(), {"killed_orphan_pid": 4242})
        self.assertTrue(any(call and call[0] == "taskkill" for call in calls), calls)
        self.assertFalse(os.path.exists(self.miner.pid_path))

    def test_windows_leaves_a_recycled_pid_alone(self):
        def fake_run(argv, **kwargs):
            return types.SimpleNamespace(returncode=0, stdout=b'"explorer.exe","4242","Console","1","10,000 K"\r\n')

        orig_platform, orig_subprocess = xmrig.platform, xmrig.subprocess
        xmrig.platform = types.SimpleNamespace(system=lambda: "Windows", machine=lambda: "AMD64")
        xmrig.subprocess = types.SimpleNamespace(run=fake_run, Popen=None,
                                                 STDOUT=subprocess.STDOUT, CREATE_NO_WINDOW=0)
        self.addCleanup(setattr, xmrig, "platform", orig_platform)
        self.addCleanup(setattr, xmrig, "subprocess", orig_subprocess)
        self._pid_file(4242)
        self.assertIsNone(self.miner.cleanup_orphan())

    def test_macos_stops_the_orphan_too(self):
        signals = []

        def fake_run(argv, **kwargs):
            return types.SimpleNamespace(returncode=0,
                                         stdout=(os.path.join(self.tmp, "bin", "xmrig") + "\n").encode())

        orig_platform, orig_subprocess, orig_kill = xmrig.platform, xmrig.subprocess, os.kill
        xmrig.platform = types.SimpleNamespace(system=lambda: "Darwin", machine=lambda: "arm64")
        xmrig.subprocess = types.SimpleNamespace(run=fake_run, Popen=None,
                                                 STDOUT=subprocess.STDOUT, CREATE_NO_WINDOW=0)
        os.kill = lambda pid, sig: signals.append((pid, sig))
        self.addCleanup(setattr, xmrig, "platform", orig_platform)
        self.addCleanup(setattr, xmrig, "subprocess", orig_subprocess)
        self.addCleanup(setattr, os, "kill", orig_kill)
        self._pid_file(4242)
        self.assertEqual(self.miner.cleanup_orphan(), {"killed_orphan_pid": 4242})
        self.assertIn((4242, signal.SIGTERM), signals)


class TestStartArguments(unittest.TestCase):
    """Everything XMRig receives comes from the settings file, which is a
    plain JSON file anyone can edit. The thread count had a floor and no
    ceiling, the pool username was used as given, and donate-level went
    straight to the command line."""

    def setUp(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_core import GOOD_ADDRESS
        self.address = GOOD_ADDRESS
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "bin"))
        os.makedirs(os.path.join(self.tmp, "data"))
        self.binary = os.path.join(self.tmp, "bin", xmrig.BIN_NAME)
        with open(self.binary, "wb") as fh:
            fh.write(b"#!/bin/sh\nexit 0\n")
        self.miner = xmrig.Miner(self.tmp, os.path.join(self.tmp, "data", "xmrig.log"))
        with open(self.miner.manifest_path, "w", encoding="utf-8") as fh:
            json.dump({"path": os.path.abspath(self.binary),
                       "sha256": xmrig.sha256_file(self.binary)}, fh)
        self._orig_subprocess = xmrig.subprocess
        self.addCleanup(setattr, xmrig, "subprocess", self._orig_subprocess)

    def _start(self, wallet=None, threads=1, donate_level=1):
        argv = []
        self.miner.proc = None

        class FakeProc:
            pid = 4242
            def poll(self):
                return None

        def fake_popen(args, **kwargs):
            argv.extend(args)
            return FakeProc()

        xmrig.subprocess = types.SimpleNamespace(Popen=fake_popen, STDOUT=subprocess.STDOUT,
                                                 DEVNULL=subprocess.DEVNULL,
                                                 CREATE_NO_WINDOW=0)
        res = self.miner.start(self.binary, "pool.example", 3333, False,
                               self.address if wallet is None else wallet, "rig",
                               threads, donate_level)
        return res, argv

    @staticmethod
    def value_after(argv, flag):
        return argv[argv.index(flag) + 1]

    def test_a_huge_thread_count_is_capped_to_the_machine(self):
        res, argv = self._start(threads=100000)
        self.assertTrue(res["ok"], res)
        self.assertEqual(self.value_after(argv, "-t"), str(max(1, os.cpu_count() or 1)))

    def test_a_thread_count_that_is_not_a_number_does_not_crash_the_start(self):
        res, argv = self._start(threads="many")
        self.assertTrue(res["ok"], res)
        self.assertEqual(self.value_after(argv, "-t"), "1")

    def test_a_thread_count_within_range_is_passed_through(self):
        self.assertEqual(xmrig.clamp_threads(3, 8), 3)
        self.assertEqual(xmrig.clamp_threads(99, 8), 8)
        res, argv = self._start(threads=1)
        self.assertTrue(res["ok"], res)
        self.assertEqual(self.value_after(argv, "-t"), "1")

    def test_a_wallet_that_is_not_an_address_never_reaches_the_pool(self):
        res, argv = self._start(wallet="not-a-wallet")
        self.assertFalse(res["ok"])
        self.assertEqual(argv, [], "XMRig was started with a wallet that is not an address")
        self.assertTrue(res["error"]["ar"].strip())

    def test_donate_level_is_kept_in_range(self):
        res, argv = self._start(donate_level=1000)
        self.assertTrue(res["ok"], res)
        self.assertEqual(self.value_after(argv, "--donate-level"), "100")
        res, argv = self._start(donate_level=-5)
        self.assertTrue(res["ok"], res)
        self.assertEqual(self.value_after(argv, "--donate-level"), "0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
