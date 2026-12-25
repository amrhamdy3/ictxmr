"""Local web control panel: one HTTP server on 127.0.0.1, JSON API, static UI."""
from __future__ import annotations

import json
import os
import secrets
import socket
import threading
import time
import urllib.parse
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__ as VERSION
from . import cpu as cpu_mod
from . import earnings as earn_mod
from . import monero_addr
from .config import POOL_PRESETS, Store, mask_wallet
from .network import NetworkClient
from .xmrig import Miner, binary_version, clamp_threads, find_binary, install

SAMPLE_INTERVAL = 3.0
AVG_WINDOW = 600.0

# Every step a start can be in, in both languages. The panel shows the one it is
# in right now: a first start downloads and unpacks XMRig before anything can
# hash, and that used to happen with no sign of it on screen.
STAGE_TEXT = {
    "idle": {"en": "Ready.", "ar": "جاهز."},
    "preparing": {"en": "Checking the address, the pool and the settings…",
                  "ar": "بنتأكد من العنوان والبول والإعدادات…"},
    "downloading": {"en": "Downloading XMRig from the official release…",
                    "ar": "بننزّل XMRig من الإصدار الرسمي…"},
    "verifying": {"en": "Checking the download against the release SHA-256…",
                  "ar": "بنتأكد من الملف اللي اتنزّل بالـ SHA-256 بتاع الإصدار…"},
    "unpacking": {"en": "Unpacking XMRig…", "ar": "بنفك ضغط XMRig…"},
    "starting": {"en": "Starting XMRig…", "ar": "بنشغّل XMRig…"},
    "connecting": {"en": "Waiting for the pool connection…", "ar": "بنسنى الاتصال بالبول…"},
    "running": {"en": "Mining.", "ar": "التعدين شغال."},
    "failed": {"en": "The last attempt failed.", "ar": "آخر محاولة فشلت."},
}


class StartJob:
    """One start (or install) attempt and the step it is on right now.

    The work runs on its own thread so the button press answers at once and the
    panel keeps polling; every step is published through /api/state, so a slow
    first start shows progress instead of a button that looks dead. A failure
    always ends with a message in both languages, never with silence.
    """

    SLOW_AFTER = 6.0  # seconds on one step before the panel says it is still working

    def __init__(self):
        self.lock = threading.Lock()
        self.mode = None
        self.active = False
        self.stage = "idle"
        self.started_at = None
        self.stage_started_at = None
        self.finished_at = None
        self.download = {"done": 0, "total": 0, "asset": None}
        self.error = None
        self.ok = None
        self.note = None

    def begin(self, mode: str) -> bool:
        with self.lock:
            if self.active:
                return False
            self.mode = mode
            self.active = True
            self.stage = "preparing"
            self.started_at = time.time()
            self.stage_started_at = self.started_at
            self.finished_at = None
            self.download = {"done": 0, "total": 0, "asset": None}
            self.error = None
            self.ok = None
            self.note = None
            return True

    def set_stage(self, stage: str, asset: str | None = None) -> None:
        with self.lock:
            if not self.active:
                return
            if stage != self.stage:
                self.stage = stage
                self.stage_started_at = time.time()
            if asset:
                self.download["asset"] = asset

    def set_download(self, done: int, total: int) -> None:
        with self.lock:
            self.download = {"done": int(done), "total": int(total),
                             "asset": self.download.get("asset")}

    def fail(self, error) -> None:
        with self.lock:
            if not isinstance(error, dict):
                error = {"en": str(error), "ar": str(error)}
            self.error = {"en": error.get("en") or "The start failed.",
                          "ar": error.get("ar") or "التشغيل فشل."}
            self.stage = "failed"
            self.ok = False
            self.active = False
            self.finished_at = time.time()

    def finish(self, note=None) -> None:
        with self.lock:
            self.stage = "running" if self.mode == "start" else "idle"
            self.ok = True
            self.active = False
            self.finished_at = time.time()
            self.note = note

    def cancel(self) -> None:
        """The user stopped the miner while a job was still running."""
        with self.lock:
            if not self.active:
                return
            self.active = False
            self.stage = "idle"
            self.ok = None
            self.note = None
            self.finished_at = time.time()

    def as_dict(self) -> dict:
        now = time.time()
        with self.lock:
            stage = self.stage
            elapsed = round(now - self.started_at, 1) if self.started_at else 0.0
            stage_elapsed = round(now - self.stage_started_at, 1) if (self.active and self.stage_started_at) else 0.0
            return {
                "mode": self.mode,
                "active": self.active,
                "stage": stage,
                "stage_text": dict(STAGE_TEXT.get(stage, STAGE_TEXT["idle"])),
                "elapsed": max(0.0, elapsed),
                "stage_elapsed": max(0.0, stage_elapsed),
                "slow": bool(self.active and stage_elapsed >= self.SLOW_AFTER),
                "download": dict(self.download),
                "error": self.error,
                "ok": self.ok,
                "note": self.note,
                "finished_at": self.finished_at,
            }


