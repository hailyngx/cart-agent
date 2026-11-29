"""Non-LLM agents used to test the harness itself (and give a floor to beat).

oracle_cheat     reads hidden labels -> must score 100%. If not, the validator or labels are wrong.
always_clarify   scores exactly the clarify share -> catches a metric that rewards refusing.
hallucinator     adds an item it never searched for -> grounding check must fire.
greedy_keyword   honest regex + cheapest-per-serving heuristic -> the floor an LLM agent must beat.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evals.oracle import solve  # noqa: E402

_CASES = {json.loads(l)["id"]: json.loads(l)
          for l in (ROOT / "evals" / "cases.jsonl").read_text().splitlines() if l.strip()}
ZERO = {"llm_calls": 0, "cost_usd": 0.0}


def oracle_cheat(request, tools):
    case = _CASES[request["id"]]
    sol = solve(case) if case["expected"] == "cart" else None
    if not sol:
        return {"type": "clarify", "question": "Can you adjust the request?", "usage": ZERO}
    for item_id, qty in sol["cart"].items():
        tools.get_item(item_id)          # ground it
        tools.add_to_cart(item_id, qty)
    return {"type": "cart", "usage": ZERO}


def always_clarify(request, tools):
    return {"type": "clarify", "question": "How many people, and what's your budget?", "usage": ZERO}


def hallucinator(request, tools):
    tools.add_to_cart("s1-002", 3)       # real id, never returned by a search -> ungrounded
    return {"type": "cart", "usage": ZERO}


WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "me": 1}
DIETS = {"vegan": "vegan", "vegetarian": "vegetarian", "gluten-free": "gluten_free",
         "dairy-free": "dairy_free", "nut": "nut_free"}


def greedy_keyword(request, tools):
    text = request["text"].lower()
    m = re.search(r"for (\d+|one|two|three|four|five|six|me)\b|(\d+) (?:people|of us|kids)", text)
    if not m:
        return {"type": "clarify", "question": "How many people is this for?", "usage": ZERO}
    tok = m.group(1) or m.group(2)
    heads = int(tok) if tok.isdigit() else WORDS[tok]
    b = re.search(r"\$(\d+)", text)
    budget = float(b.group(1)) if b else None
    diet = sorted({tag for kw, tag in DIETS.items() if kw in text})

    best = None
    for store in ("s1", "s2", "s3"):
        if tools.get_delivery_eta(store, request["address"]) is None:   # ignores deadlines (weakness)
            continue
        hits = tools.search_items("", store_id=store, filters={
            "category": "main", "dietary_tags": diet, "in_stock_only": True}, limit=50)
        for it in hits:
            qty = math.ceil(heads / it["servings"])
            cost = qty * it["price"]
            if best is None or cost < best[0]:
                best = (cost, it["id"], qty)
    if best is None or (budget is not None and best[0] > budget):
        return {"type": "clarify", "question": "I couldn't fit that. Raise the budget?", "usage": ZERO}
    tools.add_to_cart(best[1], best[2])
    return {"type": "cart", "usage": ZERO}
