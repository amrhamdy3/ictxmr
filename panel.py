#!/usr/bin/env python3
"""ICTXMR - a two-button local Monero miner.

    python3 panel.py            # start the dashboard and open the browser
    python3 panel.py --check    # print what this machine can hash, then exit
    python3 panel.py --install  # download and verify the official XMRig binary
"""
from __future__ import annotations

import argparse
import os
import sys
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from xmrpanel import __version__, cpu as cpu_mod, earnings as earn_mod, server as srv  # noqa: E402
from xmrpanel.network import NetworkClient  # noqa: E402
from xmrpanel.xmrig import binary_version, find_binary, install  # noqa: E402


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def do_check(root: str) -> int:
    info = cpu_mod.detect()
    rec = cpu_mod.recommend_threads(info)
    print("CPU      : %s" % info.model)
    print("cores    : %d physical / %d logical" % (info.physical_cores, info.logical_cores))
    print("L3 cache : %.1f MiB" % (info.l3_bytes / (1024 * 1024)))
    print("hugepages: %d total, %d free" % (info.hugepages_total, info.hugepages_free))
    print("threads  : %d  (bound by %s)" % (rec["threads"], rec["bound_by"]))
    print("why      : %s" % rec["text"]["en"])
    print("why (ar) : %s" % rec["text"]["ar"])
    net = NetworkClient(os.path.join(root, "data", "network_cache.json")).get()
    if net.get("ok"):
        print("network  : difficulty %.0f, reward %.6f XMR, XMR/USD %.2f (%.0fs old)"
              % (net["difficulty"], net["reward"], net["price_usd"], net["age_seconds"]))
        print("note     : hashrate is measured by running the miner, not by this check.")
    else:
        print("network  : unavailable (%s)" % "; ".join(net.get("errors") or []))
    binary = find_binary(root)
    print("xmrig    : %s" % (binary or "not installed (run: python3 panel.py --install)"))
    return 0


def main() -> int:
    _utf8_console()
    parser = argparse.ArgumentParser(description="ICTXMR - a two-button local Monero miner")
    parser.add_argument("--port", type=int, default=8787, help="local port for the dashboard (default 8787)")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default 127.0.0.1, local only)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    parser.add_argument("--check", action="store_true", help="print CPU and thread recommendation, then exit")
    parser.add_argument("--install", action="store_true", help="download and verify XMRig, then exit")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    args = parser.parse_args()

    if args.version:
        print("ictxmr %s" % __version__)
        return 0
    if args.check:
        return do_check(ROOT)
    if args.install:
        print("Installing XMRig from the official GitHub release...")
        res = install(ROOT)
        print("installed: %s (XMRig %s, sha256 %s)" % (res["path"], res["version"], res["sha256"][:16]))
        return 0

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("Refusing to bind %s: the panel controls a miner and stays on this machine." % args.host)
        return 2

    panel = srv.Panel(ROOT, host=args.host, port=args.port)
    orphan = panel.miner.cleanup_orphan()
    if orphan:
        print("Stopped a miner left running by a previous session (pid %s)." % orphan["killed_orphan_pid"])
    panel.start_background()
    web_dir = os.path.join(ROOT, "xmrpanel", "web")
    httpd = srv.make_server(panel, args.host, args.port, web_dir)
    shown_host = "127.0.0.1" if args.host == "localhost" else args.host
    if ":" in shown_host:
        # An IPv6 literal needs brackets in a URL, or the port reads as part of it.
        shown_host = "[%s]" % shown_host
    url = "http://%s:%d/?token=%s" % (shown_host, args.port, panel.token)
    binary = find_binary(ROOT)
    print("")
    print("  ICTXMR %s" % __version__)
    print("  CPU: %s  (%d cores, %.1f MiB L3)" % (panel.cpu.model, panel.cpu.physical_cores,
                                                  panel.cpu.l3_bytes / (1024 * 1024)))
    print("  Recommended threads: %d" % panel.recommend["threads"])
    print("  Created by Amr Hamdy")
    print("  XMRig: %s" % (("%s (v%s)" % (binary, binary_version(binary))) if binary else "not installed - use the Install button in the panel"))
    print("")
    print("  Open: %s" % url)
    print("  (the token in the link is required; the panel listens on this machine only)")
    print("  Press Ctrl+C to stop the panel and the miner.")
    print("")
    if not args.no_browser:
        threading.Thread(target=srv.open_ui, args=(url,), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        panel.shutdown()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
