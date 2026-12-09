---
name: robodk-plugin
description: Build, debug and test a native RoboDK Plug-in — a C++/Qt library (.dll, .so, .dylib) implementing IAppRoboDK that RoboDK loads into its own process, giving in-process API speed (kinematics in microseconds) and direct access to RoboDK's main window, menus, toolbars, docked windows, 3D view and events. Use when the user asks for a RoboDK plug-in or plugin in C++ or Qt, mentions IAppRoboDK, IRoboDK/IItem, PluginLoad, PluginCommand, PluginEvent, Tools - Plug-Ins, -PLUGINLOAD, or the Plug-In-Interface repository; has a compiled plug-in that will not load; or needs something a Python Add-in cannot deliver — an API loop too slow over the socket, custom drawing in the 3D view, a docked panel, reacting to render or selection events. Do not start here for an ordinary button, menu, dialog or automation script — that is a Python Add-in (robodk-addin), which is the right first choice almost every time.
version: 1.0.0
author: RoboDK
license: MIT
platforms: [linux, windows, macos]
metadata:
  tags: [robodk, plugin, plug-in, c++, qt, native, performance, ui]
  category: software-development
  related_skills: [robodk-addin, robodk-api, robodk-custom-kinematics]
---

# RoboDK Plug-ins (native C++/Qt)

A Plug-in is a Qt library that RoboDK loads into its own process. It implements one class,
`IAppRoboDK`, and receives a pointer to the RoboDK API (`IRoboDK`) and to RoboDK's main window.
That is a different thing from a Python Add-in, which is a set of scripts RoboDK launches as
separate processes and which talk to RoboDK over a socket.

## Do you need a Plug-in?

**Usually not. Start with a Python Add-in (`robodk-addin`) and move to a Plug-in only when you
have hit one of the two limits below.** Say so to the user before writing C++ they did not need.

| | Python Add-in (`robodk-addin`) | Plug-in (this skill) |
|---|---|---|
| To get started | A folder of `.py` files; no compiler | Qt, a C++ toolchain, and the exact Qt version RoboDK was built with |
| Runs | In its own process, one per click | Inside RoboDK |
| One build covers | Every OS and RoboDK version | One OS and CPU; the interface can change between major RoboDK versions |
| A bug | Ends that script | Can take RoboDK down, with the user's unsaved station |
| API call cost | One socket round trip, tens of microseconds | A function call |
| UI | Menu and toolbar actions, context-menu entries, dialogs, a generated settings window; a window of its own process can be embedded as a docked panel | Native Qt widgets in RoboDK's window, changes to RoboDK's own menus and toolbars, drawing in the 3D view |
| Events | Polling — the Python API has no event callbacks | Called back inside RoboDK on render, move, selection, station change |

The two reasons to choose a Plug-in:

1. **Speed.** The same loop of 10,000 forward and inverse kinematics calls on one machine
   (Apple M5 Pro, RoboDK 6.2.2, both headless):

   | | Forward kinematics | Inverse kinematics |
   |---|---:|---:|
   | Python API over the socket | about 42 µs per call | about 37 µs per call |
   | In-process, from a Plug-in | about 0.15 µs per call | about 0.6 µs per call |

   The socket costs roughly 40 µs per call whatever the call does, so the gap matters when an
   algorithm makes hundreds of thousands of small calls (path planning, reachability maps,
   optimisation), and not at all for a script that makes a few hundred.
2. **UI integration a Python Add-in cannot do**: custom geometry drawn in the 3D view each
   frame, changes to RoboDK's own menus and toolbars, widgets that must be part of RoboDK's
   window rather than another process's window, behaviour that must stay in step with RoboDK's
   render and move events.

Before committing to C++, climb this ladder and stop at the first rung that is enough:

1. **Make the Python faster.** Wrap bulk edits in `RDK.Render(False)` … `RDK.Render(True)`,
   prefer one call that returns a batch (`SolveIK_All`, `InstructionListJoints`, `ItemList`) over
   a loop of single calls, and do arithmetic on poses in Python instead of asking RoboDK.
2. **Hybrid: keep the Python Add-in, move only the hot loop into a small Plug-in.** The Add-in
   stays the user interface; one line hands the heavy part over:
   `result = RDK.PluginCommand("<PluginName>", "<command>", "<value>")`. This is usually the best
   answer to a speed problem — the C++ stays small and has no UI to maintain.
3. **A full Plug-in**, when the UI itself has to be native.

## Workflow

