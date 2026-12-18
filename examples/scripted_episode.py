"""One episode of the code agent on a kinematic dual-arm fake, with a scripted stand-in for the model.

    uv run python examples/scripted_episode.py

Nothing here needs a simulator, a GPU or a model endpoint. The pieces are the real ones: each cell runs in the
sandbox against `robo`, `robo` solves its moves in joint space, and the step bridge hands the joint actions to the
device one control step at a time. To use a real model, replace `ScriptedModel` with a client from
`actbridge.llm.gateway` (it needs the same `respond()` method).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from agent_fake import CARD, JointDevice  # the kinematic fake the tests use  # noqa: E402

from actbridge.agent.bridge import StepBridge  # noqa: E402
from actbridge.agent.knowledge import device_knowledge  # noqa: E402
from actbridge.agent.robo import Robo  # noqa: E402
from actbridge.agent.runtime import AgentConfig, CodeAgent  # noqa: E402

ABOVE = round(CARD.table.z + 0.12, 3)
CELLS = [
    "print(robo.task)\ns = robo.state()\nprint({arm: [round(v, 3) for v in s[arm]['tip']] for arm in ('left', 'right')})",
    f"print(robo.can_reach('right', [0.2, -0.05, {ABOVE}]), robo.can_reach('right', [0.2, 0.9, {ABOVE}]))",
    f"r = robo.move_to('right', [0.2, -0.05, {ABOVE}])\nprint(r['ok'], [round(v, 3) for v in r['tip']])",
    "print(robo.set_gripper('right', 0)['holding'])",
]


class ScriptedModel:
    """Answers each turn with the next cell, as a Responses API reply would; then with plain text."""

    def __init__(self, cells):
        self.cells, self.turn = list(cells), 0

    def respond(self, items, tools, effort="medium", max_output_tokens=8192, instructions=None):
        self.turn += 1
        usage = {"input_tokens": 0, "output_tokens": 0}
        if not self.cells:
            return {"output": [{"type": "message", "content": [{"type": "output_text", "text": "done"}]}], "usage": usage}
        call = {"type": "function_call", "call_id": f"c{self.turn}", "name": "run_python",
                "arguments": json.dumps({"code": self.cells.pop(0)})}
        return {"output": [call], "usage": usage}


def main() -> None:
    device = JointDevice(step_lim=300, instruction="Pick up the block.")
    bridge = StepBridge(poll_s=1.0)
    device.start(bridge)  # plays the benchmark client's loop in a thread
    robo = Robo(CARD, bridge)
    agent = CodeAgent(ScriptedModel(CELLS), robo, device_knowledge(CARD), [{"type": "input_text", "text": robo.task}],
                      AgentConfig(nudges=0))
    ended = agent.run()
    calls = [item for item in agent.items if item.get("type") == "function_call"]
    outputs = [item for item in agent.items if item.get("type") == "function_call_output"]
    for call, output in zip(calls, outputs):
        print(">>> " + json.loads(call["arguments"])["code"].replace("\n", "\n>>> "))
        print(output["output"] if isinstance(output["output"], str) else output["output"])
        print()
    # "nudges_spent": the scripted model ran out of cells and answered with plain text.
    print(f"agent stopped ({ended}); control steps used: {device.steps} of {device.step_lim}")


if __name__ == "__main__":
    main()
