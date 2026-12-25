"""Live Monero network + price data, with fallbacks and a last-good cache.

Sources (all public, no keys, no account):
  difficulty / height / block reward : monero daemon JSON-RPC (get_last_block_header)
                                       fallback: xmrchain.net API
  XMR price USD + EGP               : CoinGecko
                                       fallback: Kraken (USD) x open.er-api.com (USD->EGP)
Nothing about the local machine or the wallet is sent to any of them.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

UA = "ictxmr/1.0 (local Monero mining panel)"
DAEMON_RPCS = [
    "https://xmr-node.cakewallet.com:18081/json_rpc",
    "https://node.sethforprivacy.com:18089/json_rpc",
]
XMRCHAIN = "https://xmrchain.net/api/networkinfo"
COINGECKO = "https://api.coingecko.com/api/v3/simple/price?ids=monero&vs_currencies=usd,egp"
KRAKEN = "https://api.kraken.com/0/public/Ticker?pair=XMRUSD"
ERAPI = "https://open.er-api.com/v6/latest/USD"
ATOMIC = 1e12


def _get_json(url: str, timeout: float, payload: dict | None = None) -> dict:
    data = None
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _chain_from_daemon(timeout: float):
    last = None
    for url in DAEMON_RPCS:
        try:
            body = _get_json(url, timeout, {"jsonrpc": "2.0", "id": "0", "method": "get_last_block_header"})
            hdr = body["result"]["block_header"]
            return ({"difficulty": float(hdr["difficulty"]),
                     "height": int(hdr["height"]),
                     "reward": float(hdr["reward"]) / ATOMIC,
                     "source": "daemon:%s" % url.split("/")[2],
                     "url": url}, None)
        except Exception as exc:  # noqa: BLE001 - any failure means try the next node
            last = "%s: %s" % (url.split("/")[2], exc)
    return (None, last)


def _chain_from_xmrchain(timeout: float):
    try:
        body = _get_json(XMRCHAIN, timeout)
        data = body["data"]
        return ({"difficulty": float(data["difficulty"]),
                 "height": int(data["height"]),
                 "reward": 0.6,
                 "reward_note": "tail emission (0.6 XMR) - reward not returned by this source",
                 "source": "xmrchain.net",
                 "url": XMRCHAIN}, None)
    except Exception as exc:  # noqa: BLE001
        return (None, "xmrchain.net: %s" % exc)


def _price(timeout: float):
    try:
        body = _get_json(COINGECKO, timeout)
        xmr = body["monero"]
        return ({"usd": float(xmr["usd"]), "egp": float(xmr["egp"]),
                 "source": "coingecko", "url": COINGECKO}, None)
    except Exception as exc:  # noqa: BLE001
        first = "coingecko: %s" % exc
    try:
        kraken = _get_json(KRAKEN, timeout)
        usd = float(list(kraken["result"].values())[0]["c"][0])
        egp = usd * 48.5
        note = "EGP estimated with a fixed rate"
        try:
            fx = _get_json(ERAPI, timeout)
            egp = usd * float(fx["rates"]["EGP"])
            note = None
        except Exception:  # noqa: BLE001
            pass
        out = {"usd": usd, "egp": egp, "source": "kraken+er-api", "url": KRAKEN}
        if note:
            out["note"] = note
        return (out, first)
    except Exception as exc:  # noqa: BLE001
        return (None, "%s; kraken: %s" % (first, exc))


class NetworkClient:
    def __init__(self, cache_path: str, ttl: float = 60.0, timeout: float = 8.0):
        self.cache_path = cache_path
        self.ttl = ttl
        self.timeout = timeout
        self._data = None
        self._lock = threading.Lock()
        self._refreshing = False

    def _load_cache(self):
        try:
            with open(self.cache_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None

    def _save_cache(self, data: dict) -> None:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.cache_path)), exist_ok=True)
            tmp = self.cache_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            os.replace(tmp, self.cache_path)
        except OSError:
            pass

    def get(self, force: bool = False) -> dict:
        now = time.time()
        if not force and self._data and now - self._data.get("fetched_at", 0) < self.ttl:
            return self._snapshot(self._data, now)
        chain, chain_err = _chain_from_daemon(self.timeout)
        if chain is None:
            chain, chain_err2 = _chain_from_xmrchain(self.timeout)
            chain_err = "%s | %s" % (chain_err, chain_err2)
        price, price_err = _price(self.timeout)
        if chain and price:
            data = {"difficulty": chain["difficulty"], "height": chain["height"],
                    "reward": chain["reward"], "price_usd": price["usd"], "price_egp": price["egp"],
                    "sources": [{"name": chain["source"], "url": chain["url"], "ok": True},
                                {"name": price["source"], "url": price["url"], "ok": True}],
                    "errors": [e for e in (chain.get("reward_note"), price.get("note"), chain_err, price_err) if e],
                    "fetched_at": now}
            self._save_cache(data)
            self._data = data
            return self._snapshot(data, now)
        cached = self._load_cache()
        errors = [e for e in (chain_err, price_err) if e]
        if cached:
            cached = dict(cached)
            cached["errors"] = errors
            self._data = cached
            return self._snapshot(cached, now)
        return {"ok": False, "stale": True, "errors": errors or ["no data"],
                "difficulty": 0.0, "reward": 0.0, "price_usd": 0.0, "price_egp": 0.0,
                "height": 0, "net_hashrate": 0.0, "age_seconds": None, "sources": []}

    # -- non-blocking access -------------------------------------------
    def cached(self) -> dict:
        """What we already know, without ever touching the network.

        The panel answers /api/state on the browser's polling thread. Fetching
        from four public endpoints there froze the whole page for as long as
        the slowest source took to time out (16 seconds with both Monero
        daemon nodes unreachable), which is indistinguishable from a dead UI.
        """
        now = time.time()
        data = self._data
        if not data:
            data = self._load_cache()
            if data:
                self._data = data
        if data:
            return self._snapshot(data, now)
        return {"ok": False, "stale": True, "errors": ["no data yet"],
                "difficulty": 0.0, "reward": 0.0, "price_usd": 0.0, "price_egp": 0.0,
                "height": 0, "net_hashrate": 0.0, "age_seconds": None, "sources": []}

    def refresh_async(self) -> bool:
        """Fetch in the background if the data is older than the TTL.

        Returns True when a refresh is running after this call, so a caller can
        tell "fresh" from "asked for fresh".
        """
        now = time.time()
        with self._lock:
            if self._refreshing:
                return True
            if self._data and now - float(self._data.get("fetched_at") or 0) < self.ttl:
                return False
            self._refreshing = True
        threading.Thread(target=self._refresh, daemon=True).start()
        return True

    def _refresh(self) -> None:
        try:
            self.get(force=True)
        except Exception:  # noqa: BLE001 - a background refresh never raises
            pass
        finally:
            with self._lock:
                self._refreshing = False

    def _snapshot(self, data: dict, now: float) -> dict:
        diff = float(data.get("difficulty") or 0)
        out = dict(data)
        out["ok"] = diff > 0 and float(data.get("price_usd") or 0) > 0
        out["net_hashrate"] = diff / 120.0 if diff else 0.0
        out["age_seconds"] = int(now - float(data.get("fetched_at") or now))
        out["stale"] = out["age_seconds"] > max(self.ttl * 5, 600)
        return out
