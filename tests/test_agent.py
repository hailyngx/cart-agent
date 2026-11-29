from __future__ import annotations

import json

import pytest
from fakes import FakeClient, resp, text, tu

from trial import agent
from trial.tools import CATALOG, ToolSession

REQ = {"id": "x", "text": "Dinner for 2", "address": "100 Market St", "now": "17:30"}
ITEM = next(i for i in CATALOG if i["in_stock"])["id"]


def check_kwargs(client):
    assert client.kwargs
    for kw in client.kwargs:
        assert "thinking" not in kw and "tool_choice" not in kw and "temperature" not in kw
        assert "output_config" in kw and kw["cache_control"] == {"type": "ephemeral"}
        assert kw["max_tokens"] == 16000
    assert len({kw["system"] for kw in client.kwargs}) == 1
    # per-request values stay out of the (cacheable) system prompt
    assert REQ["text"] not in client.kwargs[0]["system"]
    assert REQ["address"] in client.kwargs[0]["messages"][0]["content"]


def test_search_add_view_submit():
    c = FakeClient([
        resp(tu("search_items", query="x")),
        resp(tu("add_to_cart", item_id=ITEM, qty=1)),
        resp(tu("view_cart")),
        resp(tu("submit_cart", summary="done")),
    ])
    t = ToolSession()
    # make search return the item: use get_item semantic via search of its name
    name = next(i for i in CATALOG if i["id"] == ITEM)["name"]
    c.script[0] = resp(tu("search_items", query=name))
    out = agent.run(REQ, t, client=c)
    assert out["type"] == "cart"
    assert ITEM in t.cart and ITEM in t.seen_ids
    assert out["usage"]["llm_calls"] == 4 and out["usage"]["cost_usd"] > 0
    check_kwargs(c)


def test_parallel_tool_calls_one_user_message():
    a, b = tu("list_stores"), tu("get_item", item_id=ITEM)
    c = FakeClient([resp(a, b), resp(tu("submit_cart", summary="s"))])
    t = ToolSession()
    agent.run(REQ, t, client=c)
    last = c.kwargs[1]["messages"][-1]
    assert last["role"] == "user" and len(last["content"]) == 2
    assert [r["tool_use_id"] for r in last["content"]] == [a.id, b.id]
    assert all(not r.get("is_error") for r in last["content"])
    json.loads(last["content"][0]["content"])
    # assistant turn appended unchanged
    assert c.kwargs[1]["messages"][-2]["content"] == [a, b]


def test_clarify_empties_cart():
    c = FakeClient([resp(tu("add_to_cart", item_id=ITEM, qty=1)),
                    resp(tu("ask_clarifying_question", question="How many?", reason="missing"))])
    t = ToolSession()
    out = agent.run(REQ, t, client=c)
    assert out["type"] == "clarify" and out["question"] == "How many?"
    assert t.cart == {}


def test_terminal_after_other_tool_runs_tool_then_submits():
    c = FakeClient([resp(tu("add_to_cart", item_id=ITEM, qty=1), tu("submit_cart", summary="s"))])
    t = ToolSession()
    out = agent.run(REQ, t, client=c)
    assert out["type"] == "cart" and ITEM in t.cart and len(c.kwargs) == 1


def test_clarify_with_other_tool_same_turn_empties_cart():
    c = FakeClient([resp(tu("add_to_cart", item_id=ITEM, qty=1), tu("ask_clarifying_question", question="q", reason="r"))])
    t = ToolSession()
    out = agent.run(REQ, t, client=c)
    assert out["type"] == "clarify" and out["question"] == "q" and t.cart == {} and len(c.kwargs) == 1


def test_unknown_tool_and_bad_args_are_errors():
    c = FakeClient([
        resp(tu("nope"), tu("add_to_cart", item_id=ITEM, qty="two"), tu("search_items")),
        resp(tu("submit_cart", summary="s")),
    ])
    out = agent.run(REQ, ToolSession(), client=c)
    results = c.kwargs[1]["messages"][-1]["content"]
    assert len(results) == 3 and all(r["is_error"] for r in results)
    assert out["type"] == "cart"


