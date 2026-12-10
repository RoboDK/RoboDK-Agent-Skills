---
name: robodk-custom-kinematics
description: Write, build, test and debug a RoboDK custom robot kinematics library — the shared library (.dll, .so, .dylib) RoboDK loads from its robotextensions folder, exporting SolveFK, SolveFK_CAD, SolveIK and Joints2Config as plain C functions so RoboDK uses your forward/inverse kinematics for one robot instead of its own solver (non-spherical wrists, 7-axis arms, gantries, controller-exact solutions). Use when the user mentions custom kinematics, a kinematics DLL or library for RoboDK, robotextensions, samplekinematics, ptr_robot, "Select Library" under Robot Kinematics, the KinematicsLibrary robot parameter, SolveIK/SolveFK exports, or a robot that RoboDK's solver gets wrong. Not for a C++/Qt Plug-in implementing IAppRoboDK (robodk-plugin, a different interface loaded from a different folder) and not for deriving a DH table or building a .robot mechanism, which is robot modelling, not a solver library.
version: 1.0.0
author: RoboDK
license: MIT
platforms: [linux, windows, macos]
metadata:
  tags: [robodk, kinematics, inverse-kinematics, forward-kinematics, robotextensions, c++, dll, solver]
  category: software-development
  related_skills: [robodk-plugin, robodk-api]
---

# RoboDK custom kinematics libraries

A custom kinematics library replaces the solver RoboDK uses for one robot. It is a shared
library in RoboDK's `robotextensions` folder that exports four plain C functions; RoboDK loads
it at startup and the user links it to a robot in the robot's parameters. No Qt, no RoboDK
headers: a C++17 compiler is all it takes. One library can serve several robots by looking at the
robot name it is handed.

Needs **RoboDK 6.0.6** or later (6.0.5 and earlier had different signatures).

## When to use this vs the neighbouring skills

