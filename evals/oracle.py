"""Exact min-cost solver over a case's *structured* constraints.

Used for two things only:
  1. Label checking: every `expected: cart` case must be satisfiable, every `impossible` case must not.
  2. An upper-bound "oracle agent" that should score 100% (proves the validator and labels agree).
It reads the hidden constraints, so it is NOT a legitimate agent.

Model: unbounded quantities. Meal items (category == meal_category) cover headcount servings and
per-tag servings (diet_some). must_include / must_match are forced picks enumerated jointly, then a
lexicographic DP over (servings, tag1, tag2) covers the rest.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from trial.tools import CATALOG, STORE_META  # noqa: E402


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def reachable(store: str, case: dict) -> bool:
    zone = STORE_META["addresses"].get(case["address"])
    eta = STORE_META["eta_minutes"][store].get(zone) if zone else None
    if eta is None:
        return False
    dl = case["constraints"].get("deadline")
    return dl is None or minutes(case["now"]) + eta <= minutes(dl)


def _cover(items: list, H: int, needs: list) -> tuple:
    """Cost-to-go table g[state] and choice table for state=(s, t1, ..)."""
    dims = [H] + [n for _, n in needs]
    states = list(itertools.product(*[range(d + 1) for d in dims]))
    INF = float("inf")
    g, choice = {}, {}
    contrib = []
    for it in items:
        c = [it["servings"]] + [it["servings"] if tag in it["dietary_tags"] else 0 for tag, _ in needs]
        contrib.append(c)
    for st in sorted(states, reverse=True):          # lexicographic reverse = successors first
        if all(st[k] >= dims[k] for k in range(len(dims))):
            g[st], choice[st] = 0.0, None
            continue
        best, arg = INF, None
        for it, c in zip(items, contrib):
            nxt = tuple(min(dims[k], st[k] + c[k]) for k in range(len(dims)))
            if nxt == st:
                continue
            cost = it["price"] + g[nxt]
            if cost < best:
                best, arg = cost, (it, nxt)
        g[st], choice[st] = best, arg
    return g, choice


def solve(case: dict) -> Optional[dict]:
    """Return the min-cost valid cart {store_id, cart: {id: qty}, subtotal} or None."""
    con = case["constraints"]
    H = con.get("headcount") or 0
    meal_cat = con.get("meal_category", "main")
    diet_all = set(con.get("diet_all", []))
    needs = [(d["tag"], d["servings"]) for d in con.get("diet_some", [])]
    best = None
    for store in STORE_META["stores"]:
        if con.get("store_id") and store != con["store_id"]:
            continue
        if not reachable(store, case):
            continue
        pool = [i for i in CATALOG if i["store_id"] == store and i["in_stock"]
                and diet_all <= set(i["dietary_tags"])]
        meals = [i for i in pool if i["category"] == meal_cat]
        reqs = ([[i for i in pool if i["category"] == cat] for cat in con.get("must_include", [])] +
                [[i for i in pool if term.lower() in i["name"].lower()
                  and set(con.get("must_match_diet", {}).get(term, [])) <= set(i["dietary_tags"])]
                 for term in con.get("must_match", [])])
        if any(not r for r in reqs):
            continue
        g, choice = _cover(meals, H, needs)
        dims = [H] + [n for _, n in needs]
        for combo in itertools.product(*reqs) if reqs else [()]:
            forced = {i["id"]: i for i in combo}
            st = [0] * len(dims)
            for it in forced.values():
                if it["category"] == meal_cat:
                    st[0] += it["servings"]
                    for k, (tag, _) in enumerate(needs, 1):
                        if tag in it["dietary_tags"]:
                            st[k] += it["servings"]
            st = tuple(min(dims[k], st[k]) for k in range(len(dims)))
            total = sum(i["price"] for i in forced.values()) + g[st]
            if best is None or total < best[0]:
                best = (total, store, forced, st, choice)
    if best is None or best[0] == float("inf"):
        return None
    total, store, forced, st, choice = best
    cart = {i: 1 for i in forced}
    while choice[st] is not None:
        it, st = choice[st]
        cart[it["id"]] = cart.get(it["id"], 0) + 1
    budget = con.get("budget")
    if budget is not None and total > budget + 1e-9:
        return None
    return {"store_id": store, "cart": cart, "subtotal": round(total, 2)}


def min_cost_ignoring_budget(case: dict) -> Optional[float]:
    c = {**case, "constraints": {**case["constraints"], "budget": None}}
    r = solve(c)
    return r["subtotal"] if r else None
