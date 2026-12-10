# Building, installing and linking a custom kinematics library

## Toolchain

Plain C++17, no Qt, no RoboDK headers. Any compiler for the platform works; the library is not
tied to RoboDK's Qt build **as long as you keep Qt out of it** (do not use `robodk_interface/`'s
`Matrix4x4` for convenience — it pulls `QMatrix4x4`, and then the library must match RoboDK's
exact Qt). Eigen (MPL-2, header-only) is a good matrix library; the FANUC CRX library uses it.

| Platform | Output name | Notes |
|---|---|---|
| Windows x64 | `name.dll` | MSVC or clang-cl from a Visual Studio developer prompt. Use the dynamic CRT (`/MD`) unless you know why not |
| Linux x64 | `name.so` (or `libname.so`) | `-fvisibility=hidden` with explicit exports keeps the symbol table clean |
| macOS | `name.dylib` | Universal or matching RoboDK's architecture (arm64 on Apple silicon) |

RoboDK only looks at the folder, not the name, so pick a name that identifies the robot family.

## qmake

The template's `customkinematics.pro`:

```qmake
CONFIG -= qt
QT -= core gui
TEMPLATE = lib
CONFIG += c++17 plugin        # plugin: no versioned lib<name>.so.1.0.0 + symlinks on Linux/macOS
TARGET = customkinematics     # do not set VERSION: Windows would append it (customkinematics0.dll)
isEmpty(DESTDIR): DESTDIR = $$PWD/build
macx: CONFIG -= app_bundle
win32-msvc: QMAKE_CXXFLAGS_WARN_ON = -W4
unix: QMAKE_CXXFLAGS += -Wall -Wextra -fvisibility=hidden
SOURCES += customkinematics.cpp
HEADERS += customkinematics.h
```

```bash
qmake customkinematics.pro && make                               # macOS / Linux
qmake customkinematics.pro -spec win32-msvc && nmake release     # Windows, VS developer prompt (nmake or jom)
qmake customkinematics.pro "DESTDIR=C:/RoboDK/bin/robotextensions"   # deploy straight into RoboDK (closed)
```

qmake notes: `~` in a path is **not** expanded (use `$$(HOME)`); `CONFIG(release, debug|release)`
blocks are evaluated on every platform, so guard platform paths with `win32:`/`macx:`/`linux:`;
a `DEFINES += CK_DEBUG` change is not picked up by an existing Makefile until `make clean`.

## CMake

The template's `CMakeLists.txt` builds the same library with `/W4` or `-Wall -Wextra`, hidden
visibility, an optional `-DCK_DEBUG=ON`, and an optional post-build copy into
`-DROBODK_ROBOTEXTENSIONS=<folder>`:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
```

With Visual Studio generators the file is in `build/Release/`; with Ninja in `build/`.

## Where RoboDK looks

| Platform | Folder |
|---|---|
| Windows | `C:\RoboDK\bin\robotextensions\` (RoboDK's install root is in the registry, `HKLM\SOFTWARE\RoboDK\INSTDIR`) |
| macOS | `~/RoboDK/RoboDK.app/Contents/MacOS/robotextensions/` |
| Linux | `~/RoboDK/bin/robotextensions/` |

RoboDK scans the folder **at startup**. After copying a new build: close RoboDK, copy, start
RoboDK. A build that writes directly into the folder while RoboDK runs fails on the locked file
(Windows) or leaves RoboDK with the old code loaded (elsewhere).

Everything the library loads at runtime (URDF files, parameter files) goes next to it, resolved
through the library's own path ([ptr-robot-caveat.md](ptr-robot-caveat.md#model-files-next-to-the-library)).

## Linking the library to a robot

The link is per robot item: two robots of the same model each need it. It is saved with the
station, or with the robot (**File ➔ Save item**) to carry it in the `.robot` file.

### From the API (RoboDK 6.2.5 and later)

The robot parameter `KinematicsLibrary` takes the file name **without extension** (the same
call works on every platform) and looks it up in RoboDK's `robotextensions` folder, which is read
when RoboDK starts:

```python
answer = robot.setParam("KinematicsLibrary", "kassow")   # "OK" — or "Library not found", link unchanged
robot.setParam("KinematicsLibrary", "")                  # reads it back: "kassow"; "Default" when none
robot.setParam("KinematicsLibrary", "Default")           # "OK": RoboDK's own kinematics again
```

```cpp
QString answer = robot->setParam("KinematicsLibrary", "kassow");   // C++ API and Plug-in interface alike
```

Verified on RoboDK 6.2.5 (build 27101): the answer strings above, immediate effect
(`SolveIK_All` changes in the same session, no restart), and the link surviving a station save
and reload. `getParam("KinematicsLibrary")` is **not** the reader — it returns empty bytes; read
with `setParam` and an empty value. Before 6.2.5 the parameter is unknown and the call is silently
ignored: check `rdk.Version()` first.

### In the GUI

1. Double-click the robot in the station tree.
2. **Parameters**.
3. Under **Robot Kinematics**, click **Options**.
4. **Select Library**, pick the file.
5. Save the station or the robot.

The documentation page for this dialog is https://robodk.com/doc/en/PlugIns/index.html#LinkKinematics.

## Debug tracing

The template prints a line per call when built with `CK_DEBUG` (qmake `DEFINES += CK_DEBUG`,
CMake `-DCK_DEBUG=ON`). On Windows RoboDK has no console, so stdout is lost — write to a file
(`std::ofstream` opened once, path next to the library) or use `OutputDebugStringA` and watch it
with DebugView. Never leave tracing on in a shipped build: `SolveFK` runs thousands of times per
second during simulation and a line per call dominates the cost.

The offline harness (`assets/test_harness`) sees stdout, so a debug build run there shows the
calls and the robot name RoboDK would pass.

## Uninstalling

Close RoboDK, delete the file from `robotextensions/`, start RoboDK. A robot still linked to a
missing library falls back to RoboDK's own solver.

## What was verified where

- Windows 11, RoboDK 6.2.3, Qt 5.15 qmake with MSVC 2022: the official sample (after the fixes
  that produced the template) builds warning-free at `/W4` with and without the debug macro,
  exports the four symbols (`dumpbin /EXPORTS`), and passes the offline harness except the
  placeholder-IK round trip.
- Linux and macOS commands above follow the official sample's `.pro` and RoboDK's documentation;
  they were not run for this skill.