| You need | Skill |
|---|---|
| RoboDK to compute FK/IK the way the controller does, or at all (non-spherical wrist, 7 axes, gantry, closed-form postures) | **this skill** — a library of flat C exports in `robotextensions/` |
| A native extension of RoboDK's window, menus, events or in-process API (`IAppRoboDK`, `IRoboDK`, `IItem`) | `robodk-plugin` — a Qt library in `plugins/`, a different interface; it does not change how RoboDK solves a robot |
| A script that calls `robot.SolveFK` / `SolveIK` / `SolveIK_All` | `robodk-api` — also how you test a linked library from the outside |
| The DH table, link lengths or a `.robot` mechanism of a robot | robot modelling (RoboDK's Build Mechanism dialog, DH tables, `BuildMechanism` in the API) — not a solver library, and not covered by a shipping skill here. Do not write a solver library to fix a wrong model |

First check that a library is really needed: a robot whose model is right usually works with
RoboDK's own solver. Write one when RoboDK's solution is wrong for a robot it cannot represent
analytically (the FANUC CRX non-spherical wrist is the classic case), when the controller's own
choice of posture must be reproduced, or when a 7-axis redundancy has to be resolved the
vendor's way.

## The interface, in brief

```c
int SolveFK     (const double *joints, double pose[16], const void *ptr_robot);
int SolveFK_CAD (const double *joints, double pose[16], double *joint_poses, int max_poses, const void *ptr_robot);
int SolveIK     (const double pose[16], double *joints, double *joints_all, int max_solutions,
                 const double *joints_approx, const void *ptr_robot);
int Joints2Config(const double *joints, double config[3], const void *ptr_robot);
```

- Return **1** valid, **0** no solution, **-1 "use RoboDK's own"**. `SolveIK` returns the
  number of solutions. Every function decides on its own, so a library may implement only
  `SolveIK` and return -1 from the rest.
- Joints in **degrees** (revolute) or **mm** (prismatic); a pose is a 4×4 matrix stored
  **column-major** in 16 doubles, positions in mm, flange with respect to the robot base
  (no tool, no reference frame).
- `joints_all` holds **12 doubles per solution** whatever the number of joints; the solution
  written to `joints` must also be among them. `joint_poses` holds `max_poses` poses, index 0
  the base, index `i+1` the pose after joint `i`; RoboDK passes `max_poses ≥ nDOFs + 1`.
- `ptr_robot` is an opaque table of doubles (20 per row) describing the robot item: name,
  number of axes, joint senses, joint limits, base and tool adaptors, DH rows.

Full detail — every parameter, the row layout, accessor code, export checks:
**[references/abi.md](references/abi.md)**.

## What RoboDK gives you in `ptr_robot`

The name (row 90), number of axes, joint senses, joint limits and base/tool adaptors are always
filled. **The DH table (rows 10 and up) is not provided for the robots of the RoboDK library**,
so "reading the robot's kinematics from the robot object" does not work in general — the
official sample does exactly that and only works for a mechanism whose DH rows RoboDK exposes.
The one known exception is the FANUC CRX family, whose `*-Custom.robot` models expose their DH
rows. For any other robot the library carries its own model (hardcoded DH table, closed-form
geometry, a URDF file next to the library) and uses the robot name to pick it.
**[references/ptr-robot-caveat.md](references/ptr-robot-caveat.md)** has the detection code, the
name-dispatch pattern and how to locate files next to the library.

## Workflow

### 1. Confirm the need and the robot name

Ask what is wrong with RoboDK's solution and for which robot. Read the exact robot name
(`robot.Name()` through the API, or the station tree) — that string, up to 59 characters, is
what the library receives and must match if it dispatches on it. Decide which functions to
implement: FK and IK from the same model (recommended: otherwise RoboDK's FK and your IK can
disagree and targets drift on round trips), IK only, `Joints2Config` only when RoboDK's default
posture flags are wrong for the robot.

### 2. Choose where the model comes from

- A mechanism whose DH rows RoboDK exposes (the CRX models): read them from `ptr_robot`.
- Anything else: embed the model. A hardcoded DH table or closed-form geometry per robot name,
  or a model file (URDF, JSON) in a folder next to the library, located through the library's
  own path. Verify the model against RoboDK's FK of the same robot before writing any IK.

### 3. Scaffold

Copy `assets/kinematics_template/` and rename the target: `customkinematics.h/.cpp` (the four
exports, `ptr_robot` accessors with named offsets, column-major pose helpers, a DH-chain FK, IK
and `Joints2Config` stubs returning -1), a qmake `.pro` and a `CMakeLists.txt` that build into a
local `build/` folder, and a README. It is the official sample with its bugs fixed and the
placeholder IK removed.

### 4. Implement, FK first

1. `SolveFK`: compute, then compare with `robot.SolveFK(q)` from RoboDK for a dozen joint sets
   (API: `robodk-api`). They must agree to about 1e-6 mm, or the model is not the one RoboDK
   uses (tool adaptor, zero offsets, senses, J2/J3 coupling on FANUC arms are the usual causes).
2. `SolveFK_CAD`: the same chain, writing each link pose into its own slot of `joint_poses`.
3. `SolveIK`: enumerate every posture, check the joint limits, wrap each revolute joint to the
   turn closest to `joints_approx`, put the closest solution in `joints` and all of them in
   `joints_all`, never more than `max_solutions`. Return 0 when nothing is reachable. Verify
   each candidate by running your FK on it before returning it.
4. `Joints2Config` if needed: `[rear, lower arm, flip]` as 0/1.
5. Return -1 from whatever you did not implement. Keep every call allocation-free and fast:
   RoboDK calls `SolveFK` thousands of times per second while simulating.

### 5. Build

```bash
qmake customkinematics.pro && make                               # macOS / Linux
qmake customkinematics.pro -spec win32-msvc && nmake release     # Windows, from a VS developer prompt
cmake -S . -B build && cmake --build build --config Release      # or CMake
```

Build into a local folder, never straight into RoboDK's `robotextensions` while RoboDK is open
(the file is locked and the copy fails half-way). Toolchains, output names per platform and
how to check the exports: **[references/build-and-install.md](references/build-and-install.md)**.

### 6. Test without RoboDK

```bash
py -m pytest assets/test_harness --library build/customkinematics.dll          # Windows
python3 -m pytest assets/test_harness --library build/customkinematics.so      # Linux
```

The harness loads the library with ctypes, builds a `ptr_robot` table the way RoboDK does and
checks: exports present, FK valid and (for a DH-driven FK) equal to a NumPy product of the same
table, out-of-limits joints give 0, `SolveFK_CAD` consistent with `SolveFK` and refusing a short
buffer, IK honouring `max_solutions`, the chosen solution present in `joints_all`, the 12-double
stride, FK∘IK round trip, configuration flags 0/1. Options: `--ndof`, `--robot-name` (what the
library dispatches on), `--no-dh-check` for a library with its own model. Tests whose function
returns -1 are skipped, not failed. **[references/testing.md](references/testing.md)** explains
each test and how to add fixtures from a controller.

### 7. Install, link, test in RoboDK

1. Close RoboDK, copy the library (and any model files it loads) into
   `<RoboDK>/bin/robotextensions/` (macOS: `RoboDK.app/Contents/MacOS/robotextensions/`).
2. Start RoboDK: the folder is read at startup only.
3. Link it to the robot. From the API (RoboDK **6.2.5** and later), with the file name without
   its extension:

   ```python
   robot.setParam("KinematicsLibrary", "kassow")     # "OK", or "Library not found"
   robot.setParam("KinematicsLibrary", "")           # reads it back: "kassow", or "Default"
   robot.setParam("KinematicsLibrary", "Default")    # back to RoboDK's own kinematics
   ```

   It takes effect at once, and the link is saved with the station or the `.robot` file. Before
   6.2.5, or by hand: double-click the robot ➔ **Parameters** ➔ under **Robot Kinematics**
   click **Options** ➔ **Select Library** ➔ pick the file, then save.
4. `py assets/test_harness/robodk_live_check.py --robot "<name>" --library kassow --compare-default`
   links the library, samples joints, runs `SolveFK` ➔ `SolveIK_All` ➔ `SolveFK` through the
   API, reports any solution that does not map back onto its pose, then repeats the samples
   with RoboDK's own kinematics and tells you how many answers changed — zero means the library
   is not being used (every function returning -1, or a model identical to RoboDK's).

### 8. Ship

Version macro in the header, a changelog, the license of the library and of everything it
links (Eigen is MPL-2, KDL is LGPL — a static link has obligations), the model files next to
the binary, and the list of robot names it recognises in the README.

## Pitfalls

- **Reading the DH rows for a library robot.** They are zeros; FK silently returns the base
  pose times the tool. Detect an all-zero table and either return -1 or use the embedded model
  ([references/ptr-robot-caveat.md](references/ptr-robot-caveat.md)).
- **FK from RoboDK, IK from your model.** Any difference (tool adaptor, zero offset, joint
  sense, coupling) makes targets move when RoboDK round-trips IK ➔ FK. Implement both from one
  model, and verify FK against RoboDK's first.
- **Returning -2, 2, or a count from FK.** The contract is 1 / 0 / -1; the official sample
  returned -2 for out-of-limits joints for years. Only `SolveIK` returns a count.
- **Multiplying a pose into itself.** A plain 4×4 multiply with `out` aliasing an input gives
  garbage; accumulate into a temporary or alternate two buffers. The sample copies first; a
  derived library dropped the copy and shipped a wrong FK.
- **A stride of nDOFs in `joints_all`.** The stride is 12 whatever the robot. The harness
  reads the raw buffer to catch this.
- **Writing past `max_solutions` or `max_poses`.** RoboDK sizes the buffers; respect the counts
  and return -1 if the buffer cannot hold what you need.
- **Applying joint senses twice** (once from `ptr_robot`, once in your own model), or not at
  all. Decide where the sign lives and verify against RoboDK's FK.
- **Degrees vs radians, row- vs column-major.** Joints and limits in the interface are in
  degrees; DH, base and tool rows in `ptr_robot` are in radians. Poses are column-major: `pose[12..14]` is the position.
- **`std::cout` on every call.** It costs more than the kinematics and goes nowhere on
  Windows (RoboDK has no console). Put tracing behind a macro that is off by default.
- **The old library is still loaded.** RoboDK reads `robotextensions/` at startup; after a
  rebuild, close RoboDK, copy, start again. A locked DLL also makes a build that deploys into
  that folder fail.
- **Two names for one library.** qmake's `VERSION` makes Windows append it (`name0.dll`)
  while CMake produces `name.dll`; RoboDK sees two different libraries. Do not set `VERSION`,
  or use `CONFIG += plugin`.
- **The robot name does not match.** Dispatch compares the full string RoboDK stores (59
  characters at most); a renamed robot silently falls back to RoboDK's solver because your
  functions return -1. Log the unknown name once in debug builds.
- **Linking Qt or RoboDK's `robodk_interface/`** for a matrix type ties the library to the
  exact Qt build of RoboDK and breaks on the next upgrade. Plain `double[16]` or Eigen.
- **`~` in a qmake `DESTDIR`.** qmake does not expand it; use `$$(HOME)`.
- **`setParam("KinematicsLibrary", …)` before RoboDK 6.2.5.** The parameter does not exist
  there and nothing says so; check `rdk.Version()` first (the live script does) and fall back to
  the GUI. On 6.2.5+ read the answer: `"Library not found"` means the file is not in
  `robotextensions/` — it was copied after RoboDK started, or the name has an extension or a
  version suffix (`crx_kinematics0`, not `crx_kinematics`).
- **RoboDK 6.0.5 and earlier.** Different signatures (`int *nposes`, `int *n_solutions`);
  a library built for them loads but computes nothing. Target 6.0.6+.

## Simulation only

Like every skill here except `robodk-real-robot-control`, this one stays in simulation. A
kinematics library changes what RoboDK computes and generates; validating the result on a real
controller is that skill's business and needs its confirmation protocol.

## Bundled files

| File | What it is |
|---|---|
| [references/abi.md](references/abi.md) | The four functions parameter by parameter, return codes, buffer layouts, the `ptr_robot` row layout with accessor code, version history, how to list the exports |
| [references/ptr-robot-caveat.md](references/ptr-robot-caveat.md) | What RoboDK fills in `ptr_robot` for which robots, detecting an empty DH table, dispatching on the robot name, finding model files next to the library |
| [references/build-and-install.md](references/build-and-install.md) | qmake and CMake projects, toolchains per platform, output names, deploying, linking in RoboDK, debug tracing, uninstalling |
| [references/testing.md](references/testing.md) | The ctypes harness test by test, fixtures from a controller, the live RoboDK round trip, what was verified where |
| [references/worked-examples.md](references/worked-examples.md) | Three real libraries (FANUC CRX, Kassow 7-axis, a portal machine): what each does well and what to avoid |
| `assets/kinematics_template/` | `customkinematics.h/.cpp`, `.pro`, `CMakeLists.txt`, README — the fixed sample as a starting point |
| `assets/test_harness/` | `conftest.py` + `test_smoke.py` (offline, ctypes) and `robodk_live_check.py` (through the API) |

## Public references

- The official sample: https://github.com/RoboDK/Plug-In-Interface/tree/master/robotextensions/samplekinematics
- RoboDK documentation, Plug-in interface, "Custom robot kinematics":
  https://robodk.com/doc/en/PlugIns/index.html#LinkKinematics
- RoboDK's collection of libraries (FANUC CRX, Kassow, reviews): https://github.com/RoboDK/Kinematics-Custom
- The FANUC CRX closed-form solution the CRX library implements: M. Abbes, G. Poisson,
  "Geometric Approach for Inverse Kinematics of the FANUC CRX Collaborative Robot",
  https://doi.org/10.3390/robotics13060091
