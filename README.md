# actbridge

**A device layer that lets a language model control a robot by writing code.**

Yaowu Tech · DeepSense &nbsp;|&nbsp; Apache-2.0 &nbsp;|&nbsp;
[Paper (PDF)](https://github.com/yaowu-ai/actbridge-robodojo-submission/blob/main/paper/actbridge_agent.pdf) &nbsp;|&nbsp;
[RoboDojo submission](https://github.com/yaowu-ai/actbridge-robodojo-submission)

![Architecture](docs/architecture.png)

actbridge holds what is true of a device, whatever the task: its measured constants, its kinematics, its cameras,
closed-loop motion primitives, and a runtime in which a hosted language model writes Python cells against a small
robot API, `robo`. Task strategy is not in this library. A harness on top supplies the instruction and decides how an
episode starts and ends.

It is the library under **ActBridge Agent**, our entry to the RoboDojo Agent track: one prompt, one tool and one
code path for every task, no per-task notes or programs, no training. The RoboDojo committee evaluated v1.3 of that
entry itself (seed 3, the 34 scored tasks at 50 episodes each, `gpt-6.2-sol` at reasoning effort `high`): it scores
**43.48** on the Agent board's four dimensions, listed without a star, third of the agent entries that conform to
the [Agent Track Rules](https://robodojo-benchmark.com/leaderboard/protocol). Our own run of the same code on seed 0
gave 40.97.

| v1.3 | Generalization | Precision | Long-Horizon | Memory | **Agent-board score** |
| --- | ---: | ---: | ---: | ---: | ---: |
| Official, seed 3 | 31.54 | 28.22 | 41.20 | 72.95 | **43.48** |
| Our self-test, seed 0 | 31.73 | 24.34 | 38.52 | 69.30 | 40.97 |

The entry is listed on the leaderboard as "ActBridge v1.0", and this release, v1.0, is its library: `src/` and
`tests/` are those of the submission repository at its `v1.3` tag (the code the committee ran), file for file.

An earlier version of the submission (its `v1.0` tag) scored 63.29 in our self-test on seed 0 and did not conform:
the committee's code review of 8 December 2026 found that it read the episode's step limit and had been tuned from
rollouts on RoboDojo's layouts. The submission's v1.1 to v1.3 removed both, and none of it is in this library. The
submission's [review notes](https://github.com/yaowu-ai/actbridge-robodojo-submission/blob/main/policy/ActBridge_Agent/docs/agent_submission.md)
state what was removed and why.

## What is in it

| Part | Where | What |
| --- | --- | --- |
| Device card | `device/card.py`, `devices/*.yaml` | the device's constants (mounts, gripper, reach, cameras, kinematics, motion step lengths), validated by a schema, each with a note on where it came from (`sources`) |
| Kinematics | `kinematics.py`, `geometry.py` | forward kinematics from the card's joint chain and joint-space IK from the current joints |
| Primitives | `primitives/` | closed-loop motions written as generators: yield an action chunk, receive the observation after it, return a `PrimitiveResult` |
| Perception | `perception/` | calibrated pinhole cameras, rays and triangulation, object measurement from masks (visual hull), SAM 3 in process or as a local HTTP service |
| Code agent | `agent/` | `StepBridge`, `Driver`, `Sandbox`, `robo`, `CodeAgent`, `CodeAgentPolicy` (below) |
| Model client | `llm/gateway.py` | clients for an OpenAI-style Responses API |
| Server | `server/ws.py` | a WebSocket policy server speaking XPolicyLab's protocol |

## How the code agent works

- **One tool.** The model calls `run_python` with a cell. The cell's printed output and the camera views it attaches
  come back. Variables persist within the episode; imports are limited to an allowlist and builtins that reach
  files or the interpreter are removed (`agent/sandbox.py`).
- **`robo`**, about fifteen calls (`agent/robo.py`, described to the model by `agent/knowledge.md` with the card's
  numbers filled in):

  | Group | Calls |
  | --- | --- |
  | Reading | `task`, `state`, `show`, `image`, `history`, `camera_info` |
  | Geometry | `project`, `back_project`, `triangulate` |
  | Perception | `segment`, `locate` |
  | Motion | `move_to`, `can_reach`, `set_gripper`, `home`, `wait` |
  | Other | `help`, `give_up` |

- **Calls block.** A `robo` motion returns when the device has done what was asked, with what was measured
  afterwards, so one cell can hold a whole sub-task whose branches check each reply.
- **Thinking costs no steps.** `StepBridge` turns the agent thread's synchronous `run(actions) -> observation`
  into the control loop's `update_obs` / `get_action`. While the model thinks, `get_action` answers
  `{"wait": true}` and the client asks again without stepping.
- **Motion is checked before it runs.** `Driver` plays primitives as joint actions; a move is solved along its
  path first, so an unreachable target is refused without spending a step.

## Install

Python 3.13.

```bash
git clone https://github.com/yaowu-ai/actbridge && cd actbridge
uv sync                 # or: pip install -e .
uv run pytest -q        # CPU only: no simulator, no model, no GPU
uv run actbridge describe robodojo_dual_x5     # print a device card
```

## Try it without a simulator

`examples/scripted_episode.py` runs the whole loop on a kinematic dual-arm fake, with a scripted stand-in for the
model: cells go through the sandbox, `robo` solves the moves, the step bridge hands joint actions to the device.

```bash
uv run python examples/scripted_episode.py
```

To use a real model, give `CodeAgent` a client from `actbridge.llm.gateway` and set the endpoint:

```bash
export ACTBRIDGE_API_BASE_URL=<Responses API endpoint>   # POST {base}/responses
export ACTBRIDGE_API_KEY=<key>
```

The endpoint must serve the Responses API with function tools, image inputs and `reasoning.effort`. No endpoint or
key is stored in the repository.

## On RoboDojo

The complete agent, with the XPolicyLab adapter, installation scripts, the SAM 3 service setup, our result and the
open development and evaluation logs, is at
[actbridge-robodojo-submission](https://github.com/yaowu-ai/actbridge-robodojo-submission). Its `v1.3` tag is the
version the committee evaluated; this repository is where the library continues.

## A new device

The built-in card is `robodojo_dual_x5`: two 6-DoF ARX X5 arms with parallel grippers and three RGB cameras, in
RoboDojo's simulator. That is the only device the library has run on so far. [docs/device_card.md](docs/device_card.md)
describes the card's sections, which values are measured and how, and what else a second device needs (an
observation/action codec like `device/robodojo.py`).

## Status and limits

- One device, in simulation. Nothing here has run on hardware.
- Grasps are parallel-jaw, with the wrist poses the X5 reaches; perception is RGB only and measures objects from
  SAM 3 masks in calibrated views.
- The model client targets the Responses API. Other APIs need a client with the same `respond()` method
  (`agent/runtime.py`, `Client`).
- Skills that were first built while working on single benchmark tasks (pouring, planar sliding, insertion and
  others) were withdrawn from the submission and are not part of this release. The paper reports what they
  measured.
- What that earlier version had developed from rollouts on RoboDojo's layouts is not here either: the step count (`robo.steps`),
  the wrist-camera hold check, `park`, `turn_held`, `reach_options`, `plan_grip`, the grasp primitive and the
  constants fitted on those runs. The submission's
  [`docs/removed_in_v1.2.md`](https://github.com/yaowu-ai/actbridge-robodojo-submission/blob/main/policy/ActBridge_Agent/docs/removed_in_v1.2.md)
  keeps the record.
- The built-in card's `sources` cite `calibration/` files (the scripts that derive values from RoboDojo's robot and
  camera configuration, the calibration scene, its protocol and logs). They are in the submission repository, under
  [`policy/ActBridge_Agent/calibration/`](https://github.com/yaowu-ai/actbridge-robodojo-submission/tree/main/policy/ActBridge_Agent/calibration),
  since they need Isaac Sim and a RoboDojo workspace.

## Citation

```bibtex
@misc{jiang2026actbridge,
  title  = {ActBridge Agent: Task-Agnostic Code-as-Action for Bimanual Manipulation},
  author = {Jiang, Honggang and Tian, Wen and Xu, Zhihao and Xue, Wenzhuo and Hua, Hongru and Zou, Yanjian and Shi, Donghai},
  year   = {2026},
  note   = {Preprint. Yaowu Tech, DeepSense}
}
```

## License and acknowledgements

Apache-2.0 (`LICENSE`, `NOTICE`). The code agent follows the code-as-action design of
[PyRUA-Lean](https://github.com/DAGroup-PKU/PyRUA-Lean) as a separate implementation: no PyRUA-Lean code or text is
included. SAM 3 is used as released, under its own license, and is not part of this repository.

Contact: jianghonggang@yaowutech.com
