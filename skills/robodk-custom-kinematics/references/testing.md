# Testing a custom kinematics library

Two layers: an offline harness that calls the library exactly as RoboDK does (fast, no RoboDK,
runs in CI), and a live check through the RoboDK API once the library is linked.

## 1. The offline harness (`assets/test_harness`)

```bash
py -m pytest assets/test_harness --library build/customkinematics.dll                     # Windows
python3 -m pytest assets/test_harness --library build/customkinematics.so --ndof 7 \
        --robot-name "Kassow Robots KR1018" --no-dh-check                                 # library with its own model
KINEMATICS_LIBRARY_PATH=... py -m pytest assets/test_harness                               # or through the environment
```

Needs `pytest` and `numpy` (`py -m pip install pytest numpy`).

`conftest.py` loads the library with ctypes, declares the four signatures, and builds a
`ptr_robot` table (96 rows × 20 doubles — the name occupies rows 90–92) the way RoboDK fills it:
DOF count, senses, limits, base/tool adaptors, a generic DH table, and the name. Options:

| Option | Meaning |
|---|---|
| `--library PATH` / `KINEMATICS_LIBRARY_PATH` | the library under test |
| `--ndof N` | joints of the synthetic robot (default 6) |
| `--robot-name NAME` | row 90: what a name-dispatching library sees |
| `--no-dh-check` | skip the comparison of `SolveFK` with the DH product — for a library that carries its own model, whose FK cannot match the generic table |
| `--dll-dir DIR` / `KINEMATICS_DLL_DIRS` | extra folders with DLLs the library depends on (Qt, KDL). Python ignores `PATH` for DLL resolution, so without it a Qt-dependent library fails to load with "Could not find module … (or one of its dependencies)" |

The reference math (`fk_reference`, `xyzwpr_to_matrix`, `dhm_to_matrix`) uses the sample's
conventions and matches the sample's `SolveFK` to 1e-9 on the synthetic table.

### What each test checks

| Test | Checks | Skipped when |
|---|---|---|
| `test_exports` | `SolveFK`, `SolveFK_CAD`, `SolveIK` exported; reports a missing `Joints2Config` | — |
| `test_fk_returns_valid_pose` | return 1 inside the limits, finite values, `[0 0 0 1]` last row, orthonormal rotation | FK returns -1 |
| `test_fk_matches_dh_model` | `SolveFK` equals the NumPy DH product of the same table (1e-9) | FK returns -1, or `--no-dh-check` |
| `test_fk_out_of_limits_returns_zero` | a joint 10° past either limit gives **0** — catches the sample's old `-2` | FK returns -1 |
| `test_fk_cad_consistent_with_fk` | same flange pose as `SolveFK`, `nDOFs + 1` finite link poses | FK or FK_CAD returns -1 |
| `test_fk_cad_refuses_small_buffer` | `max_poses = nDOFs` gives -1 or 0, never a write past the buffer | FK returns -1 |
| `test_ik_respects_max_solutions` | `0 ≤ n ≤ max_solutions` for 1, 2 and 8 | IK returns -1 |
| `test_ik_chosen_solution_is_in_joints_all` | `joints` appears among the `joints_all` rows | IK returns -1 or 0 |
| `test_ik_fk_roundtrip` | every solution of `IK(FK(q))` is inside the limits and maps back onto the pose (1e-3 mm, 1e-6 rad) | IK returns -1. **Fails on the official sample** (placeholder IK) — expected |
| `test_ik_stride_is_twelve_doubles` | the second solution starts at offset 12 and nothing is written between `nDOFs` and 12 in the first slot | fewer than 2 solutions |
| `test_joints2config` | return 1 with flags in {0, 1} | not exported, or returns -1 |

A function returning -1 skips its tests rather than failing them: a library that delegates to
RoboDK is correct, just not testable offline.

### Adapting the table to a real robot

The generic DH table proves the plumbing, not the robot. For a library that reads its model from
`ptr_robot` (a CRX-style mechanism), build the table from the real values — the FANUC CRX
library's `tests/conftest.py` in the Kinematics-Custom repository does this for the CRX-10iA
(DH rows, senses `[1, 1, -1, -1, -1, -1]`, limits, base `z = -245`). Pass them to `make_robot`
in a small `conftest.py` of your own or add a fixture next to `test_smoke.py`.

### Fixtures from the controller

The strongest test is a set of poses the controller agrees with: joint sets and the flange pose
the real controller (or its offline simulator — RoboGuide, RobotStudio, URSim, …) reports, plus
the configuration flags. The CRX library keeps them in a CSV (one row per joint solution,
columns `X Y Z W P R J1..J6 FB UD TB`), compiles it to JSON, and asserts FK matches the pose,
IK returns that joint set among its solutions, and `Joints2Config` returns the flags. Start
with: home, each joint at its limits, a few wrist-singular poses, and every posture of one
reachable pose.

## 2. Live check through the RoboDK API

```bash
py assets/test_harness/robodk_live_check.py --robot "Kassow Robots KR1018" --library kassow --compare-default
py assets/test_harness/robodk_live_check.py --robot "Fanuc CRX-10iA" --samples 200     # as linked now (GUI or saved)
py assets/test_harness/robodk_live_check.py --robot "Fanuc CRX-10iA" --unlink          # back to RoboDK's kinematics
```

With RoboDK running and the library in `robotextensions/`, the script:

1. `--library NAME` (RoboDK 6.2.5+): links it with `robot.setParam("KinematicsLibrary", NAME)`
   and stops with RoboDK's answer if it is not `OK` (`Library not found`: wrong name, extension
   included, or copied after RoboDK started), then reads the link back. On an older RoboDK it
   refuses `--library`, `--compare-default` and `--unlink` with a message instead of silently
   testing the wrong solver.
2. Samples joints inside the limits (`--samples`, `--seed`, `--margin`), runs `SolveFK` ➔
   `SolveIK_All` ➔ `SolveFK` and reports any solution that does not map back onto its pose
   (`--tol-mm`, `--tol-deg`), or a sample whose original joints are not among the solutions.
   Exit code 1 on any failure.
3. `--compare-default`: runs the same samples with `KinematicsLibrary = Default` and prints how
   many samples got a different answer (number of solutions, or a solution without a match).
   This is the proof that the library is in use — a library whose functions all return -1, or
   whose model equals RoboDK's, shows 0 differences. The original link is restored at the end.

Measured on RoboDK 6.2.5 (build 27101): the FANUC CRX-10iA-Custom model answers 8 solutions
with `crx_kinematics0` and 1 with `Default`; the official sample's placeholder IK answers 2
(wrong) solutions, so every sample fails — which is how you see that a link works; Kassow's
KR1018 answers 1 solution with `kassow`, and the link survives saving and reloading the station.

The CRX library goes one step further for its own tests: it starts a hidden RoboDK
(`Robolink(args=["/NOSPLASH", "/NOSHOW", "/NEWINSTANCE"])`), compares the freshly built DLL with
the copy in `robotextensions` by SHA-256 and copies it over before testing — which is why those
tests must run with no other RoboDK open. Use that pattern when the library's tests should
drive deployment; use the script above when they should not touch the installation.

## 3. Before shipping

- Offline harness green (except tests that are skipped by design), on every platform you ship.
- Fixtures from the controller for at least one robot of each family.
- Live check green on a station saved with the library linked.
- The robot name table in the README matches what the library compares against.