class Panel:
    def __init__(self, root: str, host: str = "127.0.0.1", port: int = 8787):
        self.root = root
        self.data_dir = os.path.join(root, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        self.store = Store(os.path.join(self.data_dir, "config.json"))
        self.cpu = cpu_mod.detect()
        self.recommend = cpu_mod.recommend_threads(self.cpu)
        self.miner = Miner(root, os.path.join(self.data_dir, "xmrig.log"))
        self.network = NetworkClient(os.path.join(self.data_dir, "network_cache.json"))
        self.history = deque(maxlen=4000)
        self.last_hashrate = self._load_last_hashrate()
        self.last_session = self._load_json("last_session.json", {})
        self.token = secrets.token_urlsafe(18)
        self.host = host
        self.port = port
        self.install_state = {"running": False, "ok": None, "message": None}
        self.job = StartJob()
        self._job_thread = None
        self._stop = threading.Event()
        self._net_thread = threading.Thread(target=self._warm_network, daemon=True)

    # -- persistence of the last observed hashrate ---------------------
    def _load_json(self, name: str, default):
        try:
            with open(os.path.join(self.data_dir, name), "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return default

    def _save_json(self, name: str, payload) -> None:
        try:
            with open(os.path.join(self.data_dir, name), "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
        except OSError:
            pass

    def _last_path(self) -> str:
        return os.path.join(self.data_dir, "last_hashrate.json")

    def _load_last_hashrate(self) -> dict:
        try:
            with open(self._last_path(), "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {"hashrate": 0.0, "threads": None, "at": None}

    def _save_last_hashrate(self, hashrate: float, threads) -> None:
        payload = {"hashrate": float(hashrate), "threads": threads, "at": time.time()}
        self.last_hashrate = payload
        try:
            with open(self._last_path(), "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
        except OSError:
            pass

    # -- background work ----------------------------------------------
    def _warm_network(self) -> None:
        try:
            self.network.get()
        except Exception:  # noqa: BLE001
            pass

    def start_background(self) -> None:
        self._net_thread.start()
        threading.Thread(target=self._sampler, daemon=True).start()

    def _sampler(self) -> None:
        last_save = 0.0
        while not self._stop.is_set():
            try:
                if self.miner.running():
                    st = self.miner.status()
                    h = st["hashrate"]["now"]
                    self.history.append((time.time(), h))
                    if h > 0 and time.time() - last_save > 60:
                        self._save_last_hashrate(h, st.get("cpu_threads"))
                        last_save = time.time()
                    if st.get("shares", {}).get("total"):
                        self.last_session = {"accepted": st["shares"]["accepted"],
                                             "rejected": st["shares"]["rejected"],
                                             "uptime": st["uptime"], "hashrate": h,
                                             "pool": st.get("pool"), "at": time.time()}
                        if time.time() - last_save > 30:
                            self._save_json("last_session.json", self.last_session)
            except Exception:  # noqa: BLE001
                pass
            self._stop.wait(SAMPLE_INTERVAL)

    def shutdown(self) -> None:
        self._stop.set()
        try:
            self.miner.stop()
        except Exception:  # noqa: BLE001
            pass

    # -- derived numbers ----------------------------------------------
    def avg_10m(self) -> float:
        now = time.time()
        samples = [(t, h) for t, h in self.history if now - t <= AVG_WINDOW]
        if len(samples) < 2:
            return samples[-1][1] if samples else 0.0
        total = 0.0
        weight = 0.0
        for i in range(1, len(samples)):
            dt = samples[i][0] - samples[i - 1][0]
            if dt <= 0:
                continue
            total += samples[i][1] * dt
            weight += dt
        return total / weight if weight else 0.0

    def history_points(self, window: float = 1800.0, buckets: int = 120) -> list:
        now = time.time()
        pts = [(t, h) for t, h in self.history if now - t <= window]
        if not pts:
            return []
        if len(pts) <= buckets:
            return [{"t": int(t), "h": round(h, 1)} for t, h in pts]
        step = max(1, len(pts) // buckets)
        out = []
        for i in range(0, len(pts) - step + 1, step):
            chunk = pts[i:i + step]
            out.append({"t": int(chunk[-1][0]), "h": round(sum(h for _t, h in chunk) / len(chunk), 1)})
        return out

    def hashrate_for_math(self, miner_state: dict) -> tuple:
        if miner_state.get("state") in ("running", "starting"):
            # XMRig's own 60-second average first: it is stable and is not
            # dragged down by the RandomX warm-up seconds the way a longer
            # window is right after start.
            h60 = miner_state.get("hashrate", {}).get("60s", 0.0)
            if h60 > 0:
                return h60, "live_avg_60s"
            now = miner_state.get("hashrate", {}).get("now", 0.0)
            if now > 0:
                return now, "live_now"
            live = self.avg_10m()
            if live > 0:
                return live, "live_avg_10m"
        last = float(self.last_hashrate.get("hashrate") or 0.0)
        if last > 0:
            return last, "last_session"
        return 0.0, "none"

    def snapshot(self) -> dict:
        cfg = self.store.data
        rec = self.recommend
        # The store is a JSON file anyone can edit, so a hand-written thread
        # count is clamped here too: int("many") used to fail the whole page.
        threads = clamp_threads(cfg.get("threads") or rec["threads"], max(1, self.cpu.logical_cores))
        miner_state = self.miner.status()
        # Never wait on the public endpoints here: this runs on the browser's
        # polling thread, and a slow source used to freeze the whole page.
        net = self.network.cached()
        self.network.refresh_async()
        hashrate, source = self.hashrate_for_math(miner_state)
        elec = cfg.get("electricity") or {}
        money = earn_mod.project(
            hashrate=hashrate,
            difficulty=float(net.get("difficulty") or 0),
            reward=float(net.get("reward") or 0),
            price_usd=float(net.get("price_usd") or 0),
            price_egp=float(net.get("price_egp") or 0),
            watts=float(elec.get("watts") or 0),
            price_per_kwh=float(elec.get("price_per_kwh") or 0),
            currency=elec.get("currency") or "EGP",
        )
        money["hashrate_source"] = source
        # Expected seconds until the next accepted share, from the pool's own
        # difficulty and our hashrate; falls back to XMRig's measured average.
        eta = None
        pool_diff = float(miner_state.get("pool_diff") or 0)
        if pool_diff > 0 and hashrate > 0:
            eta = pool_diff / hashrate
        elif miner_state.get("avg_share_time"):
            eta = float(miner_state["avg_share_time"])
        money["share_eta_seconds"] = eta
        money["hashrate_last_at"] = self.last_hashrate.get("at")
        money["avg_10m"] = self.avg_10m()
        binary = find_binary(self.root)
        wallet = (cfg.get("wallet") or "").strip()
        return {
            "ok": True,
            "version": VERSION,
            "server_time": int(time.time()),
            "cpu": self.cpu.to_dict(),
            "recommend": rec,
            "config": {
                "pool": cfg.get("pool"),
                "wallet_masked": mask_wallet(wallet),
                "wallet_set": bool(wallet),
                "worker": cfg.get("worker") or "",
                "threads": threads,
                "threads_is_auto": not cfg.get("threads"),
                "electricity": elec,
                "language": cfg.get("language") or "ar",
                "consent_given": bool(cfg.get("consent_given")),
                "creator": "Amr Hamdy",
            },
            "wallet_check": monero_addr.verify_address(wallet) if wallet else None,
            "miner": miner_state,
            "network": net,
            "earnings": money,
            "history": self.history_points(),
            "last_session": self.last_session,
            "presets": POOL_PRESETS,
            "binary": {"found": bool(binary), "path": binary,
                       "version": binary_version(binary) if binary else None},
            "install": self.install_state,
            "start_job": self.job.as_dict(),
            "log": self.miner.log_tail(30),
        }

    # -- mutations ----------------------------------------------------
    def update_config(self, patch: dict) -> dict:
        allowed = {}
        if isinstance(patch.get("pool"), dict):
            pool = patch["pool"]
            host = str(pool.get("host") or "").strip()
            try:
                port = int(pool.get("port") or 0)
            except (TypeError, ValueError):
                port = 0
            if not host or not (0 < port < 65536):
                return {"ok": False, "error": {"en": "Pool host/port is not valid.", "ar": "هوست أو بورت البول غير صالح."}}
            allowed["pool"] = {"host": host, "port": port, "tls": bool(pool.get("tls")),
                               "preset": pool.get("preset") or "custom"}
        if "wallet" in patch:
            wallet = str(patch.get("wallet") or "").strip()
            if wallet:
                check = monero_addr.verify_address(wallet)
                if not check["valid"]:
                    return {"ok": False, "error": {"en": check["reason_en"], "ar": check["reason_ar"]}}
            allowed["wallet"] = wallet
        if "worker" in patch:
            allowed["worker"] = "".join(ch for ch in str(patch.get("worker") or "") if ch.isalnum() or ch in "-_")[:24]
        if "threads" in patch:
            val = patch.get("threads")
            if val in (None, "", "auto"):
                allowed["threads"] = None
            else:
                try:
                    n = int(val)
                except (TypeError, ValueError):
                    n = 0
                if not (1 <= n <= max(1, self.cpu.logical_cores)):
                    return {"ok": False, "error": {"en": "Threads must be between 1 and %d." % self.cpu.logical_cores,
                                                   "ar": "عدد الثريدات لازم يكون بين 1 و%d." % self.cpu.logical_cores}}
                allowed["threads"] = n
        if isinstance(patch.get("electricity"), dict):
            e = patch["electricity"]
            cur = (self.store.data.get("electricity") or {})
            try:
                watts = float(e.get("watts", cur.get("watts", 0)) or 0)
                price = float(e.get("price_per_kwh", cur.get("price_per_kwh", 0)) or 0)
            except (TypeError, ValueError):
                return {"ok": False, "error": {"en": "Electricity numbers are not valid.", "ar": "أرقام الكهرباء غير صالحة."}}
            currency = str(e.get("currency", cur.get("currency", "EGP"))).upper()
            if not (0 <= watts <= 5000):
                return {"ok": False, "error": {"en": "Power draw must be 0-5000 W.", "ar": "الاستهلاك لازم يكون بين 0 و5000 واط."}}
            if not (0 <= price <= 1000):
                return {"ok": False, "error": {"en": "Price per kWh looks wrong.", "ar": "سعر الكيلوواط ساعة غير منطقي."}}
            if currency not in ("EGP", "USD"):
                currency = "EGP"
            allowed["electricity"] = {"watts": watts, "price_per_kwh": price, "currency": currency}
        if "language" in patch:
            allowed["language"] = "ar" if str(patch.get("language")).lower().startswith("a") else "en"
        self.store.update(allowed)
        return {"ok": True}

    def start_miner(self, consent: bool = False) -> dict:
        """Start synchronously. Kept for tests and for --check style callers;
        the panel itself uses begin_start so the button answers at once."""
        ready = self._start_ready(consent)
        if not ready["ok"]:
            return ready
        return self.miner.start(*ready["args"])

    def _start_ready(self, consent: bool = False) -> dict:
        """Everything that can be checked without waiting: consent, wallet, pool.

        These answers are immediate on purpose - a typo in the address should
        never look like a slow start.
        """
        if not self.store.data.get("consent_given"):
            if not consent:
                return {"ok": False, "needs_consent": True, "error": {
                    "en": "Mining starts only after you agree to it. Tick the box first.",
                    "ar": "التعدين مش بيبدأ غير لما توافق. علّم على المربع الأول."}}
            self.store.update({"consent_given": True, "consent_at": time.time()})
        cfg = self.store.data
        wallet = (cfg.get("wallet") or "").strip()
        if not wallet:
            return {"ok": False, "error": {
                "en": "Enter your Monero wallet address first.",
                "ar": "حط عنوان محفظة مونيرو الأول."}}
        check = monero_addr.verify_address(wallet)
        if not check["valid"]:
            return {"ok": False, "error": {"en": check["reason_en"], "ar": check["reason_ar"]}}
        if check["network"] != "mainnet":
            return {"ok": False, "error": {"en": "This is not a mainnet address.",
                                            "ar": "ده مش عنوان الشبكة الرئيسية."}}
        pool = cfg.get("pool") or {}
        host = str(pool.get("host") or "").strip()
        try:
            port = int(pool.get("port") or 0)
        except (TypeError, ValueError):
            port = 0
        if not host or not (0 < port < 65536):
            return {"ok": False, "error": {
                "en": "The pool address or port is not valid. Check them under Advanced settings.",
                "ar": "عنوان البول أو البورت غير صالح. راجعهم في الإعدادات المتقدمة."}}
        threads = clamp_threads(cfg.get("threads") or self.recommend["threads"],
                                max(1, self.cpu.logical_cores))
        return {"ok": True, "args": (host, port, bool(pool.get("tls")), wallet,
                                      cfg.get("worker") or "", threads)}

    def begin_start(self, consent: bool = False) -> dict:
        """Answer the click now, do the slow part on a thread, show every step."""
        if self.job.active:
            return {"ok": False, "error": {
                "en": "A start is already in progress. Watch the steps above.",
                "ar": "فيه تشغيل شغال بالفعل. تابع الخطوات فوق."}}
        ready = self._start_ready(consent)
        if not ready["ok"]:
            return ready
        host, port, tls, wallet, worker, threads = ready["args"]
        self.job.begin("start")
        self.history.clear()
        self._job_thread = threading.Thread(
            target=self._run_start, args=(host, port, tls, wallet, worker, threads), daemon=True)
        self._job_thread.start()
        return {"ok": True, "job": self.job.as_dict()}

    def _download_progress(self, done: int, total: int) -> None:
        self.job.set_download(done, total)

    def _install_stage(self, stage: str) -> None:
        self.job.set_stage(stage)

    def _run_start(self, host: str, port: int, tls: bool, wallet: str,
                   worker: str, threads: int) -> None:
        try:
            self.job.set_stage("preparing")
            binary = find_binary(self.root)
            if not binary:
                # First start: the miner has to be downloaded and verified
                # before anything can run. That is the long part, and on a slow
                # line it is minutes, so it reports bytes as they arrive.
                self.job.set_stage("downloading")
                try:
                    res = install(self.root, progress=self._download_progress, stage=self._install_stage)
                except Exception as exc:  # noqa: BLE001 - download, checksum or unpack
                    self.job.fail({"en": "Could not download XMRig: %s. Check the connection and press Start again." % exc,
                                   "ar": "مقدرتش أنزّل XMRig: %s. اتأكد من اتصال النت ودوس «تشغيل التعدين» تاني." % exc})
                    return
                binary = (res or {}).get("path") or find_binary(self.root)
                if not binary:
                    self.job.fail({"en": "The download finished but the miner binary is missing. Press Start again to reinstall it.",
                                   "ar": "التنزيل خلص بس ملف المعدن مش موجود. دوس «تشغيل التعدين» تاني عشان يتسطّب من جديد."})
                    return
            self.job.set_stage("starting")
            res = self.miner.start(binary, host, port, tls, wallet, worker, threads)
            if not res.get("ok"):
                self.job.fail(res.get("error") or {
                    "en": "XMRig did not start.", "ar": "XMRig مشتغلش."})
                return
            self.job.set_stage("connecting")
            self._wait_for_pool()
        except Exception as exc:  # noqa: BLE001 - every failure must reach the panel
            self.job.fail({"en": "Start failed: %s" % exc,
                           "ar": "التشغيل فشل: %s" % exc})

    def _wait_for_pool(self, timeout: float = 90.0) -> None:
        """Watch the miner until it is connected, it dies, or the wait runs out."""
        deadline = time.time() + timeout
        api_ever = False
        while time.time() < deadline and self.job.active:
            st = self.miner.status()
            if st.get("state") == "exited":
                self.job.fail({"en": "XMRig stopped right after it started (%s). %s" % (
                                   (st.get("error") or {}).get("en", ""), self._last_log_line()),
                               "ar": "XMRig قفل بعد ما بدأ. %s %s" % (
                                   (st.get("error") or {}).get("ar", ""), self._last_log_line())})
                return
            if st.get("api_ok"):
                api_ever = True
                if st.get("pool"):
                    self.job.finish()
                    return
            time.sleep(0.5)
        if not self.job.active:
            return
        if api_ever:
            self.job.finish(note={"en": "The miner is running; the pool has not answered yet. It keeps retrying.",
                                  "ar": "المعدن شغال، بس البول لسه مردّش. بيحاول تاني لوحده."})
        else:
            self.job.fail({"en": "XMRig is running but its API never answered, so the panel cannot read it. "
                                 "See the log below.",
                           "ar": "XMRig شغال بس الـ API مردّش، فاللوحة مش قادرة تقرا منه. شوف اللوج تحت."})

    def _last_log_line(self) -> str:
        tail = self.miner.log_tail(6).strip().splitlines()
        return tail[-1].strip() if tail else ""

    def begin_install(self) -> dict:
        if self.job.active:
            return {"ok": False, "error": {
                "en": "A start or install is already in progress.",
                "ar": "فيه تشغيل أو تسطيب شغال بالفعل."}}
        self.job.begin("install")
        self.install_state = {"running": True, "ok": None, "message": None}
        self._job_thread = threading.Thread(target=self._run_install, daemon=True)
        self._job_thread.start()
        return {"ok": True, "job": self.job.as_dict()}

    def _run_install(self) -> None:
        try:
            self.job.set_stage("downloading")
            res = install(self.root, progress=self._download_progress, stage=self._install_stage)
            self.install_state = {"running": False, "ok": True, "message": res}
            self.job.finish(note={"en": "XMRig %s installed." % (res.get("version") or "?"),
                                  "ar": "XMRig %s اتسطّب." % (res.get("version") or "?")})
        except Exception as exc:  # noqa: BLE001
            self.install_state = {"running": False, "ok": False,
                                  "message": {"en": str(exc), "ar": "فشل التسطيب: %s" % exc}}
            self.job.fail({"en": "Install failed: %s" % exc,
                           "ar": "التسطيب فشل: %s" % exc})

    def stop_miner(self) -> dict:
        self.job.cancel()
        st = self.miner.status()
        if st.get("shares", {}).get("total"):
            self.last_session = {"accepted": st["shares"]["accepted"],
                                 "rejected": st["shares"]["rejected"],
                                 "uptime": st["uptime"],
                                 "hashrate": st["hashrate"]["now"] or st["hashrate"]["60s"],
                                 "pool": st.get("pool"), "at": time.time()}
            self._save_json("last_session.json", self.last_session)
        res = self.miner.stop()
        self.history.clear()
        return res

    def do_install(self) -> dict:
        """Install synchronously (kept for callers that want the result now)."""
        if self.install_state.get("running"):
            return {"ok": False, "error": {"en": "Install already running.", "ar": "التسطيب شغال بالفعل."}}
        self.install_state = {"running": True, "ok": None, "message": None}
        try:
            res = install(self.root)
            self.install_state = {"running": False, "ok": True, "message": res}
            return {"ok": True, "result": res}
        except Exception as exc:  # noqa: BLE001
            self.install_state = {"running": False, "ok": False,
                                  "message": {"en": str(exc), "ar": "فشل التسطيب: %s" % exc}}
            return {"ok": False, "error": {"en": str(exc), "ar": "فشل التسطيب: %s" % exc}}


SECURITY_HEADERS = {
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data:; style-src 'self'; "
                                "script-src 'self'; connect-src 'self'; form-action 'none'; "
                                "base-uri 'none'; frame-ancestors 'none'"),
}
MAX_BODY_BYTES = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    panel: Panel = None  # set by make_server
    web_dir: str = ""
    allowed_hosts: set = set()
    allowed_origins: set = set()

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self) -> bool:
        """Reject requests whose Host header is not this panel: a DNS-rebinding
        page resolves its own name to 127.0.0.1 but keeps its own Host."""
        host = (self.headers.get("Host") or "").strip().lower()
        return host in self.allowed_hosts

    def _origin_ok(self) -> bool:
        origin = (self.headers.get("Origin") or "").strip().lower()
        if not origin:
            return True
        return origin in self.allowed_origins

    def _token_ok(self, query: dict) -> bool:
        header = self.headers.get("X-Panel-Token") or ""
        return secrets.compare_digest(header, self.panel.token) or \
            secrets.compare_digest(str(query.get("token", [""])[0]), self.panel.token)

    def _security_headers(self):
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, ctype):
        try:
            with open(path, "rb") as fh:
                body = fh.read()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length > MAX_BODY_BYTES:
            return None
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            return {}

    def do_GET(self):  # noqa: N802
        if not self._host_ok():
            self.send_error(421, "Wrong host")
            return
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        path = parsed.path
        if path in ("/", "/index.html"):
            self._send_file(os.path.join(self.web_dir, "index.html"), "text/html; charset=utf-8")
            return
        if path.startswith("/static/"):
            name = os.path.basename(path)
            ctype = {"app.js": "application/javascript; charset=utf-8",
                     "style.css": "text/css; charset=utf-8"}.get(name, "application/octet-stream")
            self._send_file(os.path.join(self.web_dir, name), ctype)
            return
        if path.startswith("/api/"):
            if not self._token_ok(query):
                self._send_json({"ok": False, "error": {"en": "Bad panel token.", "ar": "توكن اللوحة غلط."}}, 403)
                return
            if path == "/api/state":
                self._send_json(self.panel.snapshot())
                return
            self._send_json({"ok": False, "error": {"en": "Unknown endpoint", "ar": "مسار غير معروف"}}, 404)
            return
        self.send_error(404)

    def do_POST(self):  # noqa: N802
        if not self._host_ok():
            self.send_error(421, "Wrong host")
            return
        if not self._origin_ok():
            self._send_json({"ok": False, "error": {"en": "Cross-origin request refused.",
                                                    "ar": "طلب من أصل تاني مرفوض."}}, 403)
            return
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if not self._token_ok(query):
            self._send_json({"ok": False, "error": {"en": "Bad panel token.", "ar": "توكن اللوحة غلط."}}, 403)
            return
        body = self._read_body()
        if body is None:
            self._send_json({"ok": False, "error": {"en": "Request body too large or malformed.",
                                                    "ar": "حجم الطلب كبير أو غير صالح."}}, 413)
            return
        path = parsed.path
        try:
            if path == "/api/config":
                res = self.panel.update_config(body)
            elif path == "/api/miner/start":
                res = self.panel.begin_start(consent=bool(body.get("consent")))
            elif path == "/api/miner/stop":
                res = self.panel.stop_miner()
            elif path == "/api/install":
                res = self.panel.begin_install()
            elif path == "/api/network/refresh":
                res = {"ok": True, "network": self.panel.network.get(force=True)}
            else:
                self._send_json({"ok": False, "error": {"en": "Unknown endpoint", "ar": "مسار غير معروف"}}, 404)
                return
        except Exception as exc:  # noqa: BLE001
            self._send_json({"ok": False, "error": {"en": "Panel error: %s" % exc, "ar": "خطأ: %s" % exc}}, 500)
            return
        res["state"] = self.panel.snapshot()
        self._send_json(res)


def make_server(panel: Panel, host: str, port: int, web_dir: str) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"panel": panel, "web_dir": web_dir,
                                                "allowed_hosts": set(), "allowed_origins": set()})
    server_class = ThreadingHTTPServer
    if ":" in host:
        # A literal IPv6 address (::1) needs an AF_INET6 socket. The default
        # AF_INET server refuses it with a gaierror, which used to end the
        # process right after the panel printed its link.
        server_class = type("IPv6ThreadingHTTPServer", (ThreadingHTTPServer,),
                            {"address_family": socket.AF_INET6})
    httpd = server_class((host, port), handler)
    # The bound port is only known after binding (port 0 means "pick one"), and
    # the Host/Origin allow-lists must match the port actually in use.
    bound = httpd.server_address[1]
    handler.allowed_hosts = {"127.0.0.1:%d" % bound, "localhost:%d" % bound}
    handler.allowed_origins = {"http://127.0.0.1:%d" % bound, "http://localhost:%d" % bound}
    if host == "::1":
        handler.allowed_hosts.add("[::1]:%d" % bound)
        handler.allowed_origins.add("http://[::1]:%d" % bound)
    httpd.daemon_threads = True
    return httpd


def open_ui(url: str) -> None:
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass
