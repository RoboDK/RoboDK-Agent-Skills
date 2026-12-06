# Bundled snapshot provenance

This folder is a verbatim copy of the `robodk` package — the reference-implementation Python
package (`pip install robodk`), developed in the [RoboDK-API](https://github.com/RoboDK/RoboDK-API)
repo.

- **Package version:** 6.1.1
- **Source:** the official PyPI release (`robodk-6.1.1-py3-none-any.whl`), extracted verbatim.
  Also byte-identical to `Python/robodk/` in the RoboDK-API repository at the merge of its
  pull request #201 (commit `3698c58`)
- **Upstream license:** Apache-2.0 (per the wheel's own metadata) — not this repo's MIT
- **Snapshot date:** 2026-12-06 (previous snapshot: 6.0.2, taken 2026-10-05)
- **Files:** `__init__.py`, `robolink.py`, `robomath.py`, `robodialogs.py`, `robofileio.py`,
  `roboapps.py`, `robolinkutils.py` — unmodified from source, no build artifacts/tests/examples.

All seven files are byte-identical to the released 6.1.1 wheel. Verify with:

```bash
pip download robodk==6.1.1 --no-deps -d /tmp/rdk && unzip -o -q /tmp/rdk/robodk-*.whl -d /tmp/rdk/x
for f in __init__ robolink robomath robodialogs robofileio roboapps robolinkutils; do
  cmp /tmp/rdk/x/robodk/$f.py robodk/$f.py && echo "OK $f"
done
```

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

This copy has **no local modifications** — a straight overwrite from the latest release is correct:

```bash
pip download robodk==<new-version> --no-deps -d /tmp/rdk
unzip -o -q /tmp/rdk/robodk-*.whl -d /tmp/rdk/x
cp /tmp/rdk/x/robodk/{__init__,robolink,robomath,robodialogs,robofileio,roboapps,robolinkutils}.py \
   skills/robodk-api/assets/robodk-api/robodk/
```

Then update the version/source/date fields above. Do this when `references/api-surface.md` /
`references/language-notes.md` are being refreshed anyway, or if you hit a signature mismatch
between this snapshot and a live RoboDK install.

Historical note: before 2026-10-05 this folder carried pre-release changes taken from an unmerged
`ai-skill-improvements` branch (`ROBODK_AI`, context-manager support, extra `robolinkutils`
helpers). Those all shipped in 6.0.2, so the "merge, don't overwrite" caveat that used to live
here no longer applies.
