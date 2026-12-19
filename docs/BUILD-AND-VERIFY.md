# Build and verify ICTXMR from source

Everything here runs on Linux, macOS and Windows. Nothing needs a wallet, a
pool or XMRig. The only network access is the one-time download of the official
CPython embeddable runtime when you build the portable package.

Requires Python 3.8 or newer and no third-party packages.

## 1. Get the sources

```sh
git clone https://github.com/amrhamdy3/ictxmr
cd ictxmr
```

## 2. Run the tests

Four files, all plain `unittest`, all offline:

```sh
python3 tests/test_core.py        # 19 tests: address checksum, earnings maths, thread recommendation
python3 tests/test_security.py    # 18 tests: archive safety, XMRig download trust chain, the local HTTP server
python3 tests/test_regressions.py #  6 tests: defects that were found and fixed (see the bottom of this page)
python3 tests/test_packaging.py   # 14 tests: the package manifest, the content hash and the verifier
```

Each prints `OK` and a test count on success. The same four commands are what
the `ci` workflow runs on every push, on Linux and Windows, with Python 3.8,
3.10 and 3.12.

## 3. Run it from source

```sh
python3 panel.py            # starts the panel on 127.0.0.1:8787 and opens your browser
python3 panel.py --check    # prints CPU, thread recommendation and live network numbers, then exits
python3 panel.py --version
```

The panel prints a link with a per-run token in it. Nothing binds anywhere
except localhost.

## 4. Build the portable Windows package

```sh
python3 tools/build_windows_portable.py
```

The first build downloads
`python-3.12.8-embed-amd64.zip` from python.org once into `build/`, and stops if
the archive does not match the SHA-256 pinned in the script
(`PY_SHA256`). It then writes:

```
dist/ICTXMR-<version>-windows-x64-portable.zip
dist/SHA256SUMS
```

`BUILD-INFO.txt` inside the package records the source commit, the platform and
Python that built it, the SHA-256 of the interpreter archive, the content hash
of the package, and a full per-file hash list.

## 5. The two hashes, and what each one answers

| value | answers | where it is published |
| --- | --- | --- |
| SHA-256 of the `.zip` | "is the file I downloaded the file you built?" | `SHA256SUMS`, next to the archive |
| `content_sha256` | "does this package contain exactly these files, whoever built it?" | inside `BUILD-INFO.txt`, and in the release notes |

The content hash is a SHA-256 over every packaged path (written with forward
slashes, so it does not change with the operating system) and the SHA-256 of
that file's bytes, sorted. `BUILD-INFO.txt` is excluded, because it carries the
hash.

The archive itself is built with fixed entry order and fixed timestamps, so the
same commit on the same runner image produces byte-identical archives: the
`portable` workflow builds twice on each operating system and fails if the two
archives differ. The archive bytes can still differ between operating systems,
because the zlib that compresses it differs between them. That is why the
content hash exists and why it, not the archive hash, is the reproducibility
claim. The archive hash is the value you check a download against.

## 6. Verify a package you downloaded

```sh
# 1. the archive is the one that was published
sha256sum -c SHA256SUMS          # macOS: shasum -a 256 -c SHA256SUMS

# 2. the archive's contents match what the package says it contains
python3 tools/build_windows_portable.py --verify-zip dist/ICTXMR-*.zip

# 3. optionally pin the content hash you expect
python3 tools/build_windows_portable.py --verify-zip dist/ICTXMR-*.zip \
    --expect-content-sha256 <the content_sha256 from BUILD-INFO.txt or the release notes>
```

`--verify-zip` recomputes the content hash from the archive and compares it with
the value recorded inside that same archive. It exits 0 when they match and 1
when they do not. You can read `BUILD-INFO.txt` without unzipping:

```sh
unzip -p dist/ICTXMR-*.zip ICTXMR/BUILD-INFO.txt | head -20
```

Step 2 on its own proves the archive is internally consistent. It does not
prove the archive came from this project; step 1 against the published
`SHA256SUMS`, from the release page or the workflow run that produced it, is
what does that.

## 7. Publish a release

Releases are cut from a tag, never by hand. The tag names the release, and the
archive inside it is named after the version in `xmrpanel/__init__.py`, so bump
that first:

```sh
git tag vX.Y.Z            # the version you are cutting
git push origin vX.Y.Z
```

Without a clone, the same workflow can be started by hand with the tag in its
`tag` input; it creates the tag on `main` and publishes from there.

The `portable` workflow then builds the package on Linux and Windows, checks
that both content hashes agree, runs the Windows launch smoke against the
downloaded archive, and creates the GitHub Release with the archive and
`SHA256SUMS` attached. If any of those steps fails, no release is published.

## 8. What is deliberately not here

- No code signing. The launcher and the package are unsigned, so Windows
  SmartScreen may warn once.
- XMRig is not bundled and not built here. It is downloaded at first run from
  the official release and checked against that release's `SHA256SUMS`.
- No third-party audit. These are ordinary engineering checks.

## 9. Defects fixed on the way to this page

- `xmrpanel/cpu.py` crashed with `IndexError` on a machine whose
  `/proc/cpuinfo` has no `cpu cores` line, which containers and some virtual
  machines do not. Covered by `tests/test_regressions.py`.
- The package manifest wrote paths with `os.path.relpath`, so it used
  backslashes on Windows and forward slashes on Linux and the content hash
  depended on the operating system that built it. It now normalises to forward
  slashes. Covered by `tests/test_packaging.py`.
- `BUILD-INFO.txt` said it was built on `linux-x86_64` even when the Windows
  runner built it. It now records the real platform.
- The Monero daemon list contained the same node twice, so a failure against
  that node was retried against itself. Covered by `tests/test_regressions.py`.
- CI used to commit the built ZIP and screenshots back into the repository on
  every push. It no longer does; see section 7.
