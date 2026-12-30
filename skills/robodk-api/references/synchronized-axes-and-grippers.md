# Synchronized axes, gripper mechanisms, and a program that talks to a script

Three things the API can do that are easy to get wrong. Learned on a cell with a 6-axis arm hanging from a
3-axis gantry and a two-jaw gripper (2026-12, RoboDK 6.2.6). Add to it when you learn more.

## A robot synchronized with an external axis (`robot.setLink`)

`robot_base.setParent(gantry)` makes the arm ride the gantry. `robot.setLink(gantry)` goes further: the gantry
becomes the robot's external axes, and one target, one move or one program line drives both.

```python
robot_base = robot.Parent()
robot_base.setParent(gantry)          # the base snaps to the gantry's flange
robot_base.setPose(robomath.eye(4))
RDK.Update()                          # with RDK.Render(False), poses are stale until this: linking without it gave wrong kinematics
robot.setLink(gantry)
assert len(robot.Joints().list()) == 9          # 6 of the arm, then the gantry's 3
```

- **Give every joint, always.** `robot.Joints()` has the arm's joints first, then the external axes (mm for a
  linear axis). A `MoveJ` or `setJoints` with only 6 values sends the gantry to 0, 0, 0.
- **One joint speed for all of them.** `setSpeed(linear, joints, ...)`: the joint speed is in degrees per second
  for the arm and in mm per second for a linear external axis. Compute one value per move that keeps both under
  their limits: `speed = max(turn, travel) / max(turn / max_deg_s, travel / max_mm_s)`.
- **Kinematics work in the frame of the gantry's base.** `robot.SolveFK(joints9, tool=robot.PoseTool(),
  reference=robomath.eye(4))` gives the tool there. `robot.SolveIK_All(pose, tool=..., reference=robomath.eye(4))`
  with a pose in that frame looks for the arm's 6 joints with the gantry where it is. To choose the gantry's
  position yourself, compute where the arm's base will be with `gantry.SolveFK(gantry_joints)`.
- The speed set on the gantry item itself is not used once it is linked.

## A two-jaw gripper as a mechanism

```python
gripper = RDK.BuildMechanism(robolink.MAKE_ROBOT_GRIPPER, [rail, jaw_left, jaw_right],
                             [0.5], [home_gap], [open_gap], [1], [min_gap], [max_gap],
                             robomath.rotx(-math.pi / 2), robomath.eye(4), "Gripper Jaws")
gripper.Parent().setParent(robot)     # its base on the robot's flange
gripper.MoveJ([302.0], blocking=False)
```

- Both jaws move along the **Z of the base pose**, in opposite directions: turn that pose so its Z is the
  direction the jaws open in (here the flange's Y).
- A parameter of `0.5` makes the joint the room between the two jaws, in mm.
- Draw the three parts in the coordinates of the flange with the jaws at the home gap; delete the drawings
  after the mechanism is built.
- A gripper mechanism is a robot item of its own: it is not part of the tool, and an Add-in that works on
  "the tool" does not see its jaws.

## A program that waits for a script

`setDO` and `waitDI` in a simulated program read and write **station parameters**. A script can be the other
side of the conversation, for example as the controller of a gripper:

```python
program.setDO("GRIPPER", 1)           # in the program: ask the gripper to close ...
program.waitDI("GRIPPER_CLOSED", 1)   # ... and wait until it says it has

program.RunProgram()
while program.Busy():                 # in the script, while the program runs
    if int(float(RDK.getParam("GRIPPER") or 0)) == 1:
        close_the_jaws()
        RDK.setParam("GRIPPER_CLOSED", 1)      # the program goes on
```

Set both parameters to the gripper's real state before the program starts, or the first `waitDI` reads an old
value. Tested in one cell; the program stays a plain robot program that a controller could run.
