# ICTXMR

[github.com/amrhamdy3/ictxmr](https://github.com/amrhamdy3/ictxmr)

[![ci](https://github.com/amrhamdy3/ictxmr/actions/workflows/ci.yml/badge.svg)](https://github.com/amrhamdy3/ictxmr/actions/workflows/ci.yml)
[![portable](https://github.com/amrhamdy3/ictxmr/actions/workflows/portable.yml/badge.svg)](https://github.com/amrhamdy3/ictxmr/actions/workflows/portable.yml)

A two-button Monero miner for normal computers: paste your wallet once, press **Start**, press **Stop**.
ICTXMR is a small local panel that runs the real [XMRig](https://github.com/xmrig/xmrig) miner on your own machine and
shows you, in plain numbers, whether it is working and what it actually earns - including when the honest answer is that
it earns less than the electricity.

> هذا التطبيق لوحة محلية صغيرة تشغّل برنامج XMRig الحقيقي على جهازك، وتوريك بالأرقام: هل التعدين شغال فعلاً، وهو بيكسب
> قد إيه بالظبط. زر تشغيل وزر إيقاف، وبس.

**تم الإنشاء من قبل Amr Hamdy** · **Created by Amr Hamdy**

---

## العربية

### إيه ده؟
لوحة تعدين مونيرو (XMR) محلية، بواجهة عربية وإنجليزية، بتلف حوالين XMRig الرسمي:

- بتشغّل وتوقف التعدين بزر واحد.
- بتقيس هاشريت جهازك الحقيقي من XMRig نفسه (مش تقدير).
- بتوريك الأسهم المقبولة والمرفوضة من البول، ولسه مستني أول سهم قد إيه.
- بتحسب XMR في اليوم/الأسبوع/الشهر على صعوبة الشبكة الحالية وسعر XMR الحالي، وبتقارنها بتكلفة الكهرباء.
- لو التعدين مش مغطي الكهرباء، بتقولها بصراحة في أول الشاشة، بالأحمر، من غير ما تخبيها.

### ويندوز: نسخة بورتابول (64-بت)
الملف المنشور موجود في GitHub Release بتاع `v1.0.3`، ونسخة أقدم محفوظة في الريبو في `ci/ICTXMR-tested.zip`: 11,144,921 بايت،
والـ SHA-256 بتاعه `e0bee2490d6055ef8a144c757d1cc57e3a830e143bb9ca8651ef743e559197b1`:
<https://github.com/amrhamdy3/ictxmr/raw/3ffcda5c50b03277f744f4d9dc3a51c046c4fd0f/ci/ICTXMR-tested.zip>

اللينك مثبّت على الكوميت `3ffcda5`، فلو الـ CI بنى ملف تاني في `ci/` بعد كده، اللينك ده مش هيتغيّر. الملف اتجرب على
ويندوز x64 إنه بيفتح ويقفل من غير أخطاء — ده اختبار فتح/قفل بس، والتعدين نفسه ما اتجربش في الاختبار ده.
1. فك الضغط في أي مكان (مش لازم تسطّب حاجة، ومش محتاج Python على الجهاز).
2. دبل كليك على `ICTXMR.cmd`.
3. المتصفح هيفتح على اللوحة. حط عنوان المحفظة ودوس **تشغيل التعدين** — أول مرة بينزّل XMRig لوحده، واللوحة بتوريك كل خطوة.

الجوّه: كود التطبيق + نسخة Python الرسمية المحمولة (CPython 3.12.8 embeddable amd64) + مشغّل. XMRig مش مضموم في الملف،
بينزّل أول مرة من الإصدار الرسمي بعد التحقق من الـ SHA-256. محتاج إنترنت أول مرة.
ملاحظة: الملف مش موقّع بكود توقيع، فـ Windows SmartScreen ممكن يحذّر أول مرة (More info → Run anyway).

### التشغيل من السورس
```bash
python3 panel.py
```
هيطبع لك لينك زي `http://127.0.0.1:8787/?token=...` ويفتح المتصفح. اللوحة بتشتغل على جهازك بس (127.0.0.1)، والتوكن في
اللينك بيمنع أي موقع تاني من إنه يتحكم في المعدن.

محتاج: Python 3.8+ (مفيش أي مكتبات خارجية)، وإنترنت لتحميل XMRig ولقراءة بيانات الشبكة والسعر.

الاختبارات وبناء النسخة البورتابول والتحقق من الملف اللي نزّلته: [docs/BUILD-AND-VERIFY.md](docs/BUILD-AND-VERIFY.md)
(الصفحة بالإنجليزي).

أول مرة: دوس **تشغيل التعدين** وبس. اللوحة بتنزّل النسخة الرسمية من XMRig من GitHub، بتتأكد من الـ SHA-256 بتاعتها قبل ما تفكها، وبعدها بتشغّل المعدن وتستنى اتصال البول — وكل خطوة من دول ظاهرة على الشاشة باسمها وثوانيها، مع شريط تقدّم للتنزيل.

### محتاج عنوان مونيرو
مونيرو مش بتاخد عنوان Ethereum (اللي بيبدأ بـ 0x). العنوان لازم يبدأ بـ 4 (أو 8 لو عنوان فرعي). لو معندكش:
[getmonero.org/downloads](https://www.getmonero.org/downloads/) — المحفظة الرسمية (GUI/CLI)، أو Cake Wallet على الموبايل.
العنوان بيفضل على جهازك: بيتكتب في ملف إعدادات محلي، وبيتبعت للبول اللي انت مختاره بس، ومش بيتبعت لأي حد تاني.

### الإعدادات المتقدمة (اختيارية)
البول، البورت، TLS، عدد الثريدات، اسم الجهاز، استهلاك الواط، سعر الكيلوواط/ساعة، نسخة XMRig، وسجل XMRig — كلها مخفية
تحت "إعدادات متقدمة". الافتراضيات مضبوطة: بول معروف بدون تسجيل، عدد ثريدات محسوب من كاش L3، وسايبين نواة فاضية
للنظام من 4 أنوية وطالع.

### الأرقام الحقيقية (مهم)
التعدين بالمعالج على مونيرو **مش مربح** لمعظم الناس، والتطبيق بيقولك كده على طول بدل ما يجمّل الصورة.
قياس فعلي على جهاز افتراضي (1 vCPU Xeon 8375C، 54 ميجا L3، من غير huge pages) في 2026-12-12:

| | |
|---|---|
| الهاشريت المقاس | 43–45 H/s (أعلى 46.4) |
| XMR في اليوم | ~3.1e-6 XMR |
| قيمة التعدين في اليوم | ~0.001 دولار (~0.05 جنيه) |
| كهرباء (60 واط × 2.50 جنيه/ك.و.س) | ~3.6 جنيه في اليوم |
| الصافي | **خسارة ~3.5 جنيه في اليوم** |
| الهاشريت المطلوب للتعادل | ~2,550 H/s |

جهاز مكتبي حديث بيوصل عادة 500–2000 H/s، وده برضه غالباً أقل من تكلفة الكهرباء. التطبيق مش بيحاول يقنعك بالعكس.

### الزر حاسس إنه واقف أول مرة؟
أول تشغيل بينزّل XMRig ويفك ضغطه، بيجهّز RandomX، وبعدها بيستنى اتصال البول — وده ممكن ياخد من ثواني لدقايق على نت بطيء.
من أول ضغطة، اللوحة بتكتب اسم الخطوة اللي هي فيها وبتعدّ الثواني، وشريط التقدّم بيتحرك مع التنزيل. لو حصل خطأ حقيقي،
اللوحة بتقوله بالعربي وبتقول تعمل إيه، ومش بتسيب الشاشة ساكتة.

---

## English

### What it is
A local Monero (XMR) mining panel, Arabic and English, wrapped around the official XMRig miner:

- One button to start, one to stop.
- Hashrate measured from XMRig itself, live: current, 10-minute average, 15-minute average, peak, sparkline.
- Accepted and rejected shares from the pool, plus how long the next share should take at your hashrate and pool difficulty.
- XMR per day / week / month at the live network difficulty and live XMR price, against the electricity cost you enter.
- If mining does not cover electricity, the top of the window says so in plain words and in red.

### Windows: portable 64-bit build
Builds are published from a tag. Push `v1.0.3` and the `portable` workflow builds the package on Linux and Windows,
checks that both builds have the same content hash, runs a Windows launch smoke on the archive it is about to publish,
and attaches that archive plus `SHA256SUMS` to the GitHub Release for the tag. Nothing is committed back into the
repository, and no release is published if any of those checks fails.

To check a package before you run it: `sha256sum -c SHA256SUMS`, then
`python3 tools/build_windows_portable.py --verify-zip <file>`. Both steps, and what each one proves, are in
[docs/BUILD-AND-VERIFY.md](docs/BUILD-AND-VERIFY.md).

A frozen earlier build is still kept in this repository at `ci/ICTXMR-tested.zip`, 11,144,921 bytes, SHA-256
`e0bee2490d6055ef8a144c757d1cc57e3a830e143bb9ca8651ef743e559197b1`, pinned to commit `3ffcda5`:
<https://github.com/amrhamdy3/ictxmr/raw/3ffcda5c50b03277f744f4d9dc3a51c046c4fd0f/ci/ICTXMR-tested.zip>

It was tested on Windows x64 to launch and exit cleanly; that is a launch/exit smoke, not a mining test. It is older
than the sources on this page, so prefer a release build. The copy on `main` has been rebuilt since, so hash the file at
the pinned commit (or use the link above), not the one in the branch head.
1. Unzip anywhere - no installer, no admin rights, no Python on the machine.
2. Double-click `ICTXMR.cmd`.
3. The panel opens in your browser. Paste your address and press **Start**; the first start downloads XMRig by itself and shows each step.

Inside: the app sources, the official CPython 3.12.8 embeddable amd64 runtime, and the launcher. XMRig is not bundled; it is
downloaded on first run from the official release with its SHA-256 checked. Internet is needed the first time.
The launcher is not code-signed, so Windows SmartScreen may warn once (More info -> Run anyway).

### Run from source
```bash
python3 panel.py
```
It prints a link like `http://127.0.0.1:8787/?token=...` and opens your browser. The panel listens on 127.0.0.1 only, and
the token in the link stops any other web page from driving your miner.

Needs Python 3.8+ (no third-party packages) and internet for the XMRig download and for network/price data.

### Tests, build and verify
```bash
python3 tests/test_core.py          # address checksum, earnings maths, thread recommendation
python3 tests/test_security.py      # archive safety, XMRig trust chain, the local HTTP server
python3 tests/test_regressions.py   # defects found and fixed
python3 tests/test_packaging.py     # package manifest, content hash, verifier
python3 tools/build_windows_portable.py                    # builds dist/ and dist/SHA256SUMS
python3 tools/build_windows_portable.py --verify-zip FILE  # recomputes a package's content hash
```
All four test files are offline. The same commands run in the `ci` workflow on every push, on Linux and Windows, with
Python 3.8, 3.10 and 3.12. The full walkthrough, including how to check a downloaded package and how a release is cut,
is in [docs/BUILD-AND-VERIFY.md](docs/BUILD-AND-VERIFY.md).

First time: press **Start**. It downloads the official release of XMRig from GitHub, checks its SHA-256 against the
release's own SHA256SUMS before unpacking, then starts the miner and waits for the pool - and every one of those steps
is named on screen with its elapsed time, with a progress bar for the download.

### You need a Monero address
Monero does not accept an Ethereum address (0x...). A Monero address starts with 4 (or 8 for a subaddress). If you do not
have one: [getmonero.org/downloads](https://www.getmonero.org/downloads/) for the official wallet (GUI/CLI), or Cake Wallet
on mobile. Your address stays on your machine: it is written to a local settings file, sent to the pool you chose, and
nowhere else. There is no telemetry and no hardcoded wallet in this repository.

### Advanced settings (optional)
Pool, port, TLS, thread count, worker name, watts, price per kWh, XMRig version, XMRig log. Defaults are sensible: a
well-known pool with no registration, threads computed from L3 cache, and one core left free for the system on machines
with 4 or more cores.

### What it actually earns
CPU mining Monero is **not profitable** for most people, and the app says so instead of hiding it. Measured on a test VM
(1 vCPU Xeon 8375C, 54 MiB L3, no huge pages) on 2026-12-12:

| | |
|---|---|
| Measured hashrate | 43–45 H/s (peak 46.4) |
| Accepted shares | 2 in 309 seconds, 0 rejected |
| XMR per day | ~3.1e-6 XMR |
| Mining value per day | ~$0.001 (~0.05 EGP) |
| Electricity (60 W at 2.50 EGP/kWh) | ~3.6 EGP per day |
| Net | **~3.5 EGP loss per day** |
| Break-even hashrate | ~2,550 H/s |

A modern desktop CPU does roughly 500–2000 H/s and still usually loses money at household electricity prices. The panel
does not pretend otherwise.

### Why your antivirus will complain
Miners are the most abused software on the planet: most "free download" miners are installed on machines that do not
belong to the person running them, so antivirus vendors classify miner binaries as riskware/coinminers, and they often
keep that verdict even when the file is clean. XMRig itself is open source (GPLv3) and its own issue tracker has this
complaint from 2017 onward (xmrig/xmrig#85), and vendors such as Bitdefender say outright that the detection will stay.

What this app does about it:
- It never ships or hides a miner. XMRig is downloaded from the official GitHub release and the SHA-256 is verified
  against `SHA256SUMS` from the same release before it is used.
- The binary sits in plain sight in `bin/`, and the panel tells you the version it is running.
- If Windows Defender or another product quarantines it, that is the usual verdict for a miner binary, not proof that
  this file was tampered with. Check the package's SHA-256 against the value in the download section before you decide
  anything. This README does not recommend turning off protection or adding an exclusion for the folder.
- The app itself is plain Python you can read: `xmrpanel/*.py`.

### Safety defaults
- Threads = min(physical cores, L3 MiB / 2) minus one core on machines with 4+ cores. RandomX is bound by L3 cache, and
  hyperthreads do not help.
- The miner is stopped when you close the panel. A leftover miner from a crashed session is killed on the next
  start on Linux, macOS and Windows, and only after the panel has confirmed the pid is really XMRig: it asks the
  operating system what that process is running, and a command line that merely mentions `xmrig` is not enough.
- The panel refuses to bind anything other than localhost.

### Troubleshooting
- **No shares for a long time**: normal at low hashrate. The shares card shows the expected time per share from your
  pool's difficulty; a 50 H/s machine on a pool with difficulty 10000 waits about 3-4 minutes per share, and blocks are
  far rarer.
- **Hashrate lower than expected**: no huge pages, a virtual machine, thermal throttling, or another program using the
  CPU. Compare current against the 10-minute average and peak in the same card.
- **"Network data is stale"**: the price or difficulty source did not answer; the panel keeps the last good values and
  says how old they are.
- **The button feels stuck on the first start**: a first start downloads and unpacks XMRig, sets up RandomX and waits
  for the pool, which can take from seconds to minutes on a slow line. From the moment you press it the panel names the
  step it is on and counts the seconds, and the download has a progress bar. A real failure says so in Arabic and says
  what to do about it; it never leaves the screen silent.

### Security: what is checked, and what is not

What the app does:
- **Miner binary trust chain.** XMRig is downloaded only from the official GitHub release. Both the archive URL and the
  `SHA256SUMS` URL must be inside that release, and every redirect is checked before the bytes are read, so a listing
  cannot point the checksum file at a host that then blesses any archive it likes. The archive's SHA-256 is checked
  against that `SHA256SUMS`. If GitHub's API is rate limited, the build falls back to a pinned official version
  (v6.27.0) - the checksum check is identical. Archives are unpacked by a guarded extractor that refuses absolute
  paths, `..` members, symlinks, hardlinks and oversized payloads.
- **Nothing runs that the panel did not install.** At install time the panel records the binary's SHA-256. At every start it
  recomputes the hash and refuses to run if the file is missing from the record, was not installed by the panel, or has
  changed since. A binary sitting on `PATH` is never used.
- **Local control surface.** The panel binds `127.0.0.1` only, refuses any other bind address, requires a per-run random
  token on every API call, rejects requests whose `Host` header is not the panel (DNS rebinding), rejects cross-origin
  POSTs, caps request bodies at 64 KB, and sends `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`,
  `X-Content-Type-Options: nosniff` and a strict CSP. The token is stripped from the address bar after load.
- **Consent.** Mining never starts on its own. The first Start requires ticking a consent box; the panel records it. There is
  no autostart, no schedule, no hidden mode, and the miner stops when the panel closes. A leftover miner from a crashed
  session is killed at the next start on Linux, macOS and Windows, and only after the panel confirms the pid belongs to
  XMRig by asking the operating system what that process is running.
- **No secrets in the package.** No wallet address, seed phrase or key is in the repository; runtime state (`data/`,
  `bin/`) is gitignored. A regression test scans the tree and fails if any valid Monero address other than the documented
  test vector appears.

What is not covered (known limits, please read):
- **The address is checked, not proven.** The panel checks the base58 and the checksum, the network byte, and that the
  two keys are not degenerate (a key no wallet can own). It does not prove that a well-formed address belongs to
  anyone, and it cannot: that would take the blockchain.
- **The wallet address is visible to other users on the same machine** while mining, because XMRig receives it on its
  command line. Use the panel on a single-user account or a machine you trust.
- XMRig's local API token is also passed on the command line; XMRig's API runs in restricted (read-only) mode.
- The Windows package is **not code-signed**. Windows SmartScreen and some antivirus products may flag the launcher
  and the downloaded miner - see the antivirus section.
- The `SHA256SUMS` file itself is not PGP-verified; trust rests on TLS to github.com plus that file.
- The Windows portable package bundles the official CPython embeddable runtime fetched over TLS from python.org. Its
  SHA-256 is pinned in `tools/build_windows_portable.py` (`PY_SHA256`), and the build refuses an archive that does not
  match, so the same value is in the source and in `BUILD-INFO.txt` inside the package. You can still compare it with
  the file on python.org yourself.
- No audit has been performed by a third party. These are ordinary engineering defences, not a guarantee.

### Licence and credits
MIT for this panel (see `LICENSE`). XMRig is a separate program under GPLv3, downloaded at runtime from its own release
page; this repository does not redistribute it. Monero network data comes from public Monero daemon RPC nodes and
xmrchain.net, prices from CoinGecko with Kraken as a fallback.
