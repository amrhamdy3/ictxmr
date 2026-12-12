# Third-party notices

## XMRig (not bundled)

ICTXMR does not ship a miner. It downloads XMRig at first run from the official release page
(https://github.com/xmrig/xmrig/releases), checks the archive's SHA-256 against the `SHA256SUMS`
published in that same release, and only then unpacks and uses it.

XMRig is Copyright (c) 2018-2026 xmrig.com and contributors, licensed under GPLv3.
Source: https://github.com/xmrig/xmrig

## CPython embeddable runtime (Windows package only)

The portable Windows package contains the official CPython embeddable amd64 runtime from
https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip
(PSF licence: https://docs.python.org/3/license.html). The SHA-256 of the archive used is recorded in
`BUILD-INFO.txt` inside the package, so it can be compared with the file on python.org.

## Network data

Monero difficulty and block reward come from public Monero daemon JSON-RPC nodes and xmrchain.net.
The XMR price comes from CoinGecko, with Kraken and open.er-api.com as fallbacks.
