"""Find, install, run and read XMRig (the official Monero miner).

The binary is downloaded only from the official GitHub release and its SHA-256
is checked against the release's own SHA256SUMS before it is unpacked.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import signal
import socket
import stat
import subprocess
import tarfile
import time
import urllib.request
import zipfile

from . import monero_addr

RELEASE_API = "https://api.github.com/repos/xmrig/xmrig/releases/latest"
# The GitHub API is rate limited for anonymous callers. When it refuses, fall
# back to this pinned official release: the archive is still checked against
# the SHA256SUMS published in that same release, so the trust chain is unchanged.
RELEASE_FALLBACK = {
    "tag": "v6.27.0",
    "assets": {
        "xmrig-6.27.0-linux-static-x64.tar.gz": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/xmrig-6.27.0-linux-static-x64.tar.gz",
        "xmrig-6.27.0-linux-static-arm64.tar.gz": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/xmrig-6.27.0-linux-static-arm64.tar.gz",
        "xmrig-6.27.0-windows-x64.zip": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/xmrig-6.27.0-windows-x64.zip",
        "xmrig-6.27.0-windows-arm64.zip": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/xmrig-6.27.0-windows-arm64.zip",
        "xmrig-6.27.0-macos-x64.tar.gz": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/xmrig-6.27.0-macos-x64.tar.gz",
        "xmrig-6.27.0-macos-arm64.tar.gz": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/xmrig-6.27.0-macos-arm64.tar.gz",
        "SHA256SUMS": "https://github.com/xmrig/xmrig/releases/download/v6.27.0/SHA256SUMS",
    },
}
RELEASE_DL = "https://github.com/xmrig/xmrig/releases/download"
UA = "ictxmr/1.0"
BIN_NAME = "xmrig.exe" if platform.system() == "Windows" else "xmrig"


MAX_EXTRACT_BYTES = 200 * 1024 * 1024
TRUSTED_DOWNLOAD_PREFIXES = (
    "https://github.com/xmrig/xmrig/releases/download/",
    # github.com answers a release download with a redirect to one of these.
    # release-assets is what it answers with today; objects is the older host
    # and still serves some downloads, so both stay trusted.
    "https://objects.githubusercontent.com/",
    "https://release-assets.githubusercontent.com/",
)
# Everything the installer may fetch, including the release listing that names
# the files. The listing is read from the API; the files come from the release.
TRUSTED_FETCH_PREFIXES = TRUSTED_DOWNLOAD_PREFIXES + ("https://api.github.com/",)


def _trusted_fetch(url: str) -> bool:
    return url.startswith(TRUSTED_FETCH_PREFIXES)


class _TrustedRedirects(urllib.request.HTTPRedirectHandler):
    """urlopen follows redirects by itself, so every hop is checked here: a
    trusted-looking URL that redirects elsewhere would otherwise deliver bytes
    the installer then trusts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _trusted_fetch(newurl):
            raise RuntimeError("refusing a redirect outside the official release: %s" % newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener():
    return urllib.request.build_opener(_TrustedRedirects())


def _within(base: str, target: str) -> bool:
    base = os.path.abspath(base)
    target = os.path.abspath(target)
    return os.path.commonpath([base, target]) == base


def _check_member_names(names, dest: str) -> None:
    base = os.path.abspath(dest)
    for name in names:
        if not name or name.startswith("/") or name.startswith("\\"):
            raise RuntimeError("archive member with an absolute path: %r" % name)
        if ".." in name.replace("\\", "/").split("/"):
            raise RuntimeError("archive member escapes the target directory: %r" % name)
        if not _within(base, os.path.join(base, name)):
            raise RuntimeError("archive member outside the target directory: %r" % name)


def safe_extract(archive_path: str, dest: str, name: str) -> None:
    """Extract a .tar.gz/.zip after refusing traversal, links and oversized payloads."""
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive_path) as zf:
            infos = zf.infolist()
            total = sum(i.file_size for i in infos)
            if total > MAX_EXTRACT_BYTES:
                raise RuntimeError("archive too large to unpack safely (%d bytes)" % total)
            _check_member_names([i.filename for i in infos], dest)
            for info in infos:
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise RuntimeError("archive contains a symlink: %r" % info.filename)
            zf.extractall(dest)
        return
    with tarfile.open(archive_path) as tf:
        members = tf.getmembers()
        total = sum(m.size for m in members)
        if total > MAX_EXTRACT_BYTES:
            raise RuntimeError("archive too large to unpack safely (%d bytes)" % total)
        _check_member_names([m.name for m in members], dest)
        for m in members:
            if m.issym() or m.islnk():
                raise RuntimeError("archive contains a link: %r" % m.name)
            if not m.isfile() and not m.isdir():
                raise RuntimeError("archive contains a special file: %r" % m.name)
        tf.extractall(dest)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _log(msg: str) -> None:
    print("[xmrig] %s" % msg, flush=True)


