#!/usr/bin/env python3
"""Build the portable Windows x64 package.

Result: dist/ICTXMR-<version>-windows-x64-portable.zip containing

    ICTXMR/
      ICTXMR.cmd          double-click launcher (no installer, no admin rights)
      START-HERE.txt      four lines, Arabic and English
      panel.py
      xmrpanel/...
      README.md  LICENSE  THIRD-PARTY-NOTICES.md  BUILD-INFO.txt
      runtime/            official CPython embeddable amd64 runtime

Nothing here needs Windows to build, and nothing is compiled: the package is a
copy of the Python sources plus the official embeddable interpreter.

    python3 tools/build_windows_portable.py [--python-sha256 <hex>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY_VERSION = "3.12.8"
PY_URL = "https://www.python.org/ftp/python/%s/python-%s-embed-amd64.zip" % (PY_VERSION, PY_VERSION)
UA = "ictxmr-build/1.0"
APP_FILES = ["panel.py", "README.md", "LICENSE", "THIRD-PARTY-NOTICES.md"]
APP_DIRS = ["xmrpanel"]

START_HERE = """ICTXMR - portable Windows x64
================================
1. فك ضغط الملف في أي مكان (مش لازم تسطّب حاجة).
2. افتح المجلد واضغط دبل كليك على ICTXMR.cmd.
3. اللوحة هتفتح في المتصفح: حط عنوان محفظة مونيرو، دوس تسطيب XMRig، وبعدها تشغيل.

1. Unzip anywhere (nothing to install).
2. Double-click ICTXMR.cmd.
3. The panel opens in your browser: paste a Monero address, press Install XMRig, then Start.

محتاج إنترنت عشان ينزّل XMRig أول مرة ويقرأ سعر XMR وصعوبة الشبكة.
Internet is needed the first time for the XMRig download and for live price/difficulty.
"""

LAUNCHER = """@echo off
setlocal
cd /d "%~dp0"
title ICTXMR
echo ============================================================
echo  ICTXMR - Monero miner panel  ^|  created by Amr Hamdy
echo  The panel opens in your browser. Ctrl+C stops panel and miner.
echo ============================================================
echo.
"%~dp0runtime\\python.exe" "%~dp0panel.py" %*
echo.
echo ICTXMR stopped. Press any key to close this window.
pause >nul
"""


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: str) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as fh:
        shutil.copyfileobj(resp, fh)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python-sha256", default="", help="expected SHA-256 of the embeddable zip")
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "dist"))
    args = ap.parse_args()

    version = "1.0.0"
    init = open(os.path.join(ROOT, "xmrpanel", "__init__.py"), encoding="utf-8").read()
    for line in init.splitlines():
        if line.startswith("__version__"):
            version = line.split("=")[1].strip().strip('"\'')
    build = os.path.join(ROOT, "build")
    os.makedirs(build, exist_ok=True)
    os.makedirs(args.out_dir, exist_ok=True)

    py_zip = os.path.join(build, os.path.basename(PY_URL))
    if not os.path.isfile(py_zip):
        print("downloading", PY_URL)
        download(PY_URL, py_zip)
    py_sha = sha256(py_zip)
    print("embeddable python %s sha256=%s" % (PY_VERSION, py_sha))
    if args.python_sha256 and py_sha != args.python_sha256.lower():
        print("REFUSING: SHA-256 does not match --python-sha256", file=sys.stderr)
        return 2

    stage = os.path.join(build, "ICTXMR")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    for name in APP_FILES:
        src = os.path.join(ROOT, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(stage, name))
    for name in APP_DIRS:
        shutil.copytree(os.path.join(ROOT, name), os.path.join(stage, name),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    runtime = os.path.join(stage, "runtime")
    os.makedirs(runtime)
    with zipfile.ZipFile(py_zip) as zf:
        for info in zf.infolist():
            if info.filename.startswith("/") or ".." in info.filename.split("/"):
                raise SystemExit("unexpected member in python zip: %s" % info.filename)
        zf.extractall(runtime)

    with open(os.path.join(stage, "ICTXMR.cmd"), "w", newline="\r\n", encoding="utf-8") as fh:
        fh.write(LAUNCHER)
    with open(os.path.join(stage, "START-HERE.txt"), "w", newline="\r\n", encoding="utf-8") as fh:
        fh.write(START_HERE)

    listing = []
    for dirpath, dirnames, files in os.walk(stage):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for f in sorted(files):
            p = os.path.join(dirpath, f)
            listing.append("%s  %s" % (sha256(p)[:16], os.path.relpath(p, stage)))
    manifest = hashlib.sha256()
    for line in sorted(listing):
        manifest.update((line.split("  ", 1)[1] + " " + line.split("  ", 1)[0] + "\n").encode())
    content_sha = manifest.hexdigest()
    print("content sha256:", content_sha)

    info = {
        "app": "ICTXMR %s" % version,
        "created_by": "Amr Hamdy",
        "reproducible": "yes - fixed entry order and timestamps, no build clock in the archive",
        "built_on": "linux-x86_64 (packaging only; not executed on Windows here)",
        "python_runtime": {"version": PY_VERSION, "source": PY_URL, "sha256": py_sha},
        "xmrig": "not bundled; downloaded at first run from the official release, SHA-256 verified",
    }
    with open(os.path.join(stage, "BUILD-INFO.txt"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(info, indent=2) + "\n\nfiles:\n" + "\n".join(listing) + "\n")

    out = os.path.join(args.out_dir, "ICTXMR-%s-windows-x64-portable.zip" % version)
    if os.path.exists(out):
        os.remove(out)
    # Deterministic archive: fixed timestamps and a fixed entry order, so the same
    # sources always produce the same bytes and the same SHA-256 anywhere it is built.
    fixed_time = (2026, 1, 1, 0, 0, 0)
    entries = []
    for dirpath, dirnames, files in os.walk(stage):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for f in files:
            p = os.path.join(dirpath, f)
            entries.append((os.path.relpath(p, os.path.dirname(stage)).replace(os.sep, "/"), p))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zf:
        for arcname, p in sorted(entries):
            zinfo = zipfile.ZipInfo(arcname, date_time=fixed_time)
            # Stored, not deflated: deflate output differs between zlib builds,
            # which would make the same sources produce different bytes on
            # different machines. Stored keeps the package byte-identical
            # everywhere, so the archive that CI tests is the archive shipped.
            zinfo.compress_type = zipfile.ZIP_STORED
            zinfo.external_attr = (0o644 & 0xFFFF) << 16
            with open(p, "rb") as fh:
                zf.writestr(zinfo, fh.read())
    print("wrote", out, os.path.getsize(out), "bytes")
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
