"""Mining economics: expected XMR from hashrate, and profit against electricity.

Expected coins per day, with D = network difficulty, R = block reward,
h = our hashrate, T = 120 s target block time:

    network hashrate  H = D / T
    our share of the network = h / H
    blocks per day = 86400 / T = 720
    XMR/day = 720 * R * h / H = 86400 * R * h / D

Everything is a long-run average; variance at low hashrate is huge, which the
UI states plainly.
"""
from __future__ import annotations

SECONDS_PER_DAY = 86400.0
TARGET_BLOCK_TIME = 120.0


def xmr_per_day(hashrate: float, difficulty: float, reward: float) -> float:
    if hashrate <= 0 or difficulty <= 0 or reward <= 0:
        return 0.0
    return hashrate * SECONDS_PER_DAY * reward / difficulty


def network_hashrate(difficulty: float) -> float:
    return difficulty / TARGET_BLOCK_TIME if difficulty > 0 else 0.0


def project(hashrate: float, difficulty: float, reward: float, price_usd: float,
            price_egp: float, watts: float, price_per_kwh: float, currency: str = "EGP") -> dict:
    per_day = xmr_per_day(hashrate, difficulty, reward)
    kwh_day = max(0.0, watts) / 1000.0 * 24.0
    cost_day = kwh_day * max(0.0, price_per_kwh)
    currency = (currency or "EGP").upper()
    price_local = price_egp if currency == "EGP" else price_usd
    revenue_day = per_day * (price_local or 0.0)
    net_day = revenue_day - cost_day
    break_even_hashrate = 0.0
    if difficulty > 0 and reward > 0 and price_local > 0:
        # hashrate where revenue == cost
        break_even_hashrate = cost_day / price_local * difficulty / (SECONDS_PER_DAY * reward)
    net_hash = network_hashrate(difficulty)
    return {
        "hashrate": hashrate,
        "xmr_day": per_day,
        "xmr_week": per_day * 7.0,
        "xmr_month": per_day * 30.0,
        "xmr_year": per_day * 365.0,
        "usd_day": per_day * (price_usd or 0.0),
        "local_day": revenue_day,
        "currency": currency,
        "price_usd": price_usd,
        "price_local": price_local,
        "watts": watts,
        "price_per_kwh": price_per_kwh,
        "kwh_day": kwh_day,
        "cost_day": cost_day,
        "net_day": net_day,
        "net_month": net_day * 30.0,
        "break_even_hashrate": break_even_hashrate,
        "profitable": net_day > 0,
        "share_of_network": (hashrate / net_hash) if net_hash > 0 else 0.0,
        # Expected time to find one block at this hashrate, in days.
        "days_per_block": (difficulty / hashrate / SECONDS_PER_DAY) if hashrate > 0 else 0.0,
        "seconds_per_share_1": (1.0 / hashrate) if hashrate > 0 else 0.0,
    }
