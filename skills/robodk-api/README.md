# RoboDK API path resolution

`robodk_api.paths` — the single shared implementation of RoboDK install-root and library-path
resolution: `robodk_root_candidates()`, `resolve_robodk_root()`, `resolve_robodk_library_dir()`.

Any tool that has to locate a RoboDK install before it can connect can import this module
instead of hardcoding a path or keeping its own copy of the search.

## Install

```bash
pip install .
```

## Quick check

```bash
python3 -c "from robodk_api import resolve_robodk_root; print(resolve_robodk_root())"
```

## Env overrides

- `ROBODK_ROOT` / `ROBODK_HOME` — RoboDK install directory.
- `ROBODK_LIBRARY` — RoboDK Library directory (defaults to `<root>/Library`).
