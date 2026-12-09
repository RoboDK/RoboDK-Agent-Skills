"""Round-trip check of a robot's kinematics inside a running RoboDK.

Use it after linking a custom kinematics library to a robot (Parameters > Robot Kinematics >
Options > Select Library) to see whether what RoboDK now computes is self-consistent:

    py robodk_live_check.py --robot "Fanuc CRX-10iA" --samples 200

For every sample of joints inside the limits it computes pose = SolveFK(q), asks SolveIK_All(pose)
and checks that (a) at least one solution comes back, (b) every solution maps back onto the pose
through SolveFK, and (c) one of them is the original q. It prints the failures and a summary and
exits non-zero if any sample failed.

This runs through the RoboDK API (simulation only). It does not know whether RoboDK used your
library or its own solver for a given call — a library whose functions return -1 is transparent.
To see that the library is active, build it with its debug macro once, or make its answer differ
from RoboDK's in a way you can recognise (a different number of solutions, for example).
"""

import argparse
import math
import sys

try:
    from robodk import robolink, robomath
except ImportError:
    sys.exit("The robodk package is required: py -m pip install robodk")


def pose_error(p1, p2):
    """(mm, rad) between two robomath.Mat poses."""
    dp = math.sqrt(sum((p1[i, 3] - p2[i, 3]) ** 2 for i in range(3)))
    r = p1.rotationPose().inv() * p2.rotationPose()
    cos_angle = max(-1.0, min(1.0, (r[0, 0] + r[1, 1] + r[2, 2] - 1.0) / 2.0))
    return dp, math.acos(cos_angle)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--robot", default=None, help="robot item name (default: the first robot of the station)")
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
    print(f"Robot: {robot.Name()}  (RoboDK {rdk.Version()})")

    lower, upper, _ = robot.JointLimits()
    lower, upper = lower.tolist(), upper.tolist()
    n = len(lower)
    import random
    rng = random.Random(args.seed)
    tol_rad = math.radians(args.tol_deg)

    failures = 0
    no_solution = 0
    for k in range(args.samples):
        q = [rng.uniform(lower[j] + args.margin * (upper[j] - lower[j]), upper[j] - args.margin * (upper[j] - lower[j])) for j in range(n)]
        pose = robot.SolveFK(q)
        solutions = robot.SolveIK_All(pose)
        if solutions.size(1) == 0:
            no_solution += 1
            failures += 1
            print(f"[{k}] no IK solution for joints {['%.2f' % v for v in q]}")
            continue
        sols = [solutions[:, i].tolist()[:n] for i in range(solutions.size(1))]
        found_original = False
        for s in sols:
            dp, da = pose_error(pose, robot.SolveFK(s))
            if dp > args.tol_mm or da > tol_rad:
                failures += 1
                print(f"[{k}] solution {['%.2f' % v for v in s]} maps {dp:.4g} mm / {math.degrees(da):.4g} deg away from the pose")
            if all(abs(((s[j] - q[j]) + 180.0) % 360.0 - 180.0) < args.tol_deg for j in range(n)):
                found_original = True
        if not found_original:
            failures += 1
            print(f"[{k}] original joints {['%.2f' % v for v in q]} are not among the {len(sols)} solutions")

    print(f"{args.samples} samples, {no_solution} without solution, {failures} failures")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
