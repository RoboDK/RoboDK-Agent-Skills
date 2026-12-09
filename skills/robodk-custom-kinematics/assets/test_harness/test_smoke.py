"""Smoke tests for a RoboDK custom kinematics library, run without RoboDK.

What each test expects, and when it is skipped rather than failed:

- exports:        SolveFK, SolveFK_CAD and SolveIK must exist; Joints2Config is optional.
- fk_*:           skipped when SolveFK returns -1 (the library leaves FK to RoboDK).
                  fk_matches_dh_model is also skipped with --no-dh-check (library with its own model).
- ik_*:           skipped when SolveIK returns -1. ik_fk_roundtrip FAILS for the official sample,
                  whose SolveIK is a placeholder returning fixed joints — that is expected.
- joints2config:  skipped when the export is missing or returns -1.
"""

import numpy as np
import pytest

from conftest import JOINTS_PER_SOLUTION, fk_reference, pose_distance, robot_limits, robot_ndof

POSITION_TOL_MM = 1e-3
ORIENTATION_TOL_RAD = 1e-6
DH_TOL = 1e-9


def _fk_or_skip(library, robot, joints):
    rc, pose = library.solve_fk(robot, joints)
    if rc == -1:
        pytest.skip("SolveFK returns -1: forward kinematics are left to RoboDK")
    return rc, pose


def test_exports(library):
    for name in ("SolveFK", "SolveFK_CAD", "SolveIK"):
        assert library.has(name), f"{name} is not exported"
    if not library.has("Joints2Config"):
        print("Joints2Config is not exported: RoboDK will compute the configuration flags itself")


def test_fk_returns_valid_pose(library, robot, sample_joints):
    for joints in sample_joints:
        rc, pose = _fk_or_skip(library, robot, joints)
        assert rc == 1, f"SolveFK returned {rc} for joints inside the limits {joints}"
        assert np.all(np.isfinite(pose)), f"non-finite values in the pose for {joints}"
        assert np.allclose(pose[3], [0, 0, 0, 1]), "last row of the pose must be [0, 0, 0, 1]"
        r = pose[:3, :3]
        assert np.allclose(r @ r.T, np.eye(3), atol=1e-9), "rotation part is not orthonormal"


def test_fk_matches_dh_model(library, robot, sample_joints, dh_check):
    if not dh_check:
        pytest.skip("--no-dh-check: the library carries its own model")
    for joints in sample_joints:
        rc, pose = _fk_or_skip(library, robot, joints)
        assert rc == 1
        expected = fk_reference(robot, joints)
        assert np.allclose(pose, expected, atol=DH_TOL), (
            f"SolveFK differs from the DH product of ptr_robot for {joints}\n"
            f"library:\n{pose}\nexpected:\n{expected}")


def test_fk_out_of_limits_returns_zero(library, robot):
    n = robot_ndof(robot)
    lower, upper = robot_limits(robot)
    _fk_or_skip(library, robot, [0.0] * n)
    for j in range(n):
        joints = [0.0] * n
        joints[j] = upper[j] + 10.0
        rc, _ = library.solve_fk(robot, joints)
        assert rc == 0, f"joint {j + 1} above its limit must return 0 (no solution), got {rc}"
        joints[j] = lower[j] - 10.0
        rc, _ = library.solve_fk(robot, joints)
        assert rc == 0, f"joint {j + 1} below its limit must return 0 (no solution), got {rc}"


def test_fk_cad_consistent_with_fk(library, robot, sample_joints):
    n = robot_ndof(robot)
    for joints in sample_joints:
        rc_fk, pose_fk = _fk_or_skip(library, robot, joints)
        rc, pose, links = library.solve_fk_cad(robot, joints)
        if rc == -1:
            pytest.skip("SolveFK_CAD returns -1: left to RoboDK")
        assert rc == rc_fk
        assert np.allclose(pose, pose_fk, atol=1e-9), "SolveFK_CAD flange pose differs from SolveFK"
        assert len(links) == n + 1
        for i, link in enumerate(links):
            assert np.all(np.isfinite(link)), f"link pose {i} has non-finite values"
            assert np.allclose(link[3], [0, 0, 0, 1])


def test_fk_cad_refuses_small_buffer(library, robot):
    n = robot_ndof(robot)
    rc, _, _ = library.solve_fk_cad(robot, [0.0] * n, max_poses=n)  # one short
    assert rc in (-1, 0), "SolveFK_CAD must not write past a buffer smaller than nDOFs + 1"


