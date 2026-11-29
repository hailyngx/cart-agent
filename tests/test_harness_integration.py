from __future__ import annotations

import sys
from pathlib import Path

from fakes import FakeClient, resp, tu

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))
import run_eval  # noqa: E402

from trial import agent  # noqa: E402


def test_run_one_g01_with_fake_client():
    case = next(c for c in run_eval.load_cases(ids=["g01"]))
    client = FakeClient([resp(tu("ask_clarifying_question", question="Budget?", reason="test"))])

    def fake_agent(request, tools):
        return agent.run(request, tools, client=client)

    row = run_eval.run_one(fake_agent, case, 0, 30)
    assert row["id"] == "g01" and row["error"] is None
    assert row["got"] == "clarify" and row["passed"] is False  # g01 expects a cart
    assert row["llm_calls"] == 1 and row["cost_usd"] > 0
    assert "usage" in row and row["usage"]["llm_calls"] == 1 and row["note"] is None
    s = run_eval.summarize([row], 1)
    assert s["cache_read_share"] == 0
