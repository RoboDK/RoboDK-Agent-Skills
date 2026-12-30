# Animation Add-in: animated models and operators through the API

The Animation Add-in brings animated 3D models into a station: a human operator that walks,
carries a box or sits down, or any rigged model exported from Blender or similar software. It is
a plug-in, so the API reaches it through `PluginCommand`:

```python
answer = RDK.PluginCommand("Animation Plugin", "<command>", "<model>|<argument>|<argument>")
```

`"Animation Plugin"` is the name the Add-in answers to, whatever its file is called. Arguments are
separated by the pipe character. Command, model, animation and motion type names are not case
sensitive. Every command answers with a string: `OK...` or `LIST: ...` when it worked,
`ERROR: ...` when it did not, and an **empty string when the Add-in is not loaded**. Check the
answer of every call.

Verified with RoboDK 6.2.5 on macOS. `AddHuman`, `Load`, `Save`, `SetMotion` and `GetMotion` are
newer than the other commands: an Add-in that does not have them answers
`ERROR: Unknown command`. User documentation:
[Animation Add-in](https://robodk.com/doc/en/Addin-Animation.html); the Python example the
commands come from:
[Animation.py](https://github.com/RoboDK/RoboDK-API/blob/master/Python/Examples/Macros/Animation.py).

## Is the Add-in there?

```python
ADDIN = "Animation Plugin"
if not RDK.PluginCommand(ADDIN, "List", "no such model"):   # loaded: "ERROR: Model not found"
    RDK.PluginLoad("PluginAnimation")                         # or the full file of the library
if not RDK.PluginCommand(ADDIN, "List", "no such model"):
    raise SystemExit("Enable the Animation Add-in: Tools - Add-ins")
```

A RoboDK started for a script (`ROBODK_AI=noui` or `snapshot`, see `headless-testing.md`) may not
load the Add-ins the user has enabled, so load it as above. The Add-in works without a window:
the automatic animations below run under `ROBODK_AI=noui` too.

## What a model is

A model is a **robot item**: a mechanism with **4 joints, X, Y and Z in mm and the rotation about
Z in degrees**, under its own base frame. Its joints are its position in that frame, so with the
base frame at the station origin, joints `[1000, 500, 0, 90]` put the model at X 1000, Y 500,
turned 90 degrees. The human model faces +X at 0 degrees.

So everything that works on a robot works on a model: `setJoints`, `MoveJ`, `MoveL`, joint
targets, programs, tools, `setSpeed`, `Busy()`. That is how a model moves through a station:
**an animation moves the body in place, a target or a program moves the model**. Do not move a
model by calling `setPose` in a loop from a script: the result depends on the computer's speed,
is not saved as a program and does not follow the simulation speed.

- **Walk with `MoveL`, turn with `MoveJ`.** A `MoveL` to joints `[x, y, z, angle]` walks in a
  straight line at the linear speed; a `MoveJ` that only changes the last joint turns on the spot
  at the joint speed. Turn towards the destination first, or the model walks sideways.
- **Joint limits** are -10000 to 10000 for every joint when a model is created. Widen them with
  `setJointLimits` for a larger station, or for more than 27 turns.
- **Carrying an object**: attach it to a tool of the model with Attach and Detach, as with a
  gripper. A human added with `AddHuman` (or **Utilities - Add Human Model**) comes with one: the
  tool **Hands**, half way between its palms (300 mm in front of the model, 975 mm above the
  floor), with its frame shown, and set as the human's active tool. The frame the human stands
  on ("Human Base") and the axes of the human's flange are hidden. Look the tool up; do not add
  a second one. A human made by an older version of the Add-in, or a model loaded from a file,
  has no tool: add it with `human.AddTool(transl(300, 0, 975), "Hands")`. A box held in both
  hands has its bottom about 870 mm above the floor; tables at that height avoid a bending
  animation.

## Commands

| Command | Value | Answer and meaning |
|---|---|---|
| `AddHuman` | (empty) | Adds the human model of the Add-in, as **Utilities - Add Human Model** does. `OK: Human` (the name of the new item). |
| `Load` | `<file>\|<name, optional>` | Imports an animated model from a file (GLB, glTF, FBX, Collada...) with all its components. `OK: <item name>`, `ERROR: File not found`, `ERROR: Unable to load the model`. Alias: `Import`. |
| `Save` | `<model>\|<file>` | Exports the model as binary glTF (`.glb`, added when the file has no extension) with meshes, textures, bones and animations. `OK: <full file name>`. The Model Transformation set in RoboDK is not written. Alias: `Export`. |
| `List` | `<model>` | `LIST: Getting sit\|Getting up\|Idle\|...`: the animations of the model. |
| `Play` | `<model>\|<animation name or index>` | `OK: Playing '<animation>'`. The index is the position in `List`, from 0. |
| `Stop` | `<model>` | `OK`. |
| `SetMotion` | `<model>\|Auto\|On` or `Off` | Automatic mode: the model chooses its animation from what it is doing. `OK: Auto On`. `Automatic` is accepted for `Auto` in newer versions. |
| `SetMotion` | `<model>\|<motion type>\|<animation>\|<speed, optional>` | Sets the animation of a motion type by name or index. `OK: Walk 'Walking..' at 1535 mm/s`, `OK: Stand 'Idle'`. `None` as the animation goes back to the one found by its name. |
| `GetMotion` | `<model>` | `OK: ` followed by a JSON object: the animation of every motion type, their speeds, `Auto`, and what the model is doing now (`Animation`, `Moving`, `Running`, `Loaded`, `Speed`). |
| `GetDuration`, `GetTicksPerSecond` | `<model>\|<animation>` | `OK: Duration '5000'`, `OK: Ticks Per Second '2000'`. An animation lasts duration / ticks per second seconds. |
| `SetDuration`, `SetTicksPerSecond` | `<model>\|<animation>\|<value>` | Changes them: twice the ticks per second plays twice as fast. |

Errors worth recognising: `ERROR: Model not found` (no animated model with that name),
`ERROR: Animation index/name not found`, `ERROR: Unknown role` (motion type),
`ERROR: Incorrect value, use On or Off`, `ERROR: Incorrect speed value`.

## Automatic animations

In automatic mode the Add-in watches the model's mechanism and plays the animation of what it is
doing. A model is in automatic mode when it is added, and the setting is saved with the station.

| Motion type | Played when the model | Human model |
|---|---|---|
| `Stand` | stands still | `Idle` |
| `Walk` | moves | `Walking..` at 1535 mm/s |
| `Run` | moves faster than half way between its walking and running speeds, with no load | `Running` at 3000 mm/s |
| `StandLoad` | stands still with an object attached to one of its tools | `Holding box` |
| `WalkLoad` | moves with an object attached | `Walking with box` at 1490 mm/s |

Newer versions also accept the names of the model's context menu: `Standing`, `Walking`,
`Running`, `Standing with Load`, `Walking with Load`.

- **The speed of a motion type is the speed of the model at which its animation plays at its own
  rate**, in mm/s: the speed of the feet while they are on the ground. A model that moves slower
  or faster steps slower or faster in proportion, so the feet do not slide. Program the walks at
  that speed for the most natural result. Without a speed the Add-in assumes 1200 mm/s to walk
  and 3000 mm/s to run.
- **Without `SetMotion`, each motion type takes the animation whose name suits it** (a name with
  "idle" or "stand", "walk", "run", "hold" or "carry", "walk" and "box" or "load"). `AddHuman`
  assigns the five animations and their speeds; a model added with `Load` has only the
  animations found by name, at the default speeds: set its speeds with `SetMotion`.
- **`Play` on a model in automatic mode** plays until the model next changes what it is doing
  (starts or stops moving, takes or leaves a load). Turn automatic mode off to keep full control.
- **Loaded** means that one of the model's tools has an object attached, which is what an Attach
  instruction or `setParentStatic(tool)` does.

```python
import json
for motion in ("Stand|Idle", "Walk|Walking..|1535", "Run|Running|3000",
               "StandLoad|Holding box", "WalkLoad|Walking with box|1490"):
    answer = RDK.PluginCommand(ADDIN, "SetMotion", "Human|" + motion)
    assert answer.startswith("OK"), answer
RDK.PluginCommand(ADDIN, "SetMotion", "Human|Auto|On")

human = RDK.Item("Human", robolink.ITEM_TYPE_ROBOT)
human.setSpeed(1535, 240, 2500, 900)                 # mm/s, deg/s, mm/s2, deg/s2
x, y, z, angle = human.Joints().list()
human.MoveL([x + 2000, y, z, angle])                 # walks 2 m: "Walking.." plays, then "Idle"
state = json.loads(RDK.PluginCommand(ADDIN, "GetMotion", "Human")[4:])
print(state["Animation"], state["Auto"], state["Walk"], state["WalkSpeed"])
```

## Animation speed and simulation speed

Animations play at the simulation speed: with RoboDK's default ratio of 5, an animation plays 5
times faster than real time, like the robots beside it. `RDK.setSimulationSpeed(1)` shows
everything in real time. The user can change this in **Utilities - Animation Time** (Always Real
Time, Simulation Time, Simulation Speed). A walking animation in automatic mode follows the
distance the model covers instead, so it stays in step at any speed.

## Importing and exporting models

`Load` takes a model from a file, with the size and orientation it has in the file (a glTF file
is in meters; **Model Transformation** in the model's context menu changes them). `Save` writes
a model back as `.glb`, which is how to pass a model to Blender to edit its animations, or to
copy the human model:

```python
answer = RDK.PluginCommand(ADDIN, "Save", "Human|/full/folder/Human.glb")      # "OK: /full/folder/Human.glb"
answer = RDK.PluginCommand(ADDIN, "Load", "/full/folder/Human.glb|Operator 2")  # "OK: Operator 2"
operator = RDK.Item(answer[len("OK: "):], robolink.ITEM_TYPE_ROBOT)
```

Use full file names: a relative one is resolved against RoboDK's working folder, not the
script's. A model is saved inside the station (`.rdk`), so a station with models opens on any
computer with the Add-in enabled.

## A complete operator in a few lines

An operator that takes a box from one table to another, with no script in the station: targets
and a program move the model, Attach and Detach carry the box, and the Add-in chooses the
animations.

```python
from robodk.robomath import transl
answer = RDK.PluginCommand(ADDIN, "AddHuman", "")              # "OK: Human"
human = RDK.Item(answer[4:], robolink.ITEM_TYPE_ROBOT)
base = human.Parent()                                           # "Human Base"
hands = next((t for t in human.Childs() if t.Type() == robolink.ITEM_TYPE_TOOL), None)
if hands is None:                                               # a human from an older Add-in
    hands = human.AddTool(transl(300, 0, 975), "Hands")         # half way between the palms
    human.setPoseTool(hands)

def target(name, joints):
    item = RDK.AddTarget(name, base, human)
    item.setAsJointTarget()
    item.setJoints(joints)
    return item

at_a = target("At Table A", [0, 0, 0, 180])                     # facing -X, the box 310 mm in front
face_b = target("Facing Table B", [0, 0, 0, 0])
at_b = target("At Table B", [3000, 0, 0, 0])

prog = RDK.AddProgram("Carry Box", human)
prog.setSpeed(1490, 240, 2500, 900)                             # the speed of "Walking with box"
prog.MoveJ(at_a)
prog.setParam("Add", {"Type": 7, "Name": "Attach to Hands", "Behavior": 0, "ToolPtr": str(hands.item),
                      "FramePtr": "0", "ObjectList": "", "ParentList": "", "PoseList": "",
                      "AttachDistance": 300, "AttachStrategy": 0})   # the closest object within 300 mm
prog.Pause(1000)                                                # "Holding box"
prog.MoveJ(face_b)                                              # turns
prog.MoveL(at_b)                                                # "Walking with box"
prog.setParam("Add", {"Type": 7, "Name": "Detach", "Behavior": 1, "ToolPtr": str(hands.item),
                      "FramePtr": str(place_frame.item), "ObjectList": "", "ParentList": "",
                      "PoseList": "", "AttachDistance": 200, "AttachStrategy": 0})   # back to "Idle"
```

`place_frame` is a frame on the second table; the box stays where the hands leave it and becomes
its child. `prog.setParam("Add", {...})` with `"Type": 7` adds a simulation event instruction
(the same one **Program - Simulation Event Instruction** adds); it is the way to add Attach and
Detach from the API.

## Pitfalls

- **An empty answer is not an error message**: the Add-in is not loaded, or the plug-in name is
  wrong. `"Animation Plugin"` is the name, not the file name.
- **`"Walking.."` has two dots.** Animation names must be the ones `List` returns; read them
  from it instead of typing them.
- **Moving a model with a script instead of targets.** The model then ignores the simulation
  speed, and nothing can be replayed from the station. Create targets and a program.
- **Reading the speed of an animation as a setting of how fast the model moves.** The model moves
  at the speed of its program (`setSpeed`); the speed given to `SetMotion` only says how fast the
  model has to move for the animation's feet not to slide.
- **A model walks sideways or backwards** when it is not turned towards its destination first:
  add a `MoveJ` that only changes the fourth joint.
- **Judging an animation at simulation ratio 5.** It looks rushed because it is 5 times faster
  than real time: check it with `RDK.setSimulationSpeed(1)`.
- **The item is found as a robot**: `RDK.Item("Human", robolink.ITEM_TYPE_ROBOT)`. The Add-in's
  commands take its name, not the item.