def test_turn_limit(monkeypatch):
    monkeypatch.setattr(agent, "MAX_TURNS", 3)
    c = FakeClient([resp(tu("list_stores")) for _ in range(5)])
    out = agent.run(REQ, ToolSession(), client=c)
    assert out["type"] == "error" and out["note"] == "turn_limit"
    assert out["usage"]["llm_calls"] == 3


def test_text_only_end_turn_nudges_once_then_errors():
    c = FakeClient([resp(text("Which store?"), stop="end_turn"), resp(text("Hmm"), stop="end_turn")])
    out = agent.run(REQ, ToolSession(), client=c)
    assert out["type"] == "error" and out["note"] == "no_terminal_tool"
    assert len(c.kwargs) == 2
    assert c.kwargs[1]["messages"][-1] == {"role": "user", "content": agent.NUDGE}


def test_nudge_then_submit_is_cart():
    c = FakeClient([resp(tu("add_to_cart", item_id=ITEM, qty=1)), resp(text("ok"), stop="end_turn"),
                    resp(tu("submit_cart", summary="s"))])
    out = agent.run(REQ, ToolSession(), client=c)
    assert out["type"] == "cart" and out["usage"]["turns"] == 3
    assert c.kwargs[2]["messages"][-1]["content"] == agent.NUDGE


def test_timeout_passed_to_llm(monkeypatch):
    seen = []

    class WO(FakeClient):
        def with_options(self, **kw):
            seen.append(kw)
            return self
    c = WO([resp(tu("submit_cart", summary="s"))])
    agent.run(REQ, ToolSession(), client=c)
    assert seen and seen[0]["max_retries"] == 1 and 5 <= seen[0]["timeout"] <= 60
    # fake without with_options still works, no timeout kwarg leaks
    c2 = FakeClient([resp(tu("submit_cart", summary="s"))])
    agent.run(REQ, ToolSession(), client=c2)
    assert "timeout" not in c2.kwargs[0]


def test_search_limit_capped():
    class T:
        def search_items(self, q, store_id=None, filters=None, limit=20):
            self.limit = limit
            return []
    t = T()
    agent._dispatch("search_items", {"query": "x", "limit": 999}, t)
    assert t.limit == 50


def test_refusal_and_max_tokens():
    out = agent.run(REQ, ToolSession(), client=FakeClient([resp(stop="refusal")]))
    assert out["type"] == "error" and out["note"] == "refusal"
    out = agent.run(REQ, ToolSession(), client=FakeClient([resp(text("..."), stop="max_tokens")]))
    assert out["note"] == "max_tokens"


def test_pause_turn_continues():
    c = FakeClient([resp(text("working"), stop="pause_turn"), resp(tu("submit_cart", summary="s"))])
    assert agent.run(REQ, ToolSession(), client=c)["type"] == "cart"


def test_exception_mid_run_keeps_spend_visible():
    class Boom(FakeClient):
        def create(self, **kw):
            if len(self.kwargs) == 1:
                raise RuntimeError("simulated 5xx after retries")
            return super().create(**kw)
    c = Boom([resp(tu("view_cart"))])
    out = agent.run(REQ, ToolSession(), client=c)
    assert out["type"] == "error" and "RuntimeError" in out["note"]
    assert out["usage"]["llm_calls"] == 1 and out["usage"]["cost_usd"] > 0


def test_time_budget_stops_new_calls(monkeypatch):
    monkeypatch.setattr(agent, "TIME_BUDGET_S", -1.0)  # already exhausted
    c = FakeClient([resp(tu("view_cart"))])
    out = agent.run(REQ, ToolSession(), client=c)
    assert out == {**out, "type": "error", "note": "time_budget"} and not c.kwargs
