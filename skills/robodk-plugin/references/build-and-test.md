# Building, loading, testing and packaging a Plug-in

## Contents

- [Match RoboDK's Qt and compiler](#match-robodks-qt-and-compiler)
- [Build](#build)
- [Load](#load)
- [Test unattended](#test-unattended)
- [When RoboDK refuses the library](#when-robodk-refuses-the-library)
- [Debug builds](#debug-builds)
- [Install](#install)
- [Packaging](#packaging)
- [What was verified, and where](#what-was-verified-and-where)

## Match RoboDK's Qt and compiler

A Plug-in is loaded into RoboDK's process and shares its Qt libraries, so it must be built with
the same Qt version and a compatible compiler. This is the one requirement that cannot be worked
around.

| Platform | Qt | Compiler |
|---|---|---|
| Windows | 5.15 | MSVC 2019, 64-bit |
| macOS | 6.10 (RoboDK 6.0 and later); 5.15 before | clang, 64-bit |
| Linux | 6.10 (RoboDK 6.0 and later); 5.12 before | GCC |

That table is from the Plug-In-Interface README and can lag behind a new RoboDK release. The
public reference page (https://robodk.com/doc/en/PlugIns/index.html, "Installation
Requirements") lags further: it still lists Qt 5.15 for macOS and 5.12 for Linux, the versions
from before RoboDK 6. **Read the version off the RoboDK you are targeting instead of trusting
either:** RoboDK prints it to its
console at startup, and `scripts/load_plugin.py` shows that console.

```
Qt Version (compiled):  6.10.3
Qt Version libs in use (runtime):  6.10.3
```

On macOS the same answer comes from any library RoboDK ships:

```bash
otool -L ~/RoboDK/RoboDK.app/Contents/MacOS/plugins/libRobotPilot.dylib | grep QtCore
```

Match the patch release where you can (6.10.3 for 6.10.3). The CPU architecture must match too:
an arm64 RoboDK needs an arm64 Plug-in.

Install Qt with the Qt online installer (or `aqtinstall`), choosing that exact version and the
desktop kit for the compiler above. The template needs only the base modules (`QtCore`, `QtGui`,
`QtWidgets`).

## Build

Run the `qmake` that belongs to the right Qt version — the one on `PATH`, if any, is often a
different one.

```bash
# macOS
~/Qt/6.10.3/macos/bin/qmake WeldSeamFinder.pro && make

# Linux
~/Qt/6.10.3/gcc_64/bin/qmake WeldSeamFinder.pro && make

# Windows, from the "x64 Native Tools Command Prompt for VS 2019"
C:\Qt\5.15.2\msvc2019_64\bin\qmake.exe WeldSeamFinder.pro -spec win32-msvc
nmake release
```

Output, inside the project folder:

| Platform | Library |
|---|---|
| Windows | `build/release/WeldSeamFinder.dll` |
| macOS | `build/release/libWeldSeamFinder.dylib` |
| Linux | `build/release/libWeldSeamFinder.so` |

Opening the `.pro` in Qt Creator works as well; pick the kit for the same Qt version. Qt Creator
builds in a shadow folder, but the template's `DESTDIR` still puts the library in
`build/release/` next to the sources.

`qmake` leaves a `Makefile` and a `.qmake.stash` in the project folder, and the build output is
under `build/`. None of them belongs in version control.

## Load

| How | When |
|---|---|
| `RoboDK -PLUGINLOAD=<full path to the library>` | Development: see the Plug-in's UI in a normal RoboDK window |
| **Tools ➔ Plug-Ins** in RoboDK | Loading, unloading or reloading by hand |
| `RDK.PluginLoad("<full path>")` from any API client | Scripts and tests; returns `True` when RoboDK accepted it |
| `RoboDK -PLUGINSLOAD` | Load every library in RoboDK's plugins folder at startup |

`-PLUGINLOAD` and `RDK.PluginLoad` take a full path, a file name inside RoboDK's plugins folder,
or the Plug-in's name. From the API, `RDK.PluginLoad(path, 0)` unloads and `RDK.PluginLoad(path, 2)`
unloads then loads again — the call to make after every rebuild.

`-PluginCommand=<command>=<value>` on RoboDK's command line calls the Plug-in's `PluginCommand`
after loading, which makes a one-line headless run possible:

```bash
RoboDK -NEWINSTANCE -SKIPCOM_ALL -NOUI -SKIPINI -PLUGINLOAD=<library> station.rdk -PluginCommand=Benchmark=UR10e
```

`qDebug()` output from a Plug-in reaches RoboDK's console only when RoboDK runs with `-DEBUG`.

## Test unattended

```bash
python scripts/load_plugin.py build/release/libWeldSeamFinder.dylib \
  --name "Weld Seam Finder" --command Ping --command "Benchmark=UR10e" --open station.rdk
```

`--name` is what `PluginName()` returns, not the file name. The script launches its own headless
RoboDK through `robodk-api`'s bundled SDK (`ROBODK_AI=noui`), so a RoboDK the user has open is
left alone and nothing is installed. It then:

1. loads the library — this is where a Qt or compiler mismatch shows up;
2. sends each `--command` (`Name` or `Name=value`) and fails on an empty answer;
3. unloads the library and closes RoboDK.

Exit code `0` means all three worked. If a command never returns, the script kills that RoboDK
after `--timeout` seconds (default 60) and exits `3`. That guard matters: the Python
`PluginCommand()` call has no practical timeout of its own, so a Plug-in stuck in a loop would
otherwise hang the caller for good.

What this does not cover is anything visual. A menu, a toolbar or a docked panel has to be
looked at in a RoboDK window.

## When RoboDK refuses the library

`RDK.PluginLoad` returns `False` and RoboDK's console says why. The usual reasons, most likely
first:

| Console says something like | Cause |
|---|---|
| `uses incompatible Qt library` | Built with a different Qt version than RoboDK runs on |
| `Failed to extract plugin meta data` | Not a Qt plug-in at all, or built without `Q_PLUGIN_METADATA` / the right `IID` |
| `Cannot mix debug and release libraries` | A debug build in a release RoboDK, or the reverse |
| A missing library or symbol | The Plug-in links a Qt module or third-party library RoboDK does not ship; put the library next to the Plug-in, or avoid the module |
| An architecture mismatch | arm64 against x86_64 |

If the cause is none of these and RoboDK is newer than the bundled interface copy, refresh
`assets/robodk_interface/` (see its `SNAPSHOT.md`) and rebuild.

After any fix, delete `build/` and build from scratch before concluding it did not help —
stale object files produce the same symptoms.

## Debug builds

Release and debug binaries do not mix: a debug Plug-in needs a debug RoboDK. RoboDK's debug
binaries are not part of the installer; on Windows they are available from RoboDK on request and
go in `C:/RoboDK/bind/`, with the Plug-in run against `C:/RoboDK/bind/RoboDK.exe`. Without them,
develop with a release build and trace with `qDebug()` (visible with `-DEBUG`) or status-bar
messages (`RDK->ShowMessage(text, false)`).

The template keeps the two apart — `build/release/` and `build/debug/` — so a debug library
cannot be picked up by mistake.

## Install

To have RoboDK find a Plug-in by itself, copy the library into RoboDK's plugins folder:

| Platform | Plugins folder |
|---|---|
| Windows | `C:/RoboDK/bin/plugins/` |
| macOS | `RoboDK.app/Contents/MacOS/plugins/` |
| Linux | `~/RoboDK/bin/plugins/` |

That needs write access to the install folder and is undone by reinstalling RoboDK. For anyone
but the developer, ship a package instead.

## Packaging

A Plug-in is distributed as an `.rdkp` Add-in package, the same container a Python Add-in uses.
The package format, every manifest field and the Marketplace submission steps are documented in
`robodk-addin`'s `references/packaging.md`; this section covers only what is specific to a
Plug-in.

`manifest.xml` (the template includes one):

```xml
<cp:category>Plugin</cp:category>
...
<assets>
  <asset cpu="x86_64" system="windows" type="entrypoint">/WeldSeamFinder.dll</asset>
  <asset cpu="x86_64" system="linux" type="entrypoint">/libWeldSeamFinder.so</asset>
  <asset cpu="any" system="mac" type="entrypoint">/libWeldSeamFinder.dylib</asset>
  <asset cpu="any" system="any">/README.md</asset>
</assets>
```

- `cpu` is `any`, `x86_64` or `arm64`; `system` is `any`, `windows`, `linux` or `mac`.
- On each machine RoboDK considers only the assets whose `cpu` and `system` match it, and loads
  the one marked `type="entrypoint"`. With no entry point marked, it takes the single file with
  that platform's library suffix; if several match, it loads none. So mark the entry point
  whenever a package holds more than one library for a platform — a helper library next to the
  Plug-in, for instance.
- The folder of the entry point is put at the front of `PATH` before loading, so on Windows a
  DLL shipped beside the Plug-in is found. On macOS and Linux a dependency needs its own
  `@rpath`/`RPATH` setting to be found there.
- One package can carry all platforms. A platform you did not build for simply has no matching
  asset, and the Add-in cannot be enabled there: list only what you ship.
- Any third-party library the Plug-in needs must be in the package. RoboDK's own Qt libraries
  are already there; other Qt modules are not.

Build the library on each platform, collect the results in one folder with `manifest.xml` and
`README.md`, and create the package with RoboDK's **Tools ➔ Add-in Manager ➔ Create Add-in**.
`python <robodk-addin>/scripts/robodk_addin.py inspect <file>.rdkp` then shows the metadata and
layout of the result. That script's `package` command is written for Python Add-ins and has not
been tested on a Plug-in folder.

## What was verified, and where

| Claim | Status |
|---|---|
| The template builds, loads, answers `Ping` and `Benchmark`, and unloads | Verified on macOS (Apple silicon), Qt 6.10.3, RoboDK 6.2.2, headless |
| `load_plugin.py` reports a wrong name, a library that is not a Plug-in, and a hung command | Verified on the same machine |
| The template compiles under Qt 5.15 | Verified on macOS with Qt 5.15.19 (all sources compile; that Qt cannot link on a current macOS SDK, for reasons unrelated to the template) |
| The speed figures in `SKILL.md` | Measured on that machine; the socket figure includes RoboDK's console line per API call. Other machines differ — see the per-machine table in the upstream `PluginExample` README |
| Windows (MSVC 2019, Qt 5.15) and Linux builds | **Not verified.** The `.pro` follows the upstream `PluginExample.pro`, which CI builds on all three platforms |
| The entry-point selection rules | Taken from the Add-in Manager's behaviour; installing a packaged Plug-in was not exercised |
| The exact wording of RoboDK's load-failure messages | Only `Failed to extract plugin meta data` was observed; the others are Qt's standard plug-in loader messages |