def asset_candidates() -> list:
    system = platform.system()
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if system == "Windows":
        return ["windows-arm64.zip"] if arm else ["windows-x64.zip"]
    if system == "Darwin":
        return ["macos-arm64.tar.gz"] if arm else ["macos-x64.tar.gz"]
    if arm:
        return ["linux-static-arm64.tar.gz"]
    return ["linux-static-x64.tar.gz"]


def _http(url: str, timeout: float = 60, progress=None) -> bytes:
    """Fetch a URL. progress(done_bytes, total_bytes) is called as the body
    arrives, so a 12 MiB download on a slow line is not an unexplained pause."""
    if not _trusted_fetch(url):
        raise RuntimeError("refusing a download outside the official release: %s" % url)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with _opener().open(req, timeout=timeout) as resp:
        final = resp.geturl()
        if not _trusted_fetch(final):
            raise RuntimeError("refusing a redirect outside the official release: %s" % final)
        if progress is None:
            return resp.read()
        try:
            total = int(resp.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            total = 0
        chunks = []
        done = 0
        while True:
            block = resp.read(64 * 1024)
            if not block:
                break
            chunks.append(block)
            done += len(block)
            try:
                progress(done, total)
            except Exception:  # noqa: BLE001 - a progress callback must never break the download
                pass
        return b"".join(chunks)


def find_binary(root: str) -> str | None:
    """Only the binary this panel installed. A binary found on PATH is not used:
    anything earlier in PATH would otherwise run when the user presses Start."""
    local = os.path.join(root, "bin", BIN_NAME)
    if os.path.isfile(local):
        return local
    return None


def binary_version(path: str) -> str | None:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, timeout=15,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        text = (out.stdout or b"").decode("utf-8", "replace")
        m = re.search(r"XMRig\s+([\d.]+)", text)
        return m.group(1) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def install(root: str, progress=None, stage=None) -> dict:
    """Download + verify + unpack the official XMRig release into <root>/bin.

    progress(done_bytes, total_bytes) reports the download as it arrives and
    stage(name) reports the steps around it ("verifying", "unpacking"), so the
    panel can show what is happening during a first start.
    """
    def _stage(name: str) -> None:
        if stage is not None:
            try:
                stage(name)
            except Exception:  # noqa: BLE001
                pass

    os.makedirs(os.path.join(root, "bin"), exist_ok=True)
    try:
        meta = json.loads(_http(RELEASE_API).decode())
        tag = meta["tag_name"]
        names = {a["name"]: a["browser_download_url"] for a in meta.get("assets", [])}
        if not names:
            raise ValueError("release listing was empty")
    except Exception as exc:  # noqa: BLE001 - rate limit, offline API, odd payload
        _log("release API unavailable (%s); using pinned %s" % (exc, RELEASE_FALLBACK["tag"]))
        tag = RELEASE_FALLBACK["tag"]
        names = dict(RELEASE_FALLBACK["assets"])
    wanted = None
    for suffix in asset_candidates():
        for name, url in names.items():
            if name.endswith(suffix):
                wanted = (name, url)
                break
        if wanted:
            break
    if not wanted:
        raise RuntimeError("no XMRig build for %s/%s in release %s" % (platform.system(), platform.machine(), tag))
    name, url = wanted
    if not url.startswith(TRUSTED_DOWNLOAD_PREFIXES):
        raise RuntimeError("refusing a download URL outside the official release: %s" % url)
    _log("downloading %s" % name)
    blob = _http(url, timeout=180, progress=progress)
    sums_url = names.get("SHA256SUMS")
    if not sums_url:
        raise RuntimeError("release has no SHA256SUMS; refusing to install unverified")
    if not _trusted_fetch(sums_url):
        # The sums come from the same listing as the archive. If that listing
        # can point them anywhere, it can bless whatever archive it likes and
        # the SHA-256 check proves nothing.
        raise RuntimeError("refusing a checksum list outside the official release: %s" % sums_url)
    sums = _http(sums_url).decode("utf-8", "replace")
    expected = None
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-1].lstrip("*") == name:
            expected = parts[0].lower()
            break
    if not expected:
        raise RuntimeError("no SHA-256 listed for %s" % name)
    _stage("verifying")
    got = hashlib.sha256(blob).hexdigest()
    if got != expected:
        raise RuntimeError("SHA-256 mismatch (got %s, expected %s) - not installing" % (got, expected))
    _stage("unpacking")
    tmp = os.path.join(root, "bin", name)
    with open(tmp, "wb") as fh:
        fh.write(blob)
    extract_dir = os.path.join(root, "bin", "_unpack")
    shutil.rmtree(extract_dir, ignore_errors=True)
    os.makedirs(extract_dir, exist_ok=True)
    safe_extract(tmp, extract_dir, name)
    found = None
    for dirpath, _dirs, files in os.walk(extract_dir):
        if BIN_NAME in files:
            found = os.path.join(dirpath, BIN_NAME)
            break
    if not found:
        raise RuntimeError("archive did not contain %s" % BIN_NAME)
    dest = os.path.join(root, "bin", BIN_NAME)
    shutil.copy2(found, dest)
    os.chmod(dest, os.stat(dest).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    shutil.rmtree(extract_dir, ignore_errors=True)
    try:
        os.remove(tmp)
    except OSError:
        pass
    result = {"path": os.path.abspath(dest), "version": binary_version(dest), "release": tag,
              "sha256": sha256_file(dest), "asset": name, "archive_sha256": got}
    try:
        manifest = os.path.join(os.path.dirname(dest), "binary.json")
        with open(manifest, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2)
    except OSError:
        pass
    return result


def _is_miner_name(name: str) -> bool:
    """Is this the name of the miner's executable? The .exe suffix is ignored so
    the same comparison works on every platform."""
    base = os.path.basename(name.strip().strip('"').strip())
    return os.path.splitext(base.lower())[0] == os.path.splitext(BIN_NAME.lower())[0]


def _process_is_miner(pid: int) -> bool:
    """Is this pid the miner, or just a pid that happens to be free now?

    The pid file is a plain file in the app folder: anyone can write a pid into
    it, and a pid from a panel that died can be handed to an unrelated process
    by the operating system. A command line that merely mentions "xmrig" is
    therefore not enough - the executable itself has to be the miner.
    """
    system = platform.system()
    if system == "Windows":
        try:
            out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"],
                                 capture_output=True, timeout=15,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            return False
        for line in (out.stdout or b"").decode("utf-8", "replace").splitlines():
            first = line.split(",")[0]
            if _is_miner_name(first):
                return True
        return False
    if system == "Darwin":
        # No /proc here; ps is the only way to ask what a pid is running.
        try:
            out = subprocess.run(["ps", "-o", "comm=", "-p", str(pid)],
                                 capture_output=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            return False
        return _is_miner_name((out.stdout or b"").decode("utf-8", "replace"))
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as fh:
            cmdline = fh.read().decode("utf-8", "replace")
    except OSError:
        return False
    return _is_miner_name(cmdline.split("\0")[0])


def clamp_threads(value, ceiling=None) -> int:
    """A whole number of threads between one and what the machine has.

    The settings file is a JSON file anyone can edit, so neither end can be
    assumed: "many" is not a number and 100000 would start 100000 threads.
    """
    top = max(1, int(ceiling or os.cpu_count() or 1))
    try:
        wanted = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(top, wanted))


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Miner:
    """Owns the XMRig child process and reads its HTTP API."""

    def __init__(self, root: str, log_path: str):
        self.root = root
        self.log_path = log_path
        self.pid_path = os.path.join(os.path.dirname(log_path), "miner.pid")
        # install() writes the manifest next to the binary; read it from there.
        self.manifest_path = os.path.join(root, "bin", "binary.json")
        self.proc = None
        self.api_port = None
        self.token = None
        self.started_at = None
        self.last_error = None
        self.wallet = ""
        self._api_fail = 0

    # -- process -------------------------------------------------------
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def verify_binary(self, binary: str) -> dict:
        """The binary must be the one this panel downloaded and must be unchanged."""
        try:
            with open(self.manifest_path, "r", encoding="utf-8") as fh:
                manifest = json.load(fh)
        except (OSError, ValueError):
            return {"ok": False, "error": {
                "en": "This XMRig was not installed by the panel, so it is not trusted. Use Install XMRig.",
                "ar": "الـ XMRig ده مش متسطّب من اللوحة، فمش موثوق. استخدم تسطيب XMRig."}}
        if os.path.abspath(binary) != os.path.abspath(manifest.get("path", "")):
            return {"ok": False, "error": {
                "en": "The miner binary is not the one the panel installed.",
                "ar": "ملف المعدن مش هو اللي اللوحة سطّبته."}}
        try:
            current = sha256_file(binary)
        except OSError as exc:
            return {"ok": False, "error": {"en": "Cannot read the miner binary: %s" % exc,
                                           "ar": "مقدرتش أقرا ملف المعدن: %s" % exc}}
        if current != manifest.get("sha256"):
            return {"ok": False, "error": {
                "en": "The miner binary changed after install (SHA-256 mismatch). Reinstall it from the panel.",
                "ar": "ملف المعدن اتغيّر بعد التسطيب (SHA-256 مش مطابق). أعد التسطيب من اللوحة."}}
        return {"ok": True, "sha256": current}

    def start(self, binary: str, pool_host: str, pool_port: int, tls: bool,
              wallet: str, worker: str, threads: int, donate_level: int = 1) -> dict:
        if self.running():
            return {"ok": False, "error": {"en": "Miner is already running.", "ar": "المعدن شغال بالفعل."}}
        if not wallet:
            return {"ok": False, "error": {"en": "Wallet address is empty.", "ar": "عنوان المحفظة فاضي."}}
        # The address becomes the pool username, and the panel reports whatever
        # the pool says about it. An address that is not a mainnet address is
        # refused here too, so the miner cannot be pointed at a black hole by
        # anything that calls start() directly.
        wallet_check = monero_addr.verify_address(wallet)
        if not wallet_check["valid"]:
            return {"ok": False, "error": {"en": wallet_check["reason_en"],
                                           "ar": wallet_check["reason_ar"]}}
        if wallet_check["network"] != "mainnet":
            return {"ok": False, "error": {"en": "This is not a mainnet address.",
                                           "ar": "ده مش عنوان الشبكة الرئيسية."}}
        check = self.verify_binary(binary)
        if not check.get("ok"):
            return check
        self.api_port = free_port()
        self.token = hashlib.sha256(os.urandom(32)).hexdigest()[:32]
        user = wallet + ("." + worker if worker else "")
        try:
            donate = max(0, min(100, int(donate_level)))
        except (TypeError, ValueError):
            donate = 1
        args = [binary,
                "-o", "%s:%d" % (pool_host, pool_port),
                "-u", user,
                "-p", "x",
                "-a", "rx/0",
                "-k",
                "-t", str(clamp_threads(threads)),
                "--donate-level", str(donate),
                "--http-host", "127.0.0.1",
                "--http-port", str(self.api_port),
                "--http-access-token", self.token,
                "--log-file", self.log_path,
                "--no-color",
                "--print-time", "10"]
        if tls:
            args.append("--tls")
        os.makedirs(os.path.dirname(os.path.abspath(self.log_path)), exist_ok=True)
        self._rotate_log()
        self.wallet = wallet
        creation = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        console_path = os.path.join(os.path.dirname(self.log_path), "console.log")
        self.console_path = console_path
        logfh = open(console_path, "ab", buffering=0)
        try:
            self.proc = subprocess.Popen(args, stdout=logfh, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, cwd=self.root,
                                         creationflags=creation)
        except OSError as exc:
            logfh.close()
            self.proc = None
            return {"ok": False, "error": {"en": "Could not start XMRig: %s" % exc,
                                           "ar": "مقدرتش أشغّل XMRig: %s" % exc}}
        finally:
            try:
                logfh.close()
            except OSError:
                pass
        self.started_at = time.time()
        self.last_error = None
        self._write_pid(self.proc.pid)
        return {"ok": True, "pid": self.proc.pid, "api_port": self.api_port}

    def stop(self, timeout: float = 10.0) -> dict:
        proc = self.proc
        if proc is None or proc.poll() is not None:
            self.proc = None
            return {"ok": True, "already_stopped": True}
        proc.terminate()
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                return {"ok": False, "error": {"en": "XMRig did not exit.", "ar": "XMRig ما قفلش."}}
        self.proc = None
        self._clear_pid()
        return {"ok": True}

    def _write_pid(self, pid: int) -> None:
        try:
            with open(self.pid_path, "w", encoding="utf-8") as fh:
                fh.write(str(pid))
        except OSError:
            pass

    def _clear_pid(self) -> None:
        try:
            os.remove(self.pid_path)
        except OSError:
            pass

    def cleanup_orphan(self) -> dict | None:
        """Kill a miner left behind by a panel that died without stopping it."""
        try:
            with open(self.pid_path, "r", encoding="utf-8") as fh:
                pid = int(fh.read().strip())
        except (OSError, ValueError):
            return None
        if platform.system() == "Windows":
            # Clearing the pid file and leaving the process alone, which this
            # used to do, leaves a miner hashing with nothing left to find it
            # by. tasklist says whether the pid is the miner, taskkill stops it.
            if not _process_is_miner(pid):
                self._clear_pid()
                return None
            try:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.SubprocessError):
                return None
            self._clear_pid()
            return {"killed_orphan_pid": pid}
        try:
            os.kill(pid, 0)
        except OSError:
            self._clear_pid()
            return None
        # Only kill a process we can see is this miner, never an arbitrary pid
        # someone wrote into the pid file or a pid the system reused.
        if not _process_is_miner(pid):
            self._clear_pid()
            return None
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        self._clear_pid()
        return {"killed_orphan_pid": pid}

    def _rotate_log(self) -> None:
        try:
            if os.path.getsize(self.log_path) > 2 * 1024 * 1024:
                os.replace(self.log_path, self.log_path + ".1")
        except OSError:
            pass

    # -- API -----------------------------------------------------------
    def _api(self, path: str = "/2/summary", timeout: float = 4.0):
        if not self.api_port or not self.token:
            return None
        url = "http://127.0.0.1:%d%s" % (self.api_port, path)
        req = urllib.request.Request(url, headers={"Authorization": "Bearer %s" % self.token,
                                                   "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001 - not up yet, or stopped
            return None

    def status(self) -> dict:
        out = {"state": "stopped", "pid": None, "uptime": 0, "api_ok": False,
               "hashrate": {"now": 0.0, "60s": 0.0, "15m": 0.0, "highest": 0.0},
               "shares": {"accepted": 0, "rejected": 0, "total": 0, "reject_pct": 0.0},
               "pool": None, "pool_diff": None, "ping": None, "failures": 0, "avg_share_time": None,
               "algo": None, "version": None, "hugepages": None,
               "cpu_threads": None, "donate_level": None, "paused": None,
               "error": None, "log_path": self.log_path}
        if not self.running():
            if self.proc is not None:
                code = self.proc.poll()
                out["state"] = "exited"
                out["error"] = {"en": "XMRig exited with code %s. See the log." % code,
                                "ar": "XMRig قفل بكود %s. شوف اللوج." % code}
                self.proc = None
            return out
        out["state"] = "running"
        out["pid"] = self.proc.pid
        out["uptime"] = int(time.time() - (self.started_at or time.time()))
        data = self._api()
        if not data:
            out["state"] = "starting"
            out["api_ok"] = False
            self._api_fail += 1
            if self._api_fail > 20:
                out["error"] = {"en": "XMRig is running but its API is not answering.",
                                "ar": "XMRig شغال بس الـ API مش بيرد."}
            return out
        self._api_fail = 0
        out["api_ok"] = True
        hs = data.get("hashrate") or {}
        total = hs.get("total") or [0, 0, 0]
        out["hashrate"] = {"now": float(total[0] or 0), "60s": float(total[1] or 0),
                           "15m": float(total[2] or 0), "highest": float(hs.get("highest") or 0)}
        conn = data.get("connection") or {}
        res = data.get("results") or {}
        accepted = int(conn.get("accepted") or res.get("shares_good") or 0)
        rejected = int(conn.get("rejected") or 0)
        total_shares = int(res.get("shares_total") or (accepted + rejected))
        out["shares"] = {"accepted": accepted, "rejected": rejected, "total": total_shares,
                         "reject_pct": (100.0 * rejected / total_shares) if total_shares else 0.0}
        out["pool"] = conn.get("pool")
        out["pool_diff"] = conn.get("diff")
        out["ping"] = conn.get("ping")
        out["failures"] = conn.get("failures")
        out["avg_share_time"] = conn.get("avg_time") or res.get("avg_time")
        out["algo"] = data.get("algo") or conn.get("algo")
        out["version"] = data.get("version")
        out["uptime"] = int(conn.get("uptime") or out["uptime"])
        hp = data.get("hugepages")
        if isinstance(hp, list) and len(hp) == 2:
            out["hugepages"] = {"allocated": hp[0], "total": hp[1]}
        cpu = data.get("cpu") or {}
        out["cpu_threads"] = cpu.get("threads")
        out["donate_level"] = data.get("donate_level")
        out["paused"] = data.get("paused")
        return out

    def log_tail(self, lines: int = 40) -> str:
        path = self.log_path
        try:
            if os.path.getsize(path) == 0:
                path = getattr(self, "console_path", path)
        except OSError:
            path = getattr(self, "console_path", path)
        try:
            with open(path, "rb") as fh:
                fh.seek(0, os.SEEK_END)
                size = fh.tell()
                fh.seek(max(0, size - 40000))
                text = fh.read().decode("utf-8", "replace")
        except OSError:
            return ""
        if self.wallet and len(self.wallet) > 8:
            text = text.replace(self.wallet, self.wallet[:6] + "..." + self.wallet[-4:])
        tail = text.strip().splitlines()[-lines:]
        return "\n".join(tail)
