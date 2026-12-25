"""Settings store (JSON on disk, local only)."""
from __future__ import annotations

import copy
import json
import os

POOL_PRESETS = [
    {"id": "supportxmr", "name": "SupportXMR", "host": "pool.supportxmr.com", "port": 3333,
     "tls_port": None, "note": {"en": "Large pool, 0.6% fee, no registration.",
                                "ar": "بول كبير، عمولة 0.6%، بدون تسجيل."}},
    {"id": "hashvault", "name": "HashVault", "host": "pool.hashvault.pro", "port": 3333,
     "tls_port": 443, "note": {"en": "Large pool, 0.9% fee, TLS on port 443.",
                               "ar": "بول كبير، عمولة 0.9%، وTLS على بورت 443."}},
    {"id": "xmrpool", "name": "xmrpool.eu", "host": "xmrpool.eu", "port": 3333,
     "tls_port": 443, "note": {"en": "Smaller EU pool.", "ar": "بول أوروبي أصغر."}},
    {"id": "custom", "name": "Custom", "host": "", "port": 3333, "tls_port": None,
     "note": {"en": "Any pool: host and port.", "ar": "أي بول: الهوست والبورت."}},
]

DEFAULTS = {
    "pool": {"host": "pool.supportxmr.com", "port": 3333, "tls": False, "preset": "supportxmr"},
    "wallet": "",
    "worker": "",
    "threads": None,          # None = use the recommendation
    "electricity": {"watts": 120.0, "price_per_kwh": 2.50, "currency": "EGP"},
    "language": "ar",
    "xmrig": {"path": None},
}


def _merge(base: dict, incoming: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (incoming or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


class Store:
    def __init__(self, path: str):
        self.path = path
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self) -> dict:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if not isinstance(loaded, dict):
                # A settings file that was hand-edited into a list or a number
                # used to raise AttributeError out of _merge and take the whole
                # panel down with it. Defaults are the right answer here.
                raise ValueError("settings file does not hold a JSON object")
            self.data = _merge(DEFAULTS, loaded)
        except (OSError, ValueError):
            self.data = copy.deepcopy(DEFAULTS)
        return self.data

    def save(self) -> None:
        # dirname() of a bare filename is "", and makedirs("") raises, so the
        # path is resolved first.
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2, ensure_ascii=False)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)

    def update(self, patch: dict) -> dict:
        self.data = _merge(self.data, patch)
        self.save()
        return self.data


def mask_wallet(wallet: str) -> str:
    wallet = (wallet or "").strip()
    if len(wallet) <= 12:
        return wallet
    return wallet[:6] + "..." + wallet[-4:]
