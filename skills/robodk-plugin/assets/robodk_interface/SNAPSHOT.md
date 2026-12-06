# Bundled snapshot provenance

This folder is a verbatim copy of `robodk_interface/` from the
[Plug-In-Interface](https://github.com/RoboDK/Plug-In-Interface) repository: the headers and
sources every RoboDK Plug-in compiles against.

- **Source commit:** `24e7126228c75d3a21cfcf553de80c19bb4efcee` (repository head when copied)
- **Last change to `robodk_interface/` upstream:** `dd27abfbf0a036b8bad2643a4faa671c99e44a6b`, 2026-03-05
- **Interface version:** see `Version.txt` ("RoboDK Plugin interface for Version 5.3.* and later")
- **License:** MIT, © RoboDK Inc. — `LICENSE.md` in this folder is the upstream licence file
- **Snapshot date:** 2026-12-06
- **Files:** the 22 files tracked upstream, unmodified, plus `LICENSE.md` and this note

`scripts/new_plugin.py` copies this folder (without this note) into every new Plug-in project.

The comments in these headers are also what RoboDK publishes as its Plug-in reference, at
https://robodk.com/doc/en/PlugIns/index.html (one page per class, e.g.
`class_i_robo_d_k.html` for `IRoboDK`). That site is generated from the headers upstream and is
not versioned, so it can differ slightly from this copy.

## Why a copy

A new Plug-in project needs these files next to it before it can build. Bundling them means the
skill works without network access or a separate checkout, and that the template is always paired
with the interface revision it was tested against (built with Qt 6.10.3 and loaded into RoboDK
6.2.2 on macOS).

The cost is drift. **The interface can change between major RoboDK versions**; a Plug-in built
against an older copy may fail to load in a newer RoboDK, or miss newer events. If a correctly
built Plug-in is refused by a recent RoboDK, refresh this folder before debugging anything else.

## Verify or refresh

```bash
git clone --depth 1 https://github.com/RoboDK/Plug-In-Interface.git /tmp/pii
# Verify: prints nothing when the copy is identical
diff -r -x SNAPSHOT.md -x LICENSE.md /tmp/pii/robodk_interface .
# Refresh: replace the sources, keep this note, then update the commit and date above
cp /tmp/pii/robodk_interface/* . && cp /tmp/pii/LICENSE.md LICENSE.md
```

After a refresh, scaffold a Plug-in with `scripts/new_plugin.py`, build it and run
`scripts/load_plugin.py` against it before trusting the new copy.
