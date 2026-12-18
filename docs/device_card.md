# The device card

A device card is one YAML file that holds what was measured about a device. Primitives, perception and `robo`
read their constants only from the card, so changing how the device is handled means changing the card, not the
code. `DeviceCard` (`src/actbridge/device/card.py`) validates the file: an unknown key is an error, and every
field carries a description that says what the value means and its unit.

```bash
uv run actbridge describe robodojo_dual_x5      # the built-in card, as JSON
```

```python
from actbridge.device.card import DeviceCard
card = DeviceCard.builtin("robodojo_dual_x5")   # or DeviceCard.load("my_device.yaml")
```

## Sections

| Section | What it holds | Where the built-in card's values come from |
| --- | --- | --- |
| `arms` | each arm's mount position in the world frame | the simulator's robot configuration |
| `gripper` | fingertip offset from the flange, command values for open and closed, the reading below which a closed gripper holds nothing, how many steps a gripper command is held | the offset from the URDF and the finger mesh; the other two measured in the calibration scene |
| `reach` | the pose error treated as reached | measured in the calibration scene |
| `contact` | how close to the table fingertips may be commanded | measured in the calibration scene |
| `workspace` | the box commanded points must stay in | set by hand, wide |
| `perception` | settings of the mask measurement (plane sweep, footprint cell, hull share, view agreement) | set by hand, none fitted to data |
| `manipulation` | longest hop and largest wrist turn per control step | measured in the calibration scene |
| `recovery` | when a joint counts as wound up and how an arm is brought back | the bound from the joint limit; step, travel and tolerance set by hand; settle steps measured |
| `cameras` | per camera: image size, intrinsics, pose (in the world for a fixed camera, on the flange for a wrist camera) | the simulator's camera configuration and the URDF's camera joints |
| `table` | height of the support surface | the simulator's scene configuration |
| `kinematics` | the joint chain from base link to flange, and the IK solver's settings | the arm's URDF; solver settings set by hand |
| `sources` | for a value, where it comes from: the file it was computed from, or the measurement, its size and its rule | written when the value is set |

`sources` is documentation for people. It is never shown to the model. What the model reads about the device is
`agent/knowledge.md`, a fixed text with a few of the card's numbers filled in (`agent/knowledge.py`).

## Conventions

- Lengths in metres, angles in degrees unless a field says radians.
- Poses are flange poses `[x, y, z, qw, qx, qy, qz]` in the world frame. `gripper.fingertip_offset` takes them
  to the fingertips, which is what `robo` positions refer to.
- Gripper commands and readings are normalised to `[0, 1]`, 1 open.
- Camera orientation is `[w, x, y, z]` in the USD convention: the camera looks down its −Z axis, +Y is up.

## Where a value comes from

Each value of the built-in card is one of three kinds, and `sources` says which:

- **Computed from the device's own files.** Mounts, cameras, the table height and the joint chain are read from the
  simulator's robot, camera and scene configuration and from the arm's URDF. A data sheet value is not always the
  right one: the X5's configuration gives a fingertip offset of 0.145 m, while the URDF's finger joint plus the far
  end of the finger mesh give 0.1576 m, and descents planned with the shorter value stall on the table before the
  fingers can close.
- **Measured in a calibration scene.** The motion constants (the hop length and turn limit per step, the reach
  tolerance, the table clearance, the gripper's miss threshold and settle steps) were measured in a scene that holds
  only the workcell and primitive shapes (cuboids and cylinders over a grid of sizes and friction values), with
  scripted motions and no language model. For each constant the measurement and the rule that turns it into a value
  were written down before the scene ran; where a rule had to be amended afterwards, the protocol says so.
- **Set by hand.** Wide workspace bounds, IK solver settings and the mask-measurement settings. `sources` names
  them as such.

The scene, its protocol, logs and scripts are in the submission repository
([`calibration/PROTOCOL.md`](https://github.com/yaowu-ai/actbridge-robodojo-submission/blob/main/policy/ActBridge_Agent/calibration/PROTOCOL.md)).
The scene contains no benchmark task, layout or object. Constants that describe the device should not be fitted on
the tasks the device is then evaluated on; the RoboDojo Agent Track Rules forbid it, and the card of our
first submitted version did not meet that.

## What a second device needs

The card covers constants. The current code also assumes, outside the card:

1. **An observation and action codec.** `device/robodojo.py` reads RoboDojo's observation dictionary
   (`<arm>_ee_pose`, `<arm>_arm_joint_state`, `<arm>_ee_joint_state`, camera images) and writes its action
   dictionary. A new device needs the same accessors (`arms`, `pose`, `gripper`, `joints`, `images`) and a
   `to_action`. `agent/driver.py` constructs `RoboDojoObs` directly; this is the place to make the codec
   selectable.
2. **Two arms named `left` and `right`, parallel grippers, a horizontal table.** `robo`'s reach check and
   several primitives assume them.
3. **Cameras named `cam_head`, `cam_left_wrist`, `cam_right_wrist`.** `agent/knowledge.md` describes these to
   the model and `robo` defaults to `cam_head`.
4. **A control loop that can wait.** The client must ask again without stepping when `get_action` answers
   `{"wait": true}`. On hardware this means holding position while the model thinks.

We have run the library on one device, in simulation. Items 1 to 3 are where a second device will need code
changes; we would rather state that than call the card sufficient.
