#!/usr/bin/env python3
"""Live verification: run the panel, mine to a real pool for N seconds, report.

    python3 tests/live_test.py --seconds 90 --wallet <address> \
        --pool-host pool.hashvault.pro --pool-port 3333 --port 8792

Everything goes through the panel's own HTTP API, the same routes the browser
uses. The miner is always stopped at the end.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from xmrpanel import server as srv  # noqa: E402


def _call(base, token, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method="POST" if data else "GET",
                                 headers={"X-Panel-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=90)
    ap.add_argument("--wallet", required=True)
    ap.add_argument("--pool-host", default="pool.hashvault.pro")
    ap.add_argument("--pool-port", type=int, default=3333)
    ap.add_argument("--port", type=int, default=8792)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--watts", type=float, default=60.0)
    ap.add_argument("--kwh", type=float, default=2.50)
    args = ap.parse_args()

    panel = srv.Panel(ROOT, port=args.port)
    orphan = panel.miner.cleanup_orphan()
    if orphan:
        print("cleaned orphan:", orphan)
    panel.start_background()
    web_dir = os.path.join(ROOT, "xmrpanel", "web")
    httpd = srv.make_server(panel, "127.0.0.1", args.port, web_dir)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % args.port
    token = panel.token

    print("threads recommended: %d (%s)" % (panel.recommend["threads"], panel.recommend["bound_by"]))
    cfg = _call(base, token, "/api/config", {
        "pool": {"host": args.pool_host, "port": args.pool_port, "tls": False, "preset": "custom"},
        "wallet": args.wallet, "worker": "panel-test",
        "threads": args.threads or None,
        "electricity": {"watts": args.watts, "price_per_kwh": args.kwh, "currency": "EGP"},
    })
    print("config ok:", cfg.get("ok"), cfg.get("error") or "")

    started = _call(base, token, "/api/miner/start", {})
    print("start:", started.get("ok"), started.get("error") or (started.get("job") or {}).get("stage"))
    # The start answers at once and does the slow part on its own thread; wait
    # until it leaves the "preparing/downloading/starting/connecting" steps.
    deadline = time.time() + 180
    while time.time() < deadline:
        job = _call(base, token, "/api/state")["start_job"]
        if not job["active"]:
            print("start finished:", job["stage"], job.get("error") or job.get("note") or "")
            break
        print("  step:", job["stage"], "%.1fs" % job["elapsed"], flush=True)
        time.sleep(2)

    samples = []
    t0 = time.time()
    while time.time() - t0 < args.seconds:
        st = _call(base, token, "/api/state")
        m, e, n = st["miner"], st["earnings"], st["network"]
        row = {"t": round(time.time() - t0, 1), "state": m["state"], "now": m["hashrate"]["now"],
               "avg60": m["hashrate"]["60s"], "acc": m["shares"]["accepted"], "rej": m["shares"]["rejected"],
               "uptime": m["uptime"], "avg10": round(e["avg_10m"], 1), "xmr_day": e["xmr_day"]}
        samples.append(row)
        print("t=%(t)5.1fs %(state)-9s now=%(now)7.1f H/s 60s=%(avg60)7.1f avg10=%(avg10)7.1f "
              "acc=%(acc)d rej=%(rej)d up=%(uptime)ds xmr/d=%(xmr_day).3e" % row)
        time.sleep(5)

    final = _call(base, token, "/api/state")
    stopped = _call(base, token, "/api/miner/stop", {})
    print("stop:", stopped.get("ok"))

    out = {
        "pool": "%s:%d" % (args.pool_host, args.pool_port),
        "cpu": final["cpu"],
        "recommend": final["recommend"],
        "threads_used": final["config"]["threads"],
        "network": {k: final["network"].get(k) for k in
                    ("difficulty", "height", "reward", "price_usd", "price_egp", "net_hashrate", "age_seconds")},
        "earnings": final["earnings"],
        "miner_final": {"state": final["miner"]["state"], "hashrate": final["miner"]["hashrate"],
                        "shares": final["miner"]["shares"], "uptime": final["miner"]["uptime"],
                        "pool": final["miner"]["pool"], "algo": final["miner"]["algo"],
                        "hugepages": final["miner"]["hugepages"], "version": final["miner"]["version"]},
        "samples": samples,
        "log_tail": final["log"][-2500:],
        "wallet": args.wallet,
    }
    with open("/tmp/live_test_result.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print("\n== summary")
    print(json.dumps({k: out[k] for k in ("threads_used", "network", "miner_final")}, indent=2, ensure_ascii=False))
    print("earnings:", json.dumps({k: out["earnings"][k] for k in
          ("hashrate", "xmr_day", "xmr_week", "xmr_month", "usd_day", "local_day", "cost_day",
           "net_day", "profitable", "break_even_hashrate", "hashrate_source")}, indent=2))
    panel.shutdown()
    httpd.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
