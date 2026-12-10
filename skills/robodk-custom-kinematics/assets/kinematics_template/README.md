# customkinematics — RoboDK custom kinematics library template

A starting point for a library that replaces RoboDK's forward/inverse kinematics for one
robot. Derived from RoboDK's `samplekinematics` (MIT). No Qt, no other dependency.

| File | Role |
|---|---|
| `customkinematics.h` | The four exported functions with their contract |
| `customkinematics.cpp` | `ptr_robot` accessors, pose helpers, a DH-chain `SolveFK`/`SolveFK_CAD`, and `SolveIK`/`Joints2Config` stubs returning -1 |
| `customkinematics.pro` | qmake project; builds into `./build` |
| `CMakeLists.txt` | CMake equivalent |

## Use

1. Copy this folder and rename the target (`TARGET` in the `.pro`, `project()`/target in CMake,
   the file names). The file name is what RoboDK shows when you pick the library.
2. Put your model in `customkinematics.cpp` (see the `MODEL` comment): for a robot of the RoboDK
   library, RoboDK does not provide the DH table in `ptr_robot`, so the library carries its own
   model, selected by `robotName(ptr_robot)`.
3. Implement `SolveIK` (and `Joints2Config` if RoboDK's default flags are wrong for your robot).
   Keep `-1` for anything you do not implement.
4. Build:

   ```bash
   qmake customkinematics.pro && make                               # macOS / Linux
   qmake customkinematics.pro -spec win32-msvc && nmake release     # Windows, VS developer prompt
   ```

5. Test without RoboDK with the harness next to this template
   (`../test_harness`): `py -m pytest ../test_harness --library build/customkinematics.dll`.
6. Close RoboDK, copy the library into `<RoboDK>/bin/robotextensions/` (macOS:
   `RoboDK.app/Contents/MacOS/robotextensions/`), start RoboDK, then link it:
   `robot.setParam("KinematicsLibrary", "customkinematics")` from the API (RoboDK 6.2.5+), or
   double-click the robot ➔ **Parameters** ➔ **Robot Kinematics** ➔ **Options** ➔ **Select Library**.
7. `py ../test_harness/robodk_live_check.py --robot "<name>" --library customkinematics --compare-default`
   checks the round trip in RoboDK and that the library changes the answer.

Requires RoboDK 6.0.6 or later (6.2.5 for linking from the API).
