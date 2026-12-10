"""Round-trip check of a robot's kinematics inside a running RoboDK, with a custom library linked.

    py robodk_live_check.py --robot "Kassow Robots KR1018" --library kassow --compare-default
    py robodk_live_check.py --robot "Fanuc CRX-10iA"                      # test whatever is linked now
    py robodk_live_check.py --robot "Fanuc CRX-10iA" --unlink             # back to RoboDK's own kinematics

--library NAME (RoboDK 6.2.5 and later) links the library through the robot parameter
`KinematicsLibrary` — NAME is the file name in RoboDK's robotextensions folder without its
extension — and checks RoboDK confirms the link. Without --library the robot is tested as it is
(linked in the GUI, or saved with the link).

For every sample of joints inside the limits the script computes pose = SolveFK(q), asks
SolveIK_All(pose) and checks that (a) at least one solution comes back, (b) every solution maps
back onto the pose through SolveFK, and (c) one of them is the original q. It prints the
failures and a summary and exits non-zero if any sample failed.

--compare-default runs the same samples a second time with the library unlinked ("Default") and
reports how many samples get a different answer (number of solutions, or joint values). That is
the proof that the library is actually used: a library whose functions all return -1 shows 0
differences. The original link is restored afterwards.

Simulation only: this goes through the RoboDK API and never connects to a real robot.
"""

import argparse
import math
import random
import sys

try:
    from robodk import robolink
except ImportError:
    sys.exit("The robodk package is required: py -m pip install robodk")

KINEMATICS_LIBRARY_MIN_VERSION = (6, 2, 5)


