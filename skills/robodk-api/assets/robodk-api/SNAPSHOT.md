# Bundled snapshot provenance

This folder is a copy of the `robodk` package, with one local change (see below): the
reference-implementation Python package (`pip install robodk`), developed in the [RoboDK-API](https://github.com/RoboDK/RoboDK-API)
repo.

- **Package version:** 6.1.1
- **Source:** the official PyPI release (`robodk-6.1.1-py3-none-any.whl`), extracted verbatim
- **Upstream license:** Apache-2.0 (per the wheel's own metadata) — not this repo's MIT
- **Snapshot date:** 2026-12-06 (previous snapshot: 6.0.2, taken 2026-10-05)
- **Files:** `__init__.py`, `robolink.py`, `robomath.py`, `robodialogs.py`, `robofileio.py`,
  `roboapps.py`, `robolinkutils.py` — no build artifacts/tests/examples.

Six files are byte-identical to the released 6.1.1 wheel; `robolink.py` carries the local change
below. Verify with (`robolink` is the one expected to differ):

```bash
pip download robodk==6.1.1 --no-deps -d /tmp/rdk && unzip -o -q /tmp/rdk/robodk-*.whl -d /tmp/rdk/x
for f in __init__ robolink robomath robodialogs robofileio roboapps robolinkutils; do
  cmp /tmp/rdk/x/robodk/$f.py robodk/$f.py && echo "OK $f"
done
```

## Local change: `-SKIPCOM_ALL` in the `ROBODK_AI` profiles (2026-12-30)

`robolink.py` differs from the 6.1.1 release in two places, both about one option:

- both `ROBODK_AI` profiles add `-SKIPCOM_ALL`;
- the class docstring lists the option.

Where the option stands among the arguments does not matter, and nothing reorders it.

`-SKIPCOM_ALL` stops RoboDK reporting the start and the end of the session to RoboDK's server.
Agents start and close RoboDK many times a day, and every one of those sessions was reported.
A RoboDK that knows the option prints `-SKIPCOM_ALL:"Done"` in its console. A RoboDK that does not know an option prints `"Invalid"` for it and
starts as usual, so the profiles stay usable with an older RoboDK.

When refreshing from a release that does not have the option in its profiles, put these edits
back: a diff of this file against the release shows them.

## Why a copy instead of a link

The API changes infrequently, so a local copy trades a small drift risk for guaranteed-available,
guaranteed-current-enough offline reference — no network access or separate RoboDK-API checkout
needed to answer "what's the real signature of `X`."

It also pins a known-good version. An arbitrary environment may have an older `pip install robodk`
first on `sys.path` (6.0.1 and earlier have no `Robolink.__enter__`/`__exit__` and no `ROBODK_AI`
support), which is why the skills prepend this directory rather than importing whatever is
installed.

## What changed from 6.0.2 to 6.1.1

- **Launching RoboDK on macOS and Linux** (6.1.1): `close_std_out=True`, a callable
  `close_std_out` and `args=["-DEBUG"]` used to kill or fail to reach the RoboDK they launched.
  After launching, `Connect()` now retries until RoboDK answers or `TIMEOUT_START` (new, 60 s)
  expires.
- **A lost connection raises `ConnectionError`** (6.1.1) in every receive function. Before, a
  reply that never came could spin forever on macOS and Linux.
- **`import_install()`** (6.1.0, 6.1.1): works on macOS and Linux (it could not start pip
  there), makes a freshly installed package importable without a restart, and on Windows raises
  `ImportError` instead of crashing when a module needs a newer Microsoft C runtime than the one
  PySide2 loaded.
- **`robodk.__version__`** (6.1.1) — the package can now say which version it is, also when it
  was not installed with pip, as here.
- **Requires Python 3.6** (6.1.1). It always did; the metadata said 3.5.
- `robodialogs.py` / `roboapps.py` (6.1.0): prefer PySide6, keep PySide2 and tkinter as
  fallbacks, and choose the Qt binding on first use rather than at import.
- `robofileio.py` (6.1.0): adds SFTP and FTPS transfers.
- `robomath.py`, `robolinkutils.py`: unchanged. The API surface (`Robolink`, `Item`, `Mat`) and
  `ROBODK_AI` handling are unchanged.

## Refreshing this snapshot

A straight overwrite from the latest release is correct **once that release has `-SKIPCOM_ALL`
in its `ROBODK_AI` profiles** (see "Local change" above; put the change back otherwise):

```bash
pip download robodk==<new-version> --no-deps -d /tmp/rdk
unzip -o -q /tmp/rdk/robodk-*.whl -d /tmp/rdk/x
cp /tmp/rdk/x/robodk/{__init__,robolink,robomath,robodialogs,robofileio,roboapps,robolinkutils}.py \
   skills/robodk-api/assets/robodk-api/robodk/
```

Then update the version/source/date fields above. Do this when `references/api-surface.md` /
`references/language-notes.md` are being refreshed anyway, or if you hit a signature mismatch
between this snapshot and a live RoboDK install.
