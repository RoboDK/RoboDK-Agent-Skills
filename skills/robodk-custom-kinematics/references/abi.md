# The custom kinematics interface

RoboDK loads every shared library it finds in its `robotextensions` folder at startup and looks
up four symbols by name. There is no header to include, no class to derive from, no registration
call and no version handshake: the contract is the four C signatures below and the layout of
the `ptr_robot` table. The names come from the official sample
(`samplekinematics.h` in the Plug-In-Interface repository), which is the reference.

```c
typedef double real_T;
typedef void   robot_T;     /* opaque: the robot parameters table */

int SolveFK      (const real_T *joints, real_T pose[16], const robot_T *ptr_robot);
int SolveFK_CAD  (const real_T *joints, real_T pose[16], real_T *joint_poses, int max_poses, const robot_T *ptr_robot);
int SolveIK      (const real_T pose[16], real_T *joints, real_T *joints_all, int max_solutions,
                  const real_T *joints_approx, const robot_T *ptr_robot);
int Joints2Config(const real_T *joints, real_T config[3], const robot_T *ptr_robot);
```

All four are `extern "C"` and exported (`__declspec(dllexport)` on Windows, default visibility
elsewhere). RoboDK resolves whichever of them exist; a missing `Joints2Config` is treated like
one returning -1.

## Conventions

| | |
|---|---|
| Joints | `double[nDOFs]`, degrees for revolute joints, millimetres for prismatic ones, in RoboDK's joint order (the values shown in the robot panel) |
| Pose | 16 doubles, **column-major** 4×4 homogeneous matrix: `[nx,ny,nz,0, ox,oy,oz,0, ax,ay,az,0, x,y,z,1]`. `pose[12], pose[13], pose[14]` is the position in mm. The flange with respect to the robot base; the active tool and reference frame are applied by RoboDK outside the library |
| `ptr_robot` angles | radians (DH rows, base and tool adaptors); limits in degrees or mm |
| Return codes | `1` valid · `0` no solution · `-1` use RoboDK's own calculation. `SolveIK` returns the number of solutions instead of 1 |

## The functions

### `SolveFK(joints, pose, ptr_robot)`

Flange pose for a set of joints. Return `0` when a joint is outside its limits (RoboDK then
treats the joints as unreachable), `1` with `pose` filled, `-1` to let RoboDK compute it.

### `SolveFK_CAD(joints, pose, joint_poses, max_poses, ptr_robot)`

Same as `SolveFK`, and also the pose of every link so RoboDK can place the 3D model:
`joint_poses` is `max_poses` consecutive poses of 16 doubles; index 0 is the base (the base
adaptor), index `i+1` the frame after joint `i`. RoboDK passes `max_poses ≥ nDOFs + 1`; check it
and return -1 if it is smaller rather than writing past the buffer. Called when the robot is
drawn, so less often than `SolveFK`.

### `SolveIK(pose, joints, joints_all, max_solutions, joints_approx, ptr_robot)`

Joints for a flange pose.

- `joints`: the chosen solution (`nDOFs` doubles), normally the one closest to `joints_approx`.
- `joints_all`: every candidate, packed as **12 doubles per solution** whatever `nDOFs` is
  (solution `s` starts at `joints_all + 12*s`). The chosen solution must be among them: RoboDK
  uses this list for `SolveIK_All`, configuration checks and program validation.
- `max_solutions`: the size of `joints_all` in solutions. Never write more.
- `joints_approx`: the current robot joints, the hint for choosing among postures and for the
  turn of each revolute joint (wrap your angles to the turn closest to it).
- Return the number of solutions written (≤ `max_solutions`), `0` if the pose is out of reach,
  `-1` to use RoboDK's iterative solver.

A robot with more than 12 joints cannot be served through `joints_all`; return -1.

### `Joints2Config(joints, config, ptr_robot)`

RoboDK's configuration flags for a set of joints: `config = [rear, lower_arm, flip]`, each `0.0`
or `1.0` (front/rear of the J1 axis, upper/lower arm, J5 sign for flip). Return `1` to use
them, `-1` for RoboDK's default rule (which assumes a conventional 6-axis arm). Available since
RoboDK 6.0.6.

## The `ptr_robot` table

An opaque, read-only array of doubles, **20 per row**. The rows below are the ones the official
sample and every library reviewed so far use; everything else is RoboDK-internal and may change.

| Row | Column | Content |
|---|---|---|
| 1 | 1 | number of degrees of freedom |
| 3 | 4 … 4+nDOFs | joint senses, `+1` or `-1` |
| 9 | 0 … 5 | base adaptor `[x, y, z, w, p, r]` (mm, rad): from the robot base to the first DH frame |
| 10 + j | 0 … 4 | DH (modified, Craig) row of joint j: `[alpha (rad), a (mm), theta (rad), d (mm), prismatic]` — **not provided for library robots** |
| 28 | 0 … 5 | tool adaptor `[x, y, z, w, p, r]` (mm, rad): from the last DH frame to the flange |
| 30 | 0 … nDOFs | lower joint limits (deg or mm) |
| 31 | 0 … nDOFs | upper joint limits (deg or mm) |
| 90 | 0 … 58 | robot name, one ASCII code per double, NUL-terminated, 59 characters at most (runs on into rows 91 and 92) |

The joint value fed to the DH row is `joints[j] * sense[j]`, added to `theta` (revolute, after
converting to radians) or to `d` (prismatic). The forward kinematics of the sample is
`base · T(J0) · … · T(Jn-1) · tool` with `T = Rx(alpha) · Tx(a) · Rz(theta) · Tz(d)` and
`XYZWPR = Txyz · Rx(w) · Ry(p) · Rz(r)`.

Accessors (the template has the same with named constants):

```cpp
static const double* at(const void* robot, int row, int col = 0) {
    return static_cast<const double*>(robot) + row * 20 + col;
}
int    ndof   (const void* r) { return static_cast<int>(at(r, 1, 1)[0]); }
const double* senses(const void* r) { return at(r, 3, 4); }
const double* base  (const void* r) { return at(r, 9); }
const double* dh    (const void* r, int j) { return at(r, 10 + j); }
const double* tool  (const void* r) { return at(r, 28); }
const double* lower (const void* r) { return at(r, 30); }
const double* upper (const void* r) { return at(r, 31); }
std::string   name  (const void* r) {
    const double* p = at(r, 90); std::string s;
    for (int i = 0; i < 59 && p[i] != 0.0; ++i) s.push_back(static_cast<char>(p[i]));
    return s;
}
```

## Versions

| RoboDK | Interface |
|---|---|
| ≤ 6.0.5 | `SolveFK_CAD(..., int *nposes, ...)`, `SolveIK(..., int *n_solutions, ...)`, no `Joints2Config` — a library built against those loads but is not called correctly |
| ≥ 6.0.6 | the signatures above, `Joints2Config` added |

There is no version query in the interface. Record the RoboDK version a library was validated
with in its README.

## Checking a built library

```powershell
dumpbin /EXPORTS customkinematics.dll          # Windows (VS developer prompt): the four names, undecorated
```
```bash
nm -D --defined-only libcustomkinematics.so | grep -E 'Solve|Joints2Config'   # Linux
nm -gU customkinematics.dylib | grep -E 'Solve|Joints2Config'                # macOS (names carry a leading underscore)
```

A C++ name mangled into the export list (`?SolveFK@@YAH...`) means the `extern "C"` block was
missed. Then run the harness: `py -m pytest assets/test_harness --library <file>`.
