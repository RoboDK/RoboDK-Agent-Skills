"""pytest fixtures to exercise a RoboDK custom kinematics library without RoboDK.

The library is loaded with ctypes and called exactly as RoboDK calls it, with a synthetic
``ptr_robot`` table built here. Point the harness at a library with

    KINEMATICS_LIBRARY_PATH=path/to/library.dll py -m pytest <this folder>
    py -m pytest <this folder> --library path/to/library.dll --ndof 6 --robot-name "Fanuc CRX-10iA"

Options (all optional):
    --library PATH        the library to test (or env KINEMATICS_LIBRARY_PATH)
    --ndof N              number of joints of the synthetic robot (default 6)
    --robot-name NAME     the name written in row 90 of ptr_robot (what the library dispatches on)
    --no-dh-check         do not compare SolveFK with the DH product of the synthetic table; use it for a
                          library that carries its own model (its FK will not match a generic DH table)
    --dll-dir DIR         extra folder(s) with DLLs the library depends on (Qt, KDL, ...); repeatable.
                          Or env KINEMATICS_DLL_DIRS, os.pathsep-separated. Python ignores PATH for
                          DLL resolution since 3.8, so a dependent DLL elsewhere fails with
                          "Could not find module ... (or one of its dependencies)".

Resources a library loads relative to itself (URDF files, parameters) must already be next to it:
the harness never copies anything.
"""

import ctypes
import math
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROBOT_ROWS = 96  # row 90 holds the name, so the table must have more than 90 rows
ROBOT_STRIDE = 20

# Rows and columns of ptr_robot read by the official sample and by every library reviewed so far
ROW_DOF, COL_DOF = 1, 1
ROW_SENSES, COL_SENSES = 3, 4
ROW_BASE = 9
ROW_DH_FIRST = 10
ROW_TOOL = 28
ROW_LIM_LOWER = 30
ROW_LIM_UPPER = 31
ROW_NAME = 90
NAME_MAX_CHARS = 59

JOINTS_PER_SOLUTION = 12  # stride of joints_all, whatever the number of joints


class RobotT(ctypes.Structure):
    _fields_ = [("data", (ctypes.c_double * ROBOT_STRIDE) * ROBOT_ROWS)]


def pytest_addoption(parser):
    parser.addoption("--library", default=None, help="library to test (or env KINEMATICS_LIBRARY_PATH)")
    parser.addoption("--ndof", type=int, default=6, help="joints of the synthetic robot")
    parser.addoption("--robot-name", default="Custom kinematics test robot", help="row 90 of ptr_robot")
    parser.addoption("--no-dh-check", action="store_true", help="skip the SolveFK vs DH product comparison")
    parser.addoption("--dll-dir", action="append", default=[], help="extra folder with dependent DLLs (repeatable)")


# --------------------------------------------------------------------------------------------
# Synthetic robot
# --------------------------------------------------------------------------------------------


def generic_dh_rows(ndof):
    """A plausible serial arm: alternating +-90 deg twists, a few link lengths. Rows are
    [alpha (rad), a (mm), theta (rad), d (mm), prismatic flag] as in ptr_robot."""
    rows = []
    for j in range(ndof):
        alpha = -math.pi / 2 if j % 2 == 0 else math.pi / 2
        a = 100.0 if j % 2 else 0.0
        d = 300.0 if j == 0 else (250.0 if j % 2 == 0 else 0.0)
        rows.append([alpha, a, 0.0, d, 0.0])
    return rows