def _ik_or_skip(library, robot, pose, joints_approx, max_solutions):
    rc, chosen, solutions = library.solve_ik(robot, pose, joints_approx, max_solutions)
    if rc == -1:
        pytest.skip("SolveIK returns -1: inverse kinematics are left to RoboDK")
    return rc, chosen, solutions


def test_ik_respects_max_solutions(library, robot, sample_joints):
    joints = sample_joints[1]
    _, pose = _fk_or_skip(library, robot, joints)
    for max_solutions in (1, 2, 8):
        rc, _, solutions = _ik_or_skip(library, robot, pose, joints, max_solutions)
        assert 0 <= rc <= max_solutions, f"SolveIK returned {rc} with max_solutions={max_solutions}"
        assert len(solutions) == rc


def test_ik_chosen_solution_is_in_joints_all(library, robot, sample_joints):
    joints = sample_joints[1]
    _, pose = _fk_or_skip(library, robot, joints)
    rc, chosen, solutions = _ik_or_skip(library, robot, pose, joints, 8)
    if rc == 0:
        pytest.skip("no IK solution for this pose")
    assert any(np.allclose(chosen, s, atol=1e-9) for s in solutions), (
        "the solution written to `joints` must also appear in `joints_all`")


def test_ik_fk_roundtrip(library, robot, sample_joints):
    """IK(FK(q)) must contain a solution whose FK is the original pose. Fails for the official sample
    (placeholder IK) — expected until SolveIK is implemented."""
    n = robot_ndof(robot)
    lower, upper = robot_limits(robot)
    for joints in sample_joints:
        rc_fk, pose = _fk_or_skip(library, robot, joints)
        rc, chosen, solutions = _ik_or_skip(library, robot, pose, joints, 8)
        assert rc > 0, f"SolveIK found no solution for a reachable pose (joints {joints})"
        for s in [chosen] + solutions:
            assert len(s) == n
            for j in range(n):
                assert lower[j] - 1e-6 <= s[j] <= upper[j] + 1e-6, f"solution {s} violates the limits of joint {j + 1}"
            rc_s, pose_s = library.solve_fk(robot, s)
            assert rc_s == 1
            dp, da = pose_distance(pose, pose_s)
            assert dp < POSITION_TOL_MM and da < ORIENTATION_TOL_RAD, (
                f"FK of IK solution {s} is {dp:.4g} mm / {da:.3g} rad away from the target pose")


def test_ik_stride_is_twelve_doubles(library, robot, sample_joints):
    """RoboDK packs joints_all as 12 doubles per solution. A library using the DOF count as the
    stride corrupts the second solution; this test reads the raw buffer to catch it."""
    import ctypes

    from conftest import matrix_to_pose

    joints = sample_joints[1]
    _, pose = _fk_or_skip(library, robot, joints)
    n = robot_ndof(robot)
    raw_pose = matrix_to_pose(pose)
    out = (ctypes.c_double * JOINTS_PER_SOLUTION)()
    sentinel = 12345.0
    out_all = (ctypes.c_double * (JOINTS_PER_SOLUTION * 2))(*([sentinel] * (JOINTS_PER_SOLUTION * 2)))
    approx = (ctypes.c_double * n)(*joints)
    rc = library._ik(raw_pose, out, out_all, 2, approx, ctypes.byref(robot))
    if rc == -1:
        pytest.skip("SolveIK returns -1")
    if rc < 2:
        pytest.skip("fewer than two solutions, stride cannot be checked")
    second = list(out_all[JOINTS_PER_SOLUTION:JOINTS_PER_SOLUTION + n])
    assert not all(v == sentinel for v in second), "second solution was not written at offset 12"
    if n < JOINTS_PER_SOLUTION:
        gap = list(out_all[n:JOINTS_PER_SOLUTION])
        assert all(v == sentinel for v in gap), "the library wrote beyond its joints inside the first slot"


def test_joints2config(library, robot, sample_joints):
    if not library.has("Joints2Config"):
        pytest.skip("Joints2Config is not exported")
    for joints in sample_joints:
        rc, config = library.joints2config(robot, joints)
        if rc == -1:
            pytest.skip("Joints2Config returns -1: RoboDK computes the flags")
        assert rc == 1
        assert all(c in (0.0, 1.0) for c in config), f"configuration flags must be 0 or 1, got {config}"