### 1. Scaffold

```bash
python scripts/new_plugin.py path/to/WeldSeamFinder --name WeldSeamFinder \
  --title "Weld Seam Finder" --author "Your Company" --identifier com.yourco.plugin.weldseamfinder
```

This writes a self-contained qmake project: the renamed template (`.pro`, `.h`, `.cpp`,
`manifest.xml`, `README.md`) and a copy of `robodk_interface/`, the sources every Plug-in compiles
against. `--title` is what `PluginName()` returns and what the API uses to address the Plug-in.

The template is deliberately small: all seven hooks, one action placed in a menu, a toolbar and
the robot context menu, and two commands (`Ping`, `Benchmark`). Start from it rather than from
`PluginExample` in the Plug-In-Interface repository, which is mostly benchmark code and writes
its library straight into RoboDK's install folder.

### 2. Implement

Read **[references/interface.md](references/interface.md)** first — the seven hooks, when RoboDK
calls each, the event list, and how `IRoboDK`/`IItem` differ from the socket API you may know
from Python. For the exact signature and description of any method, read the header in
`assets/robodk_interface/` or the same text on RoboDK's public reference
(https://robodk.com/doc/en/PlugIns/index.html — see [Public documentation](#public-documentation)
below). The differences that cause most bugs:

- **Items are pointers.** `Item` is `IItem*`; "no such item" is `nullptr`, and a pointer you
  kept can become invalid when the user deletes the item or closes the station.
- **Nothing redraws by itself.** After changing a pose or joints, call `RDK->Render()`.
- **You are on RoboDK's thread.** A slow callback freezes RoboDK; `PluginEvent` runs many times
  per second.
- **You own what you add.** Every menu, toolbar, action and dock created must be removed in
  `PluginUnload`, or it stays in the window pointing at unloaded code.

### 3. Build

Build with **the Qt version and compiler RoboDK itself was built with** — not merely "a recent
Qt". A mismatch compiles fine and then fails to load.

```bash
qmake WeldSeamFinder.pro && make                              # macOS / Linux
qmake WeldSeamFinder.pro -spec win32-msvc && nmake release    # Windows, from an MSVC prompt
```

The library lands in `build/release/` inside the project. Which Qt each platform needs, how to
read the version off an installed RoboDK, and the debug-build rules:
**[references/build-and-test.md](references/build-and-test.md)**.

### 4. Load and test

Unattended, in a RoboDK of its own that is closed afterwards:

```bash
python scripts/load_plugin.py path/to/WeldSeamFinder/build/release/libWeldSeamFinder.dylib \
  --name "Weld Seam Finder" --command Ping --command "Benchmark=UR10e" --open station.rdk
```

It checks that RoboDK accepts the library, that each command gets an answer, and that the
Plug-in unloads cleanly; it exits non-zero otherwise. A Plug-in that hangs is killed after
`--timeout` seconds — without that, `PluginCommand()` waits indefinitely. Give every Plug-in a
cheap command like `Ping` so this check always has something to call.

To see the UI, start RoboDK with `-PLUGINLOAD=<full path to the library>`, or use
**Tools ➔ Plug-Ins**. After a rebuild, unload and load again; RoboDK does not watch the file.

### 5. Package