def make_robot(ndof=6, name="Custom kinematics test robot", senses=None, lower=None, upper=None,
               base_xyzwpr=(0, 0, 0, 0, 0, 0), tool_xyzwpr=(0, 0, 0, 0, 0, 0), dh_rows=None):
    """Build a ptr_robot table the way RoboDK fills it (units: mm, deg for limits, rad in DH/base/tool)."""
    robot = RobotT()
    robot.data[ROW_DOF][COL_DOF] = float(ndof)
    senses = senses or [1.0] * ndof
    lower = lower or [-170.0] * ndof
    upper = upper or [170.0] * ndof
    dh_rows = dh_rows or generic_dh_rows(ndof)
    for j in range(ndof):
        robot.data[ROW_SENSES][COL_SENSES + j] = float(senses[j])
        robot.data[ROW_LIM_LOWER][j] = float(lower[j])
        robot.data[ROW_LIM_UPPER][j] = float(upper[j])
        for k, v in enumerate(dh_rows[j]):
            robot.data[ROW_DH_FIRST + j][k] = float(v)
    for k, v in enumerate(base_xyzwpr):
        robot.data[ROW_BASE][k] = float(v)
    for k, v in enumerate(tool_xyzwpr):
        robot.data[ROW_TOOL][k] = float(v)
    # The name is a flat run of 59 doubles starting at row 90, i.e. it spills over into rows 91 and 92
    encoded = name.encode("ascii", "replace")[:NAME_MAX_CHARS]
    for k, ch in enumerate(encoded):
        flat = ROW_NAME * ROBOT_STRIDE + k
        robot.data[flat // ROBOT_STRIDE][flat % ROBOT_STRIDE] = float(ch)
    return robot


def robot_ndof(robot):
    return int(robot.data[ROW_DOF][COL_DOF])


def robot_limits(robot):
    n = robot_ndof(robot)
    return ([robot.data[ROW_LIM_LOWER][j] for j in range(n)], [robot.data[ROW_LIM_UPPER][j] for j in range(n)])


# --------------------------------------------------------------------------------------------
# Reference math (same conventions as the official sample: column-major poses, mm and rad)
# --------------------------------------------------------------------------------------------


def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], dtype=float)


def _ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], dtype=float)


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=float)


