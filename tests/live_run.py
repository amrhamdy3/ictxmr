#!/usr/bin/env python3
"""Long-form live run used for verification: mines for N seconds, screenshots the
dashboard while it is mining, always stops the miner, writes a JSON result."""
from __future__ import annotations

import argparse, json, os, subprocess, sys, threading, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from xmrpanel import server as srv  # noqa: E402


def call(base, token, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method="POST" if data else "GET",
                                 headers={"X-Panel-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=300)
    ap.add_argument("--wallet-file", required=True, help="file containing the address to mine to")
    ap.add_argument("--pool-host", default="gulf.moneroocean.stream")
    ap.add_argument("--pool-port", type=int, default=10001)
    ap.add_argument("--port", type=int, default=8793)
    ap.add_argument("--shot", default="shots/dashboard.png")
    ap.add_argument("--shot-at", type=int, default=180)
    ap.add_argument("--watts", type=float, default=60.0)
    ap.add_argument("--kwh", type=float, default=2.50)
    a = ap.parse_args()
    wallet = open(a.wallet_file).read().strip()

    panel = srv.Panel(ROOT, port=a.port)
    panel.miner.cleanup_orphan()
    panel.start_background()
    web = os.path.join(ROOT, "xmrpanel", "web")
    httpd = srv.make_server(panel, "127.0.0.1", a.port, web)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % a.port
    tok = panel.token
    print("recommend:", panel.recommend["threads"], panel.recommend["bound_by"], flush=True)
    print("config:", call(base, tok, "/api/config", {
        "pool": {"host": a.pool_host, "port": a.pool_port, "tls": False, "preset": "custom"},
        "wallet": wallet, "worker": "panel-test", "threads": None,
        "electricity": {"watts": a.watts, "price_per_kwh": a.kwh, "currency": "EGP"}}).get("ok"), flush=True)
    print("start:", call(base, tok, "/api/miner/start", {}).get("ok"), flush=True)

    url = "%s/?token=%s" % (base, tok)
    t0 = time.time()
    shot_done = False
    while time.time() - t0 < a.seconds:
        el = time.time() - t0
        st = call(base, tok, "/api/state")
        m, e = st["miner"], st["earnings"]
        print("t=%5.0f %-9s now=%7.1f 60s=%7.1f avg10=%7.1f acc=%d rej=%d up=%ds xmr/d=%.3e"
              % (el, m["state"], m["hashrate"]["now"], m["hashrate"]["60s"], e["avg_10m"],
                 m["shares"]["accepted"], m["shares"]["rejected"], m["uptime"], e["xmr_day"]), flush=True)
        if not shot_done and el >= a.shot_at:
            shot_done = True
            try:
                subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu",
                                "--hide-scrollbars", "--user-data-dir=/tmp/chrome-prof",
                                "--window-size=1400,2300", "--virtual-time-budget=9000",
                                "--screenshot=" + a.shot, url], timeout=90,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print("screenshot written:", a.shot, os.path.getsize(a.shot), flush=True)
            except Exception as exc:  # noqa: BLE001
                print("screenshot failed:", exc, flush=True)
        time.sleep(6)

    final = call(base, tok, "/api/state")
    call(base, tok, "/api/miner/stop", {})
    out = {"pool": "%s:%d" % (a.pool_host, a.pool_port), "cpu": final["cpu"],
           "recommend": final["recommend"], "threads": final["config"]["threads"],
           "miner": {k: final["miner"][k] for k in ("hashrate", "shares", "uptime", "pool", "algo", "hugepages", "version")},
           "network": {k: final["network"].get(k) for k in ("difficulty", "reward", "price_usd", "price_egp", "height")},
           "earnings": final["earnings"], "last_session": final.get("last_session"),
           "log_tail": final["log"][-3000:]}
    json.dump(out, open("/tmp/live_run_result.json", "w"), indent=2, ensure_ascii=False)
    print("DONE", json.dumps({k: out["miner"][k] for k in ("shares", "hashrate")}), flush=True)
    panel.shutdown()
    httpd.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