def robodk_version(rdk):
    """(major, minor, patch) from a version string such as '6.2.5.27101'."""
    parts = []
    for token in rdk.Version().split(".")[:3]:
        digits = "".join(ch for ch in token if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def pose_error(p1, p2):
    """(mm, rad) between two robomath.Mat poses."""
    dp = math.sqrt(sum((p1[i, 3] - p2[i, 3]) ** 2 for i in range(3)))
    r = p1.rotationPose().inv() * p2.rotationPose()
    cos_angle = max(-1.0, min(1.0, (r[0, 0] + r[1, 1] + r[2, 2] - 1.0) / 2.0))
    return dp, math.acos(cos_angle)


def wrapped_close(a, b, tol_deg):
    return all(abs(((x - y) + 180.0) % 360.0 - 180.0) < tol_deg for x, y in zip(a, b))


def current_library(robot):
    """The linked library name, or 'Default' (RoboDK 6.2.5+): an empty value reads the parameter."""
    return str(robot.setParam("KinematicsLibrary", ""))


def link_library(robot, name):
    """Link `name` and verify RoboDK confirms it. Exits with a message on failure."""
    answer = str(robot.setParam("KinematicsLibrary", name))
    if answer != "OK":
        sys.exit(f"RoboDK did not link '{name}': {answer}. Is '{name}' (without extension) in "
                 f"RoboDK's robotextensions folder? The folder is read when RoboDK starts.")
    linked = current_library(robot)
    if linked != name:
        sys.exit(f"RoboDK answered OK but reports '{linked}' as the linked library, not '{name}'")
    print(f"Linked library: {linked}")


def sample_joints(robot, count, seed, margin):
    lower, upper, _ = robot.JointLimits()
    lower, upper = lower.tolist(), upper.tolist()
    n = len(lower)
    rng = random.Random(seed)
    return [[rng.uniform(lower[j] + margin * (upper[j] - lower[j]), upper[j] - margin * (upper[j] - lower[j]))
             for j in range(n)] for _ in range(count)]


def run_samples(robot, samples, tol_mm, tol_deg, verbose=True):
    """-> (failures, per-sample list of solutions as lists of joints)"""
    n = len(samples[0])
    tol_rad = math.radians(tol_deg)
    failures = 0
    results = []
    for k, q in enumerate(samples):
        pose = robot.SolveFK(q)
        solutions = robot.SolveIK_All(pose)
        sols = [solutions[:, i].tolist()[:n] for i in range(solutions.size(1))] if solutions.size(1) else []
        results.append(sols)
        if not sols:
            failures += 1
            if verbose:
                print(f"[{k}] no IK solution for joints {['%.2f' % v for v in q]}")
            continue
        found_original = False
        for s in sols:
            dp, da = pose_error(pose, robot.SolveFK(s))
            if dp > tol_mm or da > tol_rad:
                failures += 1
                if verbose:
                    print(f"[{k}] solution {['%.2f' % v for v in s]} maps {dp:.4g} mm / {math.degrees(da):.4g} deg away from the pose")
            if wrapped_close(s, q, tol_deg):
                found_original = True
        if not found_original:
            failures += 1
            if verbose:
                print(f"[{k}] original joints {['%.2f' % v for v in q]} are not among the {len(sols)} solutions")
    return failures, results


def count_differences(results_a, results_b, tol_deg):
    """Samples whose solution sets differ (count, or a solution of one without a match in the other)."""
    differing = 0
    for sols_a, sols_b in zip(results_a, results_b):
        if len(sols_a) != len(sols_b):
            differing += 1
            continue
        if any(not any(wrapped_close(a, b, tol_deg) for b in sols_b) for a in sols_a):
            differing += 1
    return differing


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--robot", default=None, help="robot item name (default: pick one in RoboDK)")
    parser.add_argument("--library", default=None, help="link this library first (file name without extension; RoboDK 6.2.5+)")
    parser.add_argument("--compare-default", action="store_true", help="also run with RoboDK's own kinematics and count the samples that differ")
    parser.add_argument("--unlink", action="store_true", help="return the robot to RoboDK's own kinematics and exit")
    parser.add_argument("--samples", type=int, default=100, help="number of random joint sets")
    parser.add_argument("--seed", type=int, default=1, help="random seed")
    parser.add_argument("--margin", type=float, default=0.1, help="fraction of the joint range kept away from the limits")
    parser.add_argument("--tol-mm", type=float, default=1e-3)
    parser.add_argument("--tol-deg", type=float, default=1e-3)
    args = parser.parse_args()

    rdk = robolink.Robolink()
    robot = rdk.Item(args.robot, robolink.ITEM_TYPE_ROBOT) if args.robot else rdk.ItemUserPick("Select a robot", robolink.ITEM_TYPE_ROBOT)
    if not robot.Valid():
        sys.exit(f"robot not found: {args.robot!r}")
    version = robodk_version(rdk)
    print(f"Robot: {robot.Name()}  (RoboDK {rdk.Version()})")

    uses_parameter = args.library is not None or args.compare_default or args.unlink
    if uses_parameter and version < KINEMATICS_LIBRARY_MIN_VERSION:
        sys.exit(f"The KinematicsLibrary parameter needs RoboDK 6.2.5 or later (this is {rdk.Version()}). "
                 "Link the library in the GUI (Parameters > Robot Kinematics > Options > Select Library) "
                 "and run without --library / --compare-default / --unlink.")

    if args.unlink:
        answer = robot.setParam("KinematicsLibrary", "Default")
        print(f"Unlink: {answer}; linked library now: {current_library(robot)}")
        return

    original = current_library(robot) if uses_parameter else None
    if args.library:
        link_library(robot, args.library)
    elif uses_parameter:
        print(f"Linked library: {original}")

    samples = sample_joints(robot, args.samples, args.seed, args.margin)
    exit_code = 0
    try:
        failures, results = run_samples(robot, samples, args.tol_mm, args.tol_deg)
        empty = sum(1 for r in results if not r)
        print(f"{args.samples} samples, {empty} without solution, {failures} failures")
        exit_code = 1 if failures else 0

        if args.compare_default:
            answer = robot.setParam("KinematicsLibrary", "Default")
            if str(answer) != "OK":
                sys.exit(f"could not unlink for the comparison: {answer}")
            default_failures, default_results = run_samples(robot, samples, args.tol_mm, args.tol_deg, verbose=False)
            differing = count_differences(results, default_results, args.tol_deg)
            print(f"Compared with RoboDK's own kinematics: {differing} of {args.samples} samples differ "
                  f"(RoboDK alone: {default_failures} failures)")
            if differing == 0:
                print("No difference: the library is not changing the result (functions returning -1, "
                      "or a model identical to RoboDK's).")
    finally:
        if original is not None and current_library(robot) != original:
            answer = str(robot.setParam("KinematicsLibrary", original))
            if answer == "OK":
                print(f"Restored link: {original}")
            else:
                # e.g. a .robot file saved with a name that is not in this RoboDK's robotextensions folder
                print(f"Could not restore the original link '{original}': {answer}; the robot stays linked to "
                      f"'{current_library(robot)}'")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
