---
name: robodk-api
description: Reference for writing, porting, or debugging application code against the RoboDK API — the Robolink/Item/Mat SDK for driving RoboDK from Python, TypeScript, C++, C#, MATLAB, C, or Visual Basic. Use when a user wants to write a script that connects to RoboDK, reads/writes item poses and joints, runs MoveJ/MoveL/MoveC, builds targets/frames/tools/programs, converts between Euler/pose conventions, or ports RoboDK API code from one language to another.
version: 1.5.0
author: RoboDK
license: MIT
platforms: [linux, windows, macos]
metadata:
  tags: [robodk, api, sdk, python, typescript, c++, c#, matlab, offline-programming]
  category: software-development
  related_skills: [robodk-addin, robodk-plugin, robodk-post-processor-builder, robodk-driver-builder, robodk-real-robot-control]
---

# RoboDK API Reference

The RoboDK API is a multi-language SDK for controlling RoboDK: build/inspect stations, move
robots in simulation, solve FK/IK, and generate vendor-specific robot programs. It talks to a
running RoboDK instance over a TCP socket (default `localhost:20500`, line-based commands).
Every supported language — Python, TypeScript, C++, C#, MATLAB, C, Visual Basic — independently
re-implements the same wire protocol against the same three abstractions:

- **`Robolink`** (`RoboDK` in C++/C#) — the session/connection object; entry point for
  station-level operations (open/save files, list items, run mode, collisions).
- **`Item`** — any node in the station tree: robot, frame, tool, object, target, curve,
  program, instruction, camera, notes, ...
- **`Mat`** — a 4×4 homogeneous transform representing a pose (position + orientation).

**There is no code generation or shared source of truth between languages.** Each
`/Python`, `/TypeScript`, `/C++`, `/C#`, `/Matlab`, `/C`, `/Visual Basic` folder of the
[RoboDK-API repository](https://github.com/RoboDK/RoboDK-API) hand-rolls the protocol
independently. Naming is consistent across almost all of them (see
below), but always verify a method/constant against the actual file for the language you're
targeting — don't assume parity from the Python source alone.

## Which language, which file

| Language | Entry point(s) | Notes |
|---|---|---|
| **Python** (reference impl) | `assets/robodk-api/robodk/robolink.py` (`Robolink`, `Item`), `assets/robodk-api/robodk/robomath.py` (`Mat` + pose helpers) — **bundled with this skill**, see below | `pip install robodk`, or RoboDK's bundled interpreter already has it on `PYTHONPATH` |
| **TypeScript/JS** | [`TypeScript/src/robodk.ts`](https://github.com/RoboDK/RoboDK-API/blob/master/TypeScript/src/robodk.ts) (single file: `Mat`, `Robolink`, `Item`) | `npm install @robodk/robodk`. **Every I/O method returns a `Promise` — always `await` it.** Zero dependencies, Node 18+ |
| **C++** | [`C++/robodk_api.h`](https://github.com/RoboDK/RoboDK-API/blob/master/C%2B%2B/robodk_api.h) / [`.cpp`](https://github.com/RoboDK/RoboDK-API/blob/master/C%2B%2B/robodk_api.cpp) (classes `RoboDK`, `Item`, `Mat : public QMatrix4x4`) | Requires Qt (Widgets, GUI, Concurrent, Core, Network). `using namespace RoboDK_API;` or define `RDK_SKIP_NAMESPACE`. Build via CMake or drop the two files into a Qt project |
| **C#** — two incompatible styles, pick one | [`C#/Example/RoboDK.cs`](https://github.com/RoboDK/RoboDK-API/blob/master/C%23/Example/RoboDKSampleProject/RoboDK.cs) (Python-style, `setPose`) **or** [`C#/API/`](https://github.com/RoboDK/RoboDK-API/tree/master/C%23/API) (NuGet `RoboDK API`, interfaces `IRoboDk`/`IItem`, PascalCase `SetPose`) | Don't mix method-casing conventions from the two options in one project |
| **MATLAB** | [`Matlab/Robolink.m`](https://github.com/RoboDK/RoboDK-API/blob/master/Matlab/Robolink.m), [`Matlab/RobolinkItem.m`](https://github.com/RoboDK/RoboDK-API/blob/master/Matlab/RobolinkItem.m) | Standalone `.m` files, no build step — add `/Matlab` to the MATLAB path. `doc Robolink` / `doc RobolinkItem` for inline help |
| **C** | [`C/robodk_api_c.h`](https://github.com/RoboDK/RoboDK-API/blob/master/C/robodk_api_c.h) / [`.c`](https://github.com/RoboDK/RoboDK-API/blob/master/C/robodk_api_c.c) | Plain C: `RoboDK_FunctionName(&rdk, ...)` / `Item_FunctionName(&item, ...)` — first arg is always a pointer to the struct, mirroring `RoboDK::FunctionName()` / `Item::FunctionName()` in C++. Only a subset of the full API is implemented. Winsock-based; byte-swapping assumes little-endian |
| **Visual Basic** | [`Visual Basic/RoboDK_API.vb`](https://github.com/RoboDK/RoboDK-API/blob/master/Visual%20Basic/RoboDK_API.vb) (Python-style) **or** NuGet `RoboDK API` package (more complete) | `.vb` file include has "more limited functionality" per the language README — prefer NuGet unless you need the single-file drop-in |

Full per-language method-naming and quick-start detail: **`references/language-notes.md`**
(bundled with this skill). Full Robolink/Item/Mat method and constant inventory (Python names,
canonical across languages except C#/API): **`references/api-surface.md`** (also bundled).

## Core concepts (Python names — see the table above for per-language casing)

Prefer importing the `robolink`/`robomath` **modules**, not `import *`, and qualify names
(`robolink.Robolink()`, `robolink.ITEM_TYPE_ROBOT`, `robomath.Pose(...)`). It's clearer about
where a name comes from and avoids clobbering builtins (`robomath` exports things like `pi`,
`eye`). The wildcard form (`from robodk.robolink import *`) is still fine for short, one-off
scripts — it's what most of RoboDK's own bundled examples use. The rest of this document uses
bare names (`Pose()`, `ITEM_TYPE_ROBOT`, ...) for brevity; under the qualified style, read
those as `robomath.Pose()` / `robolink.ITEM_TYPE_ROBOT`. `Item`/`Mat` **instance** methods
(`item.Pose()`, `robot.MoveJ(...)`) never need a module prefix — only the bare module-level
functions and constants from `robolink`/`robomath` do.

### Connect

**Always prefer this skill's bundled copy over whatever `robodk` package the environment happens
to have.** A plain `from robodk import robolink` resolves to *whichever* `robodk` package
`sys.path`/`PYTHONPATH` finds first, which is usually a `pip install robodk` that can be an older
or incompatible version. The features these skills rely on landed in **6.0.2** — in 6.0.1 and
earlier `Robolink` has no `__enter__`/`__exit__` at all, so against an older install
`with robolink.Robolink() as RDK:` raises `TypeError: ... does not support the context manager
protocol`. Nothing fails until that `with` line, which makes it easy to misdiagnose.

Prepend the bundled directory to `sys.path` so the bundled `robodk` package wins, then import
normally:

```python
import sys
sys.path.insert(0, "<this skill's path>/assets/robodk-api")  # e.g. ~/.claude/skills/robodk-api/assets/robodk-api
from robodk import robolink, robomath

RDK = robolink.Robolink()   # connects to localhost:20500; launches RoboDK if not already running
```

The bundled files live in `assets/robodk-api/robodk/` — an actual Python package directory, so
the import above is the ordinary one and no path hacks or per-module imports are needed. Insert
the **parent** (`assets/robodk-api`) on `sys.path`, not the `robodk/` folder itself.

**Do not import the modules as bare top-level names** (`import robolink`). The bundled files
import each other as `from robodk import robomath` (see `robodk/robolink.py`), so a bare
`import robolink` only resolves if some *other* `robodk` package is also installed — which
defeats the point. Worse, when a pip `robodk` is present the two forms load *different copies
simultaneously*: your script gets the bundled `robomath` while `robolink` internally uses pip's,
producing two unrelated `Mat`/`Robolink` classes with the same names and no error. Verified.
From 6.1.1 on, `robodk.__version__` says which copy a script actually loaded (`import robodk`
first) — print it when a script behaves as if it were running an older SDK.

Inside RoboDK's own bundled Python interpreter, a plain `from robodk import ...` with no
`sys.path` insert is fine — that interpreter always has a matching version on `PYTHONPATH`.

`robolink.Robolink(robodk_ip='localhost', port=None, args=[...], robodk_path=...,
close_std_out=False, quit_on_close=False, com_object=None, skipstatus=False)`. Class constants
worth knowing: `PORT_START = PORT_END = 20500`, `TIMEOUT = 10` (seconds), `SAFE_MODE` /
`AUTO_UPDATE` (leave at defaults unless you're specifically debugging render/validation
behavior), and `TIMEOUT_START = 60` — how long `Robolink()` waits for a RoboDK it launched to
answer (6.1.1+; raise it when startup is slow, for example a network licence check).

**Which port.** A plain `Robolink()` talks to port 20500. A launch with `-NEWINSTANCE` — which
both `ROBODK_AI` profiles below imply — does not: the SDK picks a free port, starts RoboDK with
`-PORT=<n>` and connects to that one. `RDK.PORT` tells you which. A second process that must
reach the same instance needs the number: pass `Robolink(port=n)`, or set the `ROBODK_API_PORT`
environment variable, which every `Robolink()` in that process then uses. Connecting to 20500
instead reaches the user's own RoboDK if one is open, or starts another.

**Closing the connection:** `Robolink` supports the context-manager protocol — always prefer
`with robolink.Robolink(...) as RDK:` over a manual `try`/`except`/`finally` around
`RDK.CloseRoboDK()`. On exit, it only calls `CloseRoboDK()` when `-NEWINSTANCE` (or
`/NEWINSTANCE`) was passed in `args` (directly or via `ROBODK_AI`, below); without it, exiting the
`with` block leaves RoboDK running (it may be the user's already-open instance, not one this
connection owns).

**Headless/scripted testing:** never launch RoboDK via its executable/`.app` path yourself (no
`open -a RoboDK.app`, no `subprocess` on `getPathRoboDK()`'s path, no polling for the port) — let
`Robolink()` do the launching, even when debugging something that looks launch-related.

**Prefer the `ROBODK_AI` environment variable over hardcoding launch args.** Set it in the process
environment before running the script — `ROBODK_AI=noui` for a normal headless run, `ROBODK_AI=
snapshot` when a screenshot is needed — and write plain `with robolink.Robolink() as RDK:` with no
`args=[...]` at all. `Robolink.__init__` reads `ROBODK_AI` and fills in the right launch profile
automatically (only args not already present in `args=[...]` are added, so explicit args still
take precedence for anything you need to override):

- `ROBODK_AI=noui` → `-NOUI`, `-NEWINSTANCE`, `-SKIPCOM_ALL`, `-SKIPINI`,
  `-Settings=LicenseLoad`, `-EXIT_LAST_COM`, `-API_NODELAY`. The right default for common tasks whenever no screenshot is
  needed. `-NOUI` disables real rendering at startup, not just window visibility, so don't try to
  fix a running `-NOUI` instance in place (a post-connect `setWindowState()` call on it does not
  recover rendering).
- `ROBODK_AI=snapshot` → same profile but `-HIDDEN`/`-NOSPLASH` instead of `-NOUI`, for when a
  screenshot is needed. `-NOSPLASH` stops the startup splash flashing before the hidden state
  takes effect. **Whether `-HIDDEN` still renders is platform-dependent — check before relying
  on it:**
  - **macOS:** `-HIDDEN` keeps real rendering, the window just isn't shown (verified). The
    3D view starts at 200x200 and `Command('SetSize3D', ...)` on it returns `OK` without effect.
    To choose its size, show the window minimized, set the size, and hide it again
    (`setWindowState(WINDOWSTATE_MINIMIZED)`, `SetSize3D`, `setWindowState(WINDOWSTATE_HIDDEN)`);
    a snapshot is then twice that size in pixels on a Retina display (verified, RoboDK 6.2.6).
    More macOS traps are in `references/headless-testing.md`.
  - **Windows: it does not.** Verified on Windows 11 + RoboDK 6.0.0.26413 —
    `Command('Snapshot', path)` against a `-HIDDEN` instance writes a **120-byte blank PNG**, at
    both 0.5 s and 3 s after `Render(True)`, so it is not a timing problem. The same station with
    a visible window writes a real 118 KB image. On Windows, take screenshots from a **visible**
    instance: launch with `args=["-NEWINSTANCE", "-SKIPCOM_ALL"]`, call
    `setWindowState(WINDOWSTATE_MAXIMIZED)`, `Render(True)`, `Command('FitAll')`, then snapshot.
  - **Linux:** needs an X display, so on a machine without a screen start `Xvfb` first. With
    `-HIDDEN` the 3D view renders, but at 84x84, and `SetSize3D` is ignored. Call
    `RDK.setWindowState(robolink.WINDOWSTATE_SHOW)` first — on a virtual display nothing appears
    anywhere — and `Command('SetSize3D', 'WxH')` then gives the exact size. Verified in a
    container, RoboDK 6.0.6. `--platform minimal -NOUI` cannot render at all and Qt's `offscreen`
    platform crashes RoboDK. Packages, the full recipe and the camera settings that work:
    `references/headless-testing.md`, section (C).

  **Always verify a snapshot has real content** — decode it and confirm more than one pixel
  colour — before reporting it as evidence. A blank snapshot is still a valid PNG and will not
  raise. File size alone can mislead: a blank 640x480 image returned by `Cam2D_Snapshot('', cam)`
  is 1.2 MB, because that PNG is not compressed.

**Every RoboDK an agent starts gets `-SKIPCOM_ALL`.** Without it RoboDK reports the start and
the end of each session to RoboDK's server, and an agent starts and closes RoboDK many times a
day. Both profiles add it, so with `ROBODK_AI` there is nothing to do. Whenever you write the
arguments yourself — an explicit `args=[...]`, a shell command, a `subprocess` call in a test
harness — add `-SKIPCOM_ALL` to them. Its place among the arguments does not matter; these
skills write it after `-NEWINSTANCE`. It also makes closing faster and safer: on
macOS with RoboDK 6.2.6, a hidden RoboDK closed in 0.05 s with it and 0.9 s without, and 2 of 5
RoboDKs closed right after starting crashed without it, 0 of 5 with it. Starting (0.5 s) and API
calls take the same time either way. The one case to leave it out is a session the person will
work in themselves, which is not started with `-NEWINSTANCE` anyway.

This keeps the script itself identical whether it's exercised headlessly or run normally by the
end user (`ROBODK_AI` unset → plain windowed `Robolink()`, attaches to whatever is already open)
— don't branch script logic on headlessness. Both profiles include `-NEWINSTANCE`, which is also
what the context-manager `__exit__` checks for, so either one self-cleans on `with`-block exit.
`-API_NODELAY` sets `TCP_NODELAY` on the API socket at connect time (disables Nagle's algorithm),
trading a little extra resource use for lower per-call latency — matters most when the API client
isn't on the same machine as RoboDK. Linux doesn't need `--platform minimal` added manually
(auto-prepended when `-NOUI` is present). RoboDK's own console output streams through by default
(`close_std_out=False`) — read it instead of assuming silence. **Keep it simulation-only** — an
unattended headless instance is the wrong place for `Connect()` to a physical robot or
`RUNMODE_RUN_ROBOT`. Full flag rationale, the server/CI/container recipe, and the `close_std_out`
callable form: **`references/headless-testing.md`**.

### Don't leave RoboDK running

`with robolink.Robolink() as RDK:` plus a `ROBODK_AI` profile cleans up reliably. Measured on
Windows + RoboDK 6.0.0, counting surviving processes afterwards (the hard-kill case was repeated
on macOS + RoboDK 6.2.2: gone within a second):

| How the script ended | RoboDK left running |
|---|---|
| `ROBODK_AI=noui`, normal exit | 0 |
| `ROBODK_AI=noui`, exception raised inside the `with` | 0 |
| `ROBODK_AI=noui`, process hard-killed mid-session | 0 |
| explicit `args=[...]` **without** `-EXIT_LAST_COM` | **1 — leaks** |

`-EXIT_LAST_COM` (in both `ROBODK_AI` profiles) is what does the work: RoboDK exits when the last
API connection drops, which covers crashes and kills too. So the rule is simply **use a
`ROBODK_AI` profile and the context manager, and cleanup takes care of itself.**

Deliberately omitting `-EXIT_LAST_COM` — the only way to keep one instance alive across several
separate processes, which a per-command CLI bridge needs — opts out of all of that. Nothing will
ever close that instance; close it explicitly when the task ends (`RDK.CloseRoboDK()`). A leaked
instance keeps running on the port it was given, while each new launch gets a port of its own
(see "Which port", above) — so nothing reconnects to the leaked one by accident, and nothing
closes it either.

Two ways a script can hang that look like RoboDK being slow, both verified:

- **A surviving RoboDK inherits your captured stdout.** Launching it from
  `subprocess.run(..., capture_output=True)` means the pipe never closes, so `communicate()`
  blocks past its timeout even though the launcher script itself finished. Launch with
  `stdout=subprocess.DEVNULL` (and poll the port) whenever RoboDK is meant to outlive the call.
- **A plain `Robolink()` with no context manager can stop your own script exiting**, because the
  connection's stdout-reader thread stays alive. An uncaught exception in such a script leaves
  both the script and its RoboDK running (observed on macOS: the script was still there a minute
  later). Another reason to prefer the `with` form even for a short script.

### Find items

- `RDK.Item(name, itemtype=None)` → `Item` — if `name` isn't unique across item types, pass an
  `ITEM_TYPE_*` filter explicitly or you may get the wrong hit.
- `RDK.ItemList(filter=None, list_names=False)` → list of `Item` (or names).
- Item types (`ITEM_TYPE_*`): `STATION, ROBOT, FRAME, TOOL, OBJECT, TARGET, CURVE, PROGRAM,
  INSTRUCTION, PROGRAM_PYTHON, MACHINING, BALLBARVALIDATION, CALIBPROJECT, VALID_ISO9283, FOLDER,
  ROBOT_ARM, CAMERA, GENERIC, ROBOT_AXES, NOTES`.

### Pose (`Mat`) and Euler conversions

`Mat` is a 4×4 homogeneous transform; `*` composes transforms (`transl(100,0,0) * rotz(pi/2)`).

- Build a translation pose: `transl(x,y,z)` - x,y,z translation in millimeters.
- Build a rotation pose: `rotx(rx)`, `roty(ry)`, `rotz(rz)` - rotation around the X, Y and Z axis respectively. rx,ry,rz rotation in radians.
- Build a generic pose with all parameters, degrees: `Pose(x, y, z, rx, ry, rz)` — six direct
  args, **translation in millimeters, angles in degrees**.
- Build a generic pose with all parameters, radians: `TxyzRxyz_2_Pose([x, y, z, rx, ry, rz])` —
  **one list argument** (not six separate args — `TypeError: takes 1 positional argument but 6
  were given` otherwise, verified), translation in millimeters, angles in **radians**. Both are
  the same as: `transl(x,y,z) * rotx(rx) * roty(ry) * rotz(rz)` (with `rx,ry,rz` in radians either way internally).
- Decompose: `Pose_2_TxyzRxyz(pose)` → **x,y,z in millimeters and rx,ry,rz in radians**. 
- Vendor conversions come in pairs — `Pose_2_KUKA` / `KUKA_2_Pose`, and the same for Fanuc,
  Motoman, UR, Staubli, Adept, Nachi, Comau and Techman. **ABB and Catia are one-way:**
  `Pose_2_ABB` and `Pose_2_Catia` exist, `ABB_2_Pose` and `Catia_2_Pose` do not. For an ABB
  target, build the pose with `quaternion_2_pose([q1, q2, q3, q4])` and set its position with
  `.setPos([x, y, z])`. Each function encodes a different angle convention — don't assume
  they're interchangeable.
- `Mat.Pos()`, `.setPos()`, `.VX()/.VY()/.VZ()` (axis vectors), `.inv()`/`.invH()` (homogeneous
  inverse), `.eye(4)` (identity).
- Relative translations: any frame or item can be translated using its relative coordinate system by [x,y,z] mm using this formula: `frame.setPose(frame.Pose() * transl(x,y,z))`.
- Relative orientation: any frame or item can be rotated using its relative coordinate system, by [rx,ry,rz] rad using this formula:
`frame.setPose(frame.Pose() * rotx(rx) * roty(ry) * rotz(rz))`.

Tip: To build a station, most of the times you simply need to rotate around the Z axis, so a common object can be placed using this formula: `transl(x,y,z) * rotz(rz)`

### Item pose / joints

- `item.Pose()` / `item.setPose(pose)` — **local** pose, relative to the item's parent.
- `item.PoseAbs()` / `item.setPoseAbs(pose)` — **world** pose. Easy to confuse the two once
  frames are nested — pick deliberately.
- `item.Joints()` / `item.setJoints(joints)` — robot/mechanism joint values.
- `item.PoseTool()` / `item.setPoseTool(tool)`, `item.PoseFrame()` / `item.setPoseFrame(frame)` —
  the active TCP and reference frame a robot moves relative to.

### Motion

- `robot.MoveJ(target, blocking=True)` — joint move. `MoveL(target, ...)` — linear.
  `MoveC(target1, target2, ...)` — circular via `target1`, ending at `target2`.
  `target` may be an `Item` (target/frame), a joints list, or a `Mat` pose.
- `robot.SolveFK(joints, tool=None, reference=None)` → pose.
  `robot.SolveIK(pose, joints_approx=None, tool=None, reference=None)` → joints, or an empty
  `Mat` when there is no solution. **Without `tool`/`reference`, both work in flange-relative-
  to-robot-base terms, not TCP or station terms** — see pitfall 13.
- `robot.setSpeed(speed_linear, speed_joints=-1, accel_linear=-1, accel_joints=-1)`,
  `setSpeedJoints`, `setAcceleration`, `setAccelerationJoints`, `setRounding`/`setZoneData`
  (blend radius, mm).
- A **joint-only target has no pose** — `MoveL`/`MoveC` against it fail or behave unexpectedly;
  use the joint-space call, or convert with `SolveFK` first.

### Programs and run modes

- `RDK.AddProgram(name, itemrobot=0)` → `Item`; `item.RunProgram(...)` / `RunCode(...)` /
  `RunInstruction(...)`.
- `item.MakeProgram(folder_path='', run_mode=RUNMODE_MAKE_ROBOTPROG)` generates a
  vendor-specific controller program via the active Post Processor for that robot. Post
  processors (the `RobotPost` layer, `.py` files defining `MoveJ`/`MoveL`/`ProgSave`/...) ship
  with the RoboDK installation (`RoboDK/Posts/`), not with this skill — writing or debugging
  one is `robodk-post-processor-builder`'s job; see also
  https://robodk.com/doc/en/PythonAPI/postprocessor.html.
- `RUNMODE_*`: `SIMULATE` (default), `QUICKVALIDATE`, `MAKE_ROBOTPROG`,
  `MAKE_ROBOTPROG_AND_UPLOAD`, `MAKE_ROBOTPROG_AND_START`, `RUN_ROBOT` (drives the physical
  robot). Set with `RDK.setRunMode(mode)`. **This skill is simulation-only** — if the request is
  actually about moving real hardware, that's `robodk-real-robot-control`'s job, with its own mandatory
  per-action confirmation protocol, not something to wire up here.

### Building a station

`RDK.AddFrame(name, itemparent=0)`, `RDK.AddTarget(name, itemparent=0, itemrobot=0)`,
`robot.AddTool(tool_pose, tool_name)`, `RDK.AddFile(filename, parent=0)` (imports any of `.rdk`,
`.robot`, `.tool`, STEP/IGES/STL, ...), `RDK.AddShape(...)`, `RDK.AddCurve(...)`,
`RDK.AddPoints(...)`, `RDK.Save(filename, itemsave=0)`.

### Animated models and operators (Animation Add-in)

A person or any other animated model in a station comes from the Animation Add-in, reached with
`RDK.PluginCommand("Animation Plugin", command, "model|argument|...")`. A model is a **robot
item** with 4 joints (X, Y, Z in mm, rotation about Z in degrees): move it with joint targets and
a program (`MoveL` to walk, `MoveJ` to turn), never with a script that sets its pose in a loop.
In automatic mode, which is the default, the Add-in plays the right animation by itself: standing,
walking, running, and the same with a load once an object is attached to one of the model's tools.

```python
ADDIN = "Animation Plugin"
answer = RDK.PluginCommand(ADDIN, "AddHuman", "")                        # "OK: Human"
RDK.PluginCommand(ADDIN, "SetMotion", "Human|Auto|On")                   # automatic animations (default)
RDK.PluginCommand(ADDIN, "SetMotion", "Human|Walk|Walking..|1535")       # animation of a motion type, by name
RDK.PluginCommand(ADDIN, "Save", "Human|/full/folder/Human.glb")         # export; "Load" imports a file
human = RDK.Item("Human", robolink.ITEM_TYPE_ROBOT)
human.MoveL([2000, 0, 0, 0])                                             # walks 2 m along X
```

An empty answer means the Add-in is not loaded. Animations play at the simulation speed, so 5
times faster than real time at RoboDK's default ratio. **`references/animation-addin.md`** has
every command with its answer, the motion types, how to carry an object, import and export, and
a complete operator that moves a box between two tables.

### Discovering commands, item parameters, and trigger actions

`Robolink.Command(cmd, value)` and `Item.setParam(param, value)` are generic escape hatches
covering far more behavior than named methods expose — but their valid names are defined by the
*running RoboDK application* (version + plugins), not by the SDK source, so they can't be fully
listed here once and for all. Query them live instead of guessing a name:

- `RDK.Command("", "")` → table of all global commands with descriptions.
- `item.setParam("", "")` (or `RDK.ActiveStation().setParam("", "")`) → table of all per-item /
  station commands.
- `RDK.Command("TriggerAction", "")` → valid trigger-action strings (undocumented elsewhere).

**`references/command-discovery.md`** has a full captured snapshot of all three tables (135
global commands, 57 item/station commands, 147 trigger actions; captured on RoboDK v6.0.7 and
identical on v6.2.2) plus
the parsing recipe and refresh instructions. Reach for it whenever you (or another skill built on
top of this one) need a command/parameter that isn't a named method — check the table first,
query live to confirm on a different RoboDK version, and don't invent a plausible-looking name.

## Examples

**[`Python/Examples/`](https://github.com/RoboDK/RoboDK-API/tree/master/Python/Examples)** is
the largest curated set (57 `Scripts/`, runnable as-is via `Tools ▸ Run Script`; 122 `Macros/`,
usually need adaptation) and the best starting point regardless of target language — port the
Python pattern once it's confirmed working. Its own README has a categorized index by topic
(connecting, motion, programs, curves/geometry, calibration, cameras, cell simulation, cycle
time, UI, vendor-specific).

Smaller per-language samples: [`Matlab/`](https://github.com/RoboDK/RoboDK-API/tree/master/Matlab)
(`Example_RoboDK*.m`), [`C++/Example/`](https://github.com/RoboDK/RoboDK-API/tree/master/C%2B%2B/Example),
[`C/example.c`](https://github.com/RoboDK/RoboDK-API/blob/master/C/example.c),
[`Visual Basic/Example/`](https://github.com/RoboDK/RoboDK-API/tree/master/Visual%20Basic/Example),
[`TypeScript/tests/robodk.test.ts`](https://github.com/RoboDK/RoboDK-API/blob/master/TypeScript/tests/robodk.test.ts).

## Porting checklist (Python → another language)

1. **Get it working in Python first** if you can — it's the reference implementation and the
   examples folder is deepest there. Port from a confirmed-working script, not from memory of
   the API shape.
2. **Method names carry over almost verbatim** (`setPose`, `MoveJ`, `ItemList`, ...) to
   TypeScript, C++, MATLAB, C's `Item_`/`RoboDK_` prefix form, and the C#/VB *Example* files.
   The one deliberate exception is the **C#/API NuGet package**, which renames to PascalCase
   (`SetPose`) behind `IRoboDk`/`IItem` interfaces — check `references/language-notes.md`
   before assuming a name.
3. **TypeScript: add `await` to every call.** A missed `await` silently hands back a `Promise`
   object instead of the value — `robot.Joints()` without `await` is not a joints array.
4. **C++: Qt is a hard dependency**, and Qt containers (`QList`, `QString`) appear in
   signatures — not `std::vector`/`std::string`.
5. **The degrees/radians split in `Pose()` vs `Pose_2_TxyzRxyz()` is a protocol-level fact, not
   a Python quirk** — it holds in every language's binding. Verify units explicitly rather than
   assuming a converted value's scale.
6. **Verify against that language's own tests/examples**, not the Python ones:
   [`Python/tests/`](https://github.com/RoboDK/RoboDK-API/tree/master/Python/tests) (needs a
   live RoboDK + matching `.rdk` station, see the `.cmd` files),
   [`TypeScript/tests/robodk.test.ts`](https://github.com/RoboDK/RoboDK-API/blob/master/TypeScript/tests/robodk.test.ts)
   (`npm test`).
7. **Protocol-level changes need porting by hand, everywhere.** If you're fixing a wire-format
   bug (not just an API convenience method), check whether `/Python`, `/TypeScript`, `/C++`,
   `/C#`, `/Matlab`, `/C`, and `/Visual Basic` all need the same fix — none of them share
   implementation.

## Where to look for more

All of the following are published, public docs — no local checkout needed:

- **Full Python API reference** (Sphinx-generated from docstrings, exhaustive per-method
  detail): https://robodk.com/doc/en/PythonAPI/index.html
  (module reference: https://robodk.com/doc/en/PythonAPI/robodk.html).
- **General, language-agnostic RoboDK API guide** (why/what before how — connecting, the three
  run modes, command-line options): https://robodk.com/doc/en/RoboDK-API.html
- **Post processors** — the separate `RobotPost` layer that turns a RoboDK-simulated program
  into real controller code; ships with the RoboDK installation (`RoboDK/Posts/`), not with
  this skill. Reach for it — and for `robodk-post-processor-builder` — once you're past "the
  simulation moves correctly" and into "the generated `.src`/`.mod`/`.ls` file is wrong."
  https://robodk.com/doc/en/PythonAPI/postprocessor.html
- **RoboDK Plug-In interface** (distinct from this client API — for C++/Qt code that runs
  *inside* RoboDK rather than connecting to it over the socket; `robodk-plugin` covers writing
  one, and when it is worth it over a script or a Python Add-in):
  [`C++/PluginApiExample/`](https://github.com/RoboDK/RoboDK-API/tree/master/C%2B%2B/PluginApiExample),
  https://robodk.com/doc/en/PlugIns/index.html.

## Common pitfalls

1. **Degrees vs. radians.** `Pose(x,y,z,rx,ry,rz)` takes degrees; `Pose_2_TxyzRxyz(pose)`
   returns radians. Mixing them silently produces a wildly wrong orientation, not an error.
2. **Local vs. absolute pose.** `setPose`/`Pose()` are relative to the item's parent;
   `setPoseAbs`/`PoseAbs()` are world-frame. Reparenting an item changes what `Pose()` means
   without changing `PoseAbs()`.
3. **Ambiguous `RDK.Item(name)` lookups.** Without an `itemtype` filter, a name that collides
   across a target and a program (for instance) resolves to whichever RoboDK finds first — pass
   the `ITEM_TYPE_*` explicitly whenever the name isn't guaranteed unique.
4. **`MoveL`/`MoveC` on a joint-only target.** These need a pose; a target created as
   joint-space-only doesn't have one. Check `item.isJointTarget()` before assuming a pose exists.
5. **`RUNMODE_RUN_ROBOT` moves the physical robot.** It is not the default and should never be
   set implicitly by copy-pasted example code. If the task genuinely calls for real-robot motion,
   hand it to `robodk-real-robot-control` rather than wiring `Connect()`/`RUNMODE_RUN_ROBOT` up here.
6. **TypeScript: unawaited promises.** Every `Robolink`/`Item` method is `async`; forgetting
   `await` is the most common bug when porting a Python script line-for-line.
7. **C#: don't blend the two integration styles.** `RoboDK.cs` (Example, lowercase `setPose`)
   and the NuGet `IRoboDk`/`IItem` package (PascalCase `SetPose`) are separate implementations
   with separate method casing — reference material for one won't compile against the other.
8. **Protocol-level changes need porting by hand, everywhere** — see checklist item 7 above.
9. **Headless Linux startup is easy to get wrong.** Launched through `Robolink()`, `-NOUI` is
   enough: the binding adds `--platform minimal` itself, so don't add it by hand. What still
   bites is the machine — without the Qt platform-plugin apt packages RoboDK fails to start with
   no obvious error — and the server/CI/container case where the binary is started directly and
   `--platform minimal` *is* yours to pass. Follow `references/headless-testing.md` rather than
   guessing flags.
10. **Inventing `Command()`/`setParam()` names.** These calls accept arbitrary strings and fail
    silently or do the wrong thing on an unrecognized one. Check `references/command-discovery.md`
    (a captured snapshot of every valid name) first, and re-query live if you're on a RoboDK
    version other than the one it was captured against.
11. **Leaking test/debug scaffolding into sample code shown to the user.** Headless
    `args=[...]`, `close_std_out`, and printing `RDK.License()` are how you verify a script works
    against a live instance — not part of the task it's solving. Default sample code to plain
    `RDK = robolink.Robolink()` plus the task logic; surface headless/licensing mechanics only if
    the user is specifically asking about testing or licensing.
12. **`RDK.Save(filename, itemsave=0)` return value is not a success signal.** The Python binding
    has no `return` statement at all — it always yields `None`, whether or not the file was
    actually written (a raised exception is the only in-band failure signal, via
    `_check_status()`). Never gate success on `bool(RDK.Save(...))`; verify by checking that the
    target file exists (`Path(filename).exists()`) and, ideally, recording its size.
13. **`SolveIK` on a TCP pose or a station pose.** `robot.SolveIK(pose)` takes the *flange*
    pose relative to the *robot base* — not the TCP, not a pose in the active reference frame,
    not a station pose. Give it a target's pose, or `robot.Pose()` of a robot that carries a tool
    or sits away from the origin, and it returns no solution (an empty `Mat`) for a point that is
    plainly reachable. Pass both explicitly:
    `robot.SolveIK(pose, tool=robot.PoseTool(), reference=robot.PoseFrame())` for a pose in the
    robot's active reference frame, or `reference=robomath.invH(robot.Parent().PoseAbs())` for a
    pose in station coordinates. `MoveJ`/`MoveL` apply the active tool and frame themselves, so
    the same pose can move correctly and still "fail" `SolveIK`. `SolveFK` mirrors this: without
    `tool`/`reference` it returns the flange relative to the base.
14. **RoboDK closing or crashing in the middle of a call.** From `robodk` 6.1.1 every API call
    raises `ConnectionError` when the connection is lost. With an older package on macOS or
    Linux, a call that was waiting for a reply could instead spin at 100% CPU forever — if a
    script "hangs" right after RoboDK disappeared, check `robodk.__version__` before debugging
    the script. A call that blocks while RoboDK is alive and busy is a different matter and
    still has no timeout.
15. **Screenshots on headless Linux with `-NOUI`, `minimal` or `offscreen`.** None of them
    works: `--platform minimal -NOUI` answers `Unable to save file` to `Command('Snapshot', ...)`,
    and Qt's `offscreen` platform segfaults RoboDK (at startup with the UI, on `Cam2D_Add` with
    `-NOUI`). Run RoboDK with its normal window on a virtual display instead (`Xvfb` + the `xcb`
    platform, no `-NOUI`), then `Command('SetSize3D', 'WxH')` and `Command('Snapshot', file)`.
    `SetSize3D` answers `OK` even when it did nothing (window never shown: `-NOUI`, `-HIDDEN`), so
    read the size of the image you got rather than trusting the reply. Recipe:
    `references/headless-testing.md`, section (C).
16. **Simulated camera image size: `SIZE=WxH DOCKED`, not `SIZE=WxH` or `SNAPSHOT=WxH`, on a
    virtual display.** On Linux with no real screen, `Cam2D_Add(item, '... SIZE=640x480 DOCKED')`
    returned a real image of that size every time. `SIZE=640x480` alone opens a separate camera
    window that is never shown and returns a 100x75 image of noise; `SNAPSHOT=640x480` returns
    the right size but, most of the time, a fully transparent image. Neither raises or reports
    an error. A docked camera shares the main window, so the 3D view is smaller while it is open
    — take 3D-view screenshots before `Cam2D_Add` or after `Cam2D_Close`.
17. **`robodk_ip='localhost'` starts a local RoboDK when nothing answers.** Targeting a RoboDK in
    a container or on a forwarded port with the default host means a stopped or broken remote
    instance is silently replaced by a freshly launched local one, and the script "works". Pass
    `robodk_ip='127.0.0.1'` (or the real address): the binding only auto-launches for the literal
    string `localhost`, so the connection then fails as it should.

18. **A robot synchronized with an external axis has more than 6 joints.** After
    `robot.setLink(gantry)` every move, target and `setJoints` needs all of them (a move with 6
    sends the external axes to 0), one joint speed serves degrees and millimetres alike, and
    `SolveFK`/`SolveIK` work in the frame of the external axis' base. With rendering off, call
    `RDK.Update()` before `setLink`. See `references/synchronized-axes-and-grippers.md`.
19. **`tool.PoseAbs()` is the flange, not the TCP.** A tool item sits on the flange; its TCP is
    `robot.PoseTool()` further on. For the TCP in station coordinates use
    `tool.PoseAbs() * robot.PoseTool()`, or `robot.SolveFK` with `tool=` and `reference=`.
20. **Treating the simulated camera as a real one, or the other way round.** It is an ideal
    pinhole (`FOV` is the vertical angle; no distortion, no noise), it sees the inside of a
    housing it is placed in, and its depth picture needs RoboDK 6.3.0 or later on macOS (one
    constant value before that). Check the size and the values of a depth picture before using
    it. See `references/simulated-camera.md`.
21. **`AddFile` does not always return the thing you loaded.** A `.rdka` file has the same format
    as a `.rdk` station; only the extension differs, and it tells RoboDK to add the content to the
    open station instead of opening a new one. A `.rdka` or `.rdk` file is merged
    into the open station and the call returns the **station** item (`Type()` is
    `ITEM_TYPE_STATION`, 1); an empty station also takes the file's name. Look the new items up by
    name afterwards, and check `Type()` before using what `AddFile` returned as a frame or object.
22. **A probe that can hang.** A call that waits for RoboDK has no time limit (one depth snapshot
    here would have waited an hour). Run a first try of an unfamiliar call from a process with a
    watchdog, with `python -u` and its output in a file, so a hang costs seconds and leaves a trace.
23. **`item.setParam(name, "text")` stores nothing.** With a text value `setParam` is a command
    to RoboDK (see "Discovering commands"); a value an Add-in reads from the item, such as the
    Physics Add-in's `Physics/Shape`, is only stored when given as **bytes**:
    `item.setParam("Physics/Shape", b"convexhull")`. Neither form raises. Read it back with
    `item.getParam(name)` in a station that was saved and opened again.
24. **A simulated camera that exists keeps its settings.** `Cam2D_Add(frame, settings, camera)`
    on a camera item that is already there opens it with its old size and field of view, and
    nothing says so. To change a camera, close it and call `Cam2D_SetParams(settings, camera)`, or
    `Delete()` the item and add a new one. Check
    the shape of the first picture against what was asked for.
25. **macOS slows a hidden RoboDK down ("App Nap").** After about half a minute without a window
    a simulation advanced 16 steps a second instead of 800: twice the simulated time for the same
    work, and results that differ. Start it with `args=["-NSAppSleepDisabled", "YES"]`.
26. **A station's Python programs run with RoboDK's own Python**, not with the environment the
    station was built from, and that Python may lack a package (OpenCV, here). In a script that
    is saved in a station, fall back to `robolink.import_install("cv2", "opencv-python")` when the
    import fails, and test the saved station in a fresh RoboDK, not only the script.
27. **A program that has run leaves its path drawn over the cell** (thin yellow lines), and the
    lines stay after the program is deleted. `RDK.Command("Trace", "Reset")` clears them;
    `"Trace", "Off"` before the programs run did not prevent them. A script that runs many
    temporary programs clears the trace after each. To find which call clears something drawn in
    the 3D view, take a snapshot after each candidate and count the pixels of that colour.

## Bundled files

- `references/language-notes.md` — per-language quick-start snippet, install command, and
  naming-convention caveats for all seven languages.
- `references/api-surface.md` — fuller Robolink/Item/Mat method and constant inventory than
  fits in this file, organized by category (connection, item lookup, pose/joints, motion,
  programs, collisions, cameras, calibration, ...).
- `references/command-discovery.md` — captured snapshot of all `Robolink.Command()` global
  commands, `Item.setParam()` per-item/station commands, and `TriggerAction` values, plus how to
  re-capture them from a live RoboDK instance when working against a different version.
- `references/simulated-camera.md` — measuring with `Cam2D_Add`/`Cam2D_Snapshot`: the pinhole
  model, the settings and how to read them back, copying a real camera's figures, the depth
  picture and how to check it.
- `references/synchronized-axes-and-grippers.md` — `robot.setLink` (a robot with its external
  axes as one), building a two-jaw gripper mechanism, and a simulated program that waits for a
  script through `setDO`/`waitDI`.
- `references/animation-addin.md` — the Animation Add-in through `PluginCommand`: adding the
  human model, importing and exporting animated models, automatic animations and the animation
  of each motion type, moving a model with targets and programs, carrying an object, and the
  simulation speed.
- `references/headless-testing.md` — running RoboDK with no display: quick script verification
  via `Robolink(args=[...])`, the full flag rationale, the `close_std_out` callable form, the
  server/CI/container recipe, and how to take screenshots and simulated-camera images on
  headless Linux (virtual display, image sizes, what crashes).
- `references/linux-update-and-license.md` — verified Linux workflow for updating an existing
  RoboDK install via a temporary-directory-and-swap pattern, plus command-line license activation
  (`-LCMD=...`) and the verification gate for it (a logged `OK` doesn't mean the license is
  actually active).
- `assets/robodk-api/robodk/` — a copy of the actual Python `robodk` package source
  (`robolink.py`, `robomath.py`, `robodialogs.py`, `robofileio.py`, `roboapps.py`,
  `robolinkutils.py`), laid out as a real importable package so `sys.path.insert(0,
  ".../assets/robodk-api")` + `from robodk import robolink` resolves here. Read it directly for
  an exact signature/docstring instead of trusting the summary above or `api-surface.md`. See
  `assets/robodk-api/SNAPSHOT.md` for the source version/commit and how to refresh it.
  **This is a live runtime dependency, not just a read-only reference** — it pins a known-good
  release (currently 6.1.1; 6.0.2 was the first with context-manager support and `ROBODK_AI`)
  instead of trusting whatever `robodk` version an environment happens to have installed. The
  scripts of other skills load this copy too: they look for a sibling
  `robodk-api/assets/robodk-api/` folder. Keep it refreshed rather than letting it drift stale.
- `robodk_api/paths.py` — a small importable module (`pip install .` from this skill folder)
  that finds a RoboDK install and its Library folder on Windows, macOS and Linux:
  `robodk_root_candidates()`/`resolve_robodk_root()`/`resolve_robodk_library_dir()`. Use it,
  rather than a hardcoded path, in a tool that has to locate RoboDK before it can connect.
  Nothing in this file depends on it — see this skill's own `README.md`.

Everything above is self-contained (no dependency on files outside this skill folder). Because
other skills' scripts find the bundled SDK through a sibling `robodk-api/assets/robodk-api/`
folder, keep this folder's name and layout if you move it. Example *code* still lives only in
the [`Python/Examples/`](https://github.com/RoboDK/RoboDK-API/tree/master/Python/Examples) folder
of the RoboDK-API repo itself (linked above), not duplicated here — only the importable package
source is bundled.