A Plug-in ships as an `.rdkp` Add-in package like a Python Add-in does, with
`<cp:category>Plugin</cp:category>` and one library per platform in `manifest.xml` (the template
has it ready). Build one library on each platform you support, then pack them with RoboDK's
**Tools ➔ Add-in Manager ➔ Create Add-in**. The package format, the manifest fields and a tool to
inspect the result (`robodk_addin.py inspect`) belong to `robodk-addin` — see its
`references/packaging.md`. The Plug-in specifics are in
[references/build-and-test.md](references/build-and-test.md#packaging).

## Pitfalls

- **Reaching for a Plug-in first.** See the top of this file. A request for "a button that does
  X" is a Python Add-in even when the user says "plugin" loosely — ask which they mean.
- **Confusing a Plug-in with a custom kinematics library.** "Make RoboDK solve this robot like
  the controller" is not `IAppRoboDK`: it is a plain C library of `SolveFK`/`SolveIK` exports in
  RoboDK's `robotextensions/` folder, with no Qt — `robodk-custom-kinematics`.
- **RoboDK refuses the library and says little.** Wrong Qt version, wrong compiler, a debug
  build in a release RoboDK, or a different CPU architecture. RoboDK's console output names the
  reason (`load_plugin.py` shows it); the fix is in the build, not in the code.
- **The old library is still the one loaded.** After changing code, rebuild, then unload and
  reload. When behaviour makes no sense, delete the `build/` folder and build again.
- **Two Plug-ins with the same `PluginName()`.** Commands reach only one of them. The name must
  be unique; `new_plugin.py` sets it from `--title`.
- **`PluginCommand` returns an empty string.** No loaded Plug-in has that name, or it does not
  handle that command — the API cannot tell the two apart. Compare the name with `PluginName()`
  exactly; it is not the file name.
- **A kept `Item` pointer used after the item is gone.** Drop cached items on `EventChanged` and
  `EventAbout2CloseStation`, or check them with `RDK->Valid(item)` before use.
- **A dialog that blocks.** `RDK->ShowMessage(text)` opens a modal popup by default; under an
  unattended test it waits for a click that never comes. Pass `popup = false`.
- **Naming a variable `forever`, `signals`, `slots` or `emit`.** Qt defines them as macros; the
  compiler error points somewhere unhelpful.
- **Developing by writing into RoboDK's install folder.** It needs write access there and leaves
  half-built libraries where RoboDK auto-loads them. Build locally and load by path; copy into
  the plugins folder only to install.

## Simulation only

Like every skill here except `robodk-real-robot-control`, this one stays in simulation.
`IItem::Connect()` and `IRoboDK::setRunMode()` exist in the Plug-in interface too; a request to
move a real robot goes through that skill's confirmation protocol, whatever language the code is
in.

## Bundled files

| File | What it is |
|---|---|
| [references/interface.md](references/interface.md) | The seven `IAppRoboDK` hooks and when they run, the event list, and `IRoboDK`/`IItem` compared with the Python API |
| [references/build-and-test.md](references/build-and-test.md) | Qt and compiler per platform, build commands, every way to load a Plug-in, debug builds, packaging, and what was verified where |
| `assets/plugin_template/` | The project `new_plugin.py` copies: `PluginTemplate.pro`, `plugintemplate.h`/`.cpp`, `manifest.xml`, `README.md` |
| `assets/robodk_interface/` | A verbatim copy of RoboDK's Plug-in interface sources (MIT). Read the headers for an exact signature — the same text RoboDK publishes as its Plug-in reference, see below. `SNAPSHOT.md` gives the source commit and how to refresh it |
| `scripts/new_plugin.py` | Creates a new Plug-in project from the template |
| `scripts/load_plugin.py` | Loads a built library into a headless RoboDK, sends it commands, unloads it |

## Public documentation

The comments in the bundled headers are also published, as a browsable reference generated from
those same headers:

| Page | What it is | Generated from |
|---|---|---|
| https://robodk.com/doc/en/PlugIns/index.html | Introduction, Plug-in structure, Plug-in versus API, timing tests, requirements, debug mode, Qt tips | The opening comment of `iapprobodk.h` |
| https://robodk.com/doc/en/PlugIns/class_i_app_robo_d_k.html | `IAppRoboDK`: the hooks, `TypeClick`, `TypeEvent`, `TypeApiEvent` | `iapprobodk.h` |
| https://robodk.com/doc/en/PlugIns/class_i_robo_d_k.html | `IRoboDK`: every API method available to a Plug-in | `irobodk.h` |
| https://robodk.com/doc/en/PlugIns/class_i_item.html | `IItem`: every item method | `iitem.h` |
| https://robodk.com/doc/en/PlugIns/annotated.html | The full class list (`Matrix4x4`, `Joints`, `Vector3`, `StationTreeEventMonitor`, ...) | The other headers |

Use whichever is at hand: the headers when working in a project (they are what the compiler
sees, and they work offline), the pages when you need to **point a user at something** — link the
class page rather than pasting a header. Two cautions:

- **If the two disagree, the header you compile against wins.** The pages carry no version or
  date, so they may be older or newer than the bundled copy.
- **Do not take Qt versions from that page.** Its requirements section still lists Qt 5.15 for
  macOS and 5.12 for Linux, which predates RoboDK 6. Read the version off the RoboDK you are
  targeting — [references/build-and-test.md](references/build-and-test.md#match-robodks-qt-and-compiler).

Also upstream: the [Plug-In-Interface repository](https://github.com/RoboDK/Plug-In-Interface),
with a dozen complete Plug-ins worth reading for a pattern this skill does not cover — OpenGL
drawing, docked forms, OPC UA.