def _transl(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def xyzwpr_to_matrix(xyzwpr):
    """RoboDK XYZWPR: translation, then Rx(w) * Ry(p) * Rz(r). Angles in rad here (as in ptr_robot)."""
    x, y, z, w, p, r = xyzwpr
    return _transl(x, y, z) @ _rx(w) @ _ry(p) @ _rz(r)


def dhm_to_matrix(alpha, a, theta, d):
    """Modified DH (Craig): Rx(alpha) * Tx(a) * Rz(theta) * Tz(d)."""
    return _rx(alpha) @ _transl(a, 0, 0) @ _rz(theta) @ _transl(0, 0, d)


def fk_reference(robot, joints):
    """Forward kinematics from the ptr_robot table: base * J0 * ... * Jn-1 * tool (4x4 numpy)."""
    n = robot_ndof(robot)
    pose = xyzwpr_to_matrix(list(robot.data[ROW_BASE])[:6])
    for j in range(n):
        alpha, a, theta, d, prismatic = list(robot.data[ROW_DH_FIRST + j])[:5]
        q = joints[j] * robot.data[ROW_SENSES][COL_SENSES + j]
        if prismatic == 0.0:
            pose = pose @ dhm_to_matrix(alpha, a, theta + math.radians(q), d)
        else:
            pose = pose @ dhm_to_matrix(alpha, a, theta, d + q)
    return pose @ xyzwpr_to_matrix(list(robot.data[ROW_TOOL])[:6])


def pose_to_matrix(pose16):
    """16 doubles, column-major -> 4x4 numpy."""
    return np.array(pose16, dtype=float).reshape(4, 4).T


def matrix_to_pose(m):
    """4x4 numpy -> ctypes array of 16 doubles, column-major."""
    return (ctypes.c_double * 16)(*m.T.reshape(16))


def pose_distance(m1, m2):
    """(position error in mm, orientation error in rad) between two 4x4 matrices."""
    dp = float(np.linalg.norm(m1[:3, 3] - m2[:3, 3]))
    r = m1[:3, :3].T @ m2[:3, :3]
    cos_angle = max(-1.0, min(1.0, (np.trace(r) - 1.0) / 2.0))
    return dp, float(math.acos(cos_angle))


# --------------------------------------------------------------------------------------------
# Library wrapper
# --------------------------------------------------------------------------------------------


class KinematicsLibrary:
    """The four exports with ctypes signatures, plus convenience calls."""

    def __init__(self, path, dll_dirs=()):
        self.path = Path(path)
        self._dll_handles = []
        for folder in [self.path.parent, *dll_dirs]:  # dependent DLLs next to the library, or given (Windows)
            try:
                self._dll_handles.append(os.add_dll_directory(str(Path(folder).resolve())))
            except (AttributeError, OSError):
                pass
        self.lib = ctypes.CDLL(str(self.path))
        real_ptr = ctypes.POINTER(ctypes.c_double)
        robot_ptr = ctypes.POINTER(RobotT)
        self._fk = self._bind("SolveFK", [real_ptr, real_ptr, robot_ptr])
        self._fk_cad = self._bind("SolveFK_CAD", [real_ptr, real_ptr, real_ptr, ctypes.c_int, robot_ptr])
        self._ik = self._bind("SolveIK", [real_ptr, real_ptr, real_ptr, ctypes.c_int, real_ptr, robot_ptr])
        self._config = self._bind("Joints2Config", [real_ptr, real_ptr, robot_ptr])

    def _bind(self, name, argtypes):
        try:
            fn = getattr(self.lib, name)
        except AttributeError:
            return None
        fn.argtypes = argtypes
        fn.restype = ctypes.c_int
        return fn

    def has(self, name):
        return getattr(self, {"SolveFK": "_fk", "SolveFK_CAD": "_fk_cad", "SolveIK": "_ik",
                              "Joints2Config": "_config"}[name]) is not None

    def solve_fk(self, robot, joints):
        """-> (return code, 4x4 matrix)"""
        n = robot_ndof(robot)
        q = (ctypes.c_double * n)(*joints)
        pose = (ctypes.c_double * 16)()
        rc = self._fk(q, pose, ctypes.byref(robot))
        return rc, pose_to_matrix(pose)

    def solve_fk_cad(self, robot, joints, max_poses=None):
        """-> (return code, 4x4 flange matrix, list of 4x4 link matrices)"""
        n = robot_ndof(robot)
        max_poses = max_poses or n + 1
        q = (ctypes.c_double * n)(*joints)
        pose = (ctypes.c_double * 16)()
        link_poses = (ctypes.c_double * (16 * max_poses))()
        rc = self._fk_cad(q, pose, link_poses, max_poses, ctypes.byref(robot))
        links = [pose_to_matrix(link_poses[16 * i:16 * (i + 1)]) for i in range(max_poses)]
        return rc, pose_to_matrix(pose), links

    def solve_ik(self, robot, matrix, joints_approx=None, max_solutions=8):
        """-> (return code, chosen solution, list of all solutions) — joints in deg/mm"""
        n = robot_ndof(robot)
        pose = matrix_to_pose(matrix)
        joints = (ctypes.c_double * JOINTS_PER_SOLUTION)()
        joints_all = (ctypes.c_double * (JOINTS_PER_SOLUTION * max_solutions))()
        approx = (ctypes.c_double * n)(*(joints_approx or [0.0] * n))
        rc = self._ik(pose, joints, joints_all, max_solutions, approx, ctypes.byref(robot))
        chosen = list(joints[:n])
        solutions = [list(joints_all[JOINTS_PER_SOLUTION * i:JOINTS_PER_SOLUTION * i + n]) for i in range(max(rc, 0))]
        return rc, chosen, solutions

    def joints2config(self, robot, joints):
        """-> (return code, [rear, lower_arm, flip])"""
        n = robot_ndof(robot)
        q = (ctypes.c_double * n)(*joints)
        config = (ctypes.c_double * 3)()
        rc = self._config(q, config, ctypes.byref(robot))
        return rc, list(config)


# --------------------------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------------------------


def _library_path(config):
    path = config.getoption("--library") or os.environ.get("KINEMATICS_LIBRARY_PATH")
    return Path(path).expanduser().resolve() if path else None


@pytest.fixture(scope="session")
def library(request):
    path = _library_path(request.config)
    if path is None:
        pytest.skip("no library given: use --library PATH or KINEMATICS_LIBRARY_PATH")
    if not path.exists():
        pytest.skip(f"library not found: {path}")
    dll_dirs = list(request.config.getoption("--dll-dir"))
    dll_dirs += [d for d in os.environ.get("KINEMATICS_DLL_DIRS", "").split(os.pathsep) if d]
    return KinematicsLibrary(path, dll_dirs)


@pytest.fixture(scope="session")
def robot(request):
    return make_robot(ndof=request.config.getoption("--ndof"), name=request.config.getoption("--robot-name"))


@pytest.fixture(scope="session")
def dh_check(request):
    return not request.config.getoption("--no-dh-check")


@pytest.fixture(scope="session")
def sample_joints(robot):
    """A few joint sets inside the limits, deterministic."""
    n = robot_ndof(robot)
    lower, upper = robot_limits(robot)
    rng = np.random.default_rng(12345)
    sets = [[0.0] * n, [10.0 * (j + 1) for j in range(n)]]
    for _ in range(6):
        sets.append([float(rng.uniform(lower[j] * 0.8, upper[j] * 0.8)) for j in range(n)])
    return sets
