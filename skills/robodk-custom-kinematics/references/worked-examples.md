# Worked examples

Three real libraries, each illustrating a different way to get the model and a different set
of mistakes. The first two are in RoboDK's
[Kinematics-Custom](https://github.com/RoboDK/Kinematics-Custom) repository (ask RoboDK for
access if the link does not open), which also holds written reviews of the second and third.

## FANUC CRX — closed-form IK, model read from RoboDK, full test suite

`Fanuc-CRX/` in Kinematics-Custom (Apache-2.0), also published as
[frfournier/robodk_crx_kinematics](https://github.com/frfournier/robodk_crx_kinematics).

- **Why it exists.** The CRX wrist is not spherical, so RoboDK's generic solver cannot
  enumerate its postures reliably. The library implements the geometric method of Abbes &
  Poisson (https://doi.org/10.3390/robotics13060091): the problem reduces to finding the zeros
  of one function of a single angle (sampled, then refined with Illinois regula falsi), each
  zero giving a posture; candidates are expanded with the ±π wrist variants and the dual
  branch, clamped to the limits, verified by forward kinematics, deduplicated and ranked by
  distance to `joints_approx`.
- **Model.** Read from `ptr_robot` — the CRX `*-Custom.robot` files shipped in `assets/` are
  the one case where RoboDK exposes the DH rows. The adapter (`src/crx_robodk_adapter.cpp`)
  validates 6 DOF and ±1 senses, converts the rows into Eigen isometries, and handles the FANUC
  J2/J3 coupling (`J3_internal = J3 − J2`) at the boundary so the solver works in decoupled
  radians and RoboDK sees coupled degrees.
- **Structure worth copying.** `include/crx_kinematics.h` (the C ABI), `crx_robodk_adapter`
  (everything that knows about `ptr_robot`), `crx_solver` (pure math, testable alone), a
  version macro checked across every file by a test.
- **Tests.** `tests/test_crx_kinematics.py` loads the DLL with ctypes and a synthetic table
  (the origin of this skill's harness); `tests/test_crx_robolink_kinematics.py` runs the same
  through a hidden RoboDK; fixtures come from FANUC RoboGuide and the paper's tables. Build is
  CMake + clang-cl (also qmake), with clang-format/clang-tidy gates.
- **Watch out.** qmake's `VERSION` makes the Windows file `crx_kinematics0.dll`, CMake makes
  `crx_kinematics.dll` — two names for one library.

## Kassow Robots — 7 axes, URDF + KDL, IK only

`Kassow/` in Kinematics-Custom (a submodule of RoboDK's Kassow repository; prototype).

- **Model.** RoboDK does not expose the DH rows of these robots, so the library ships URDF
  files next to the DLL, locates them through its own path, and builds a KDL chain for the
  robot whose name matches a table of five names.
- **Solver.** Only `SolveIK` is implemented: a damped-least-squares velocity controller
  integrated until the joint velocities vanish, seeded from `joints_approx`. `SolveFK` and
  `SolveFK_CAD` return -1.
- **What to learn from it.** Name dispatch and resources next to the library are the right
  pattern for a library robot.
- **What not to repeat** (from the review in `reviews/Kassow.md`): FK from RoboDK's model and
  IK from the URDF can disagree; one solution only, `joints_all` ignored; no joint-limit check;
  convergence judged on velocity, not on pose error; five of ten URDF files unreachable; the
  non-Windows path code does not compile; no tests; LGPL KDL linked statically without a
  notice.

## A portal machine — closed-form IK for a gantry, derived from the sample

A 6-axis portal (three linear axes, a three-axis wrist with a tilted fifth axis) written for
one customer's machine, reviewed in `reviews/DLR-5xi.md` of Kinematics-Custom; the code itself
is RoboDK-internal.

- **Model.** The machine geometry (TCP offset, portal origin, axis tilt, directions) is
  hardcoded; FK is the sample's DH chain from `ptr_robot`.
- **Solver.** Closed form: wrist centre from the TCP offset, linear axes from it, two wrist
  branches from the orientation; nearest branch chosen by the wrist joints only.
- **What not to repeat.** It copied the sample's FK and dropped the copy that protects the
  pose multiply from aliasing — FK is wrong for any motion of two or more joints; it kept the
  sample's `return -2`; the geometry is duplicated in three files; it links Qt for one matrix
  type and therefore depends on RoboDK's exact Qt build; it ships the pre-6.0.6 signatures
  as dead code. The harness catches the first two in seconds.

## The common thread

| | CRX | Kassow | Portal |
|---|---|---|---|
| Model source | `ptr_robot` (exposed for these models) | URDF next to the library | hardcoded |
| FK | own, from the same model as IK | RoboDK's | own (buggy copy of the sample) |
| IK | all postures, ranked, verified by FK | one, iterative | two wrist branches |
| `Joints2Config` | yes | no | no |
| Tests | offline + live + controller fixtures | none | none |

The CRX column is the one to aim for; the harness in this skill gets any library to the point
where the first row of that table can be checked in a minute.
