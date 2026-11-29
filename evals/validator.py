"""Deterministic validator: the ONE success metric (valid-cart rate) comes from here.

Each check returns True (pass), False (fail) or None (not applicable to this case — the
"eligibility" step, so a check never passes vacuously and inflates the score).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from trial.tools import CATALOG_BY_ID, STORE_META  # noqa: E402


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def validate(case: dict, result: dict, session) -> dict:
    con = case.get("constraints", {})
    expected = case["expected"]
    got = result.get("type")
    cart = dict(session.cart)
    checks: dict = {"outcome": got == expected}

    if got == "clarify":
        checks["question_present"] = bool((result.get("question") or "").strip())
        checks["no_cart_committed"] = not cart
    elif got == "cart" and expected == "cart":
        items = [(CATALOG_BY_ID.get(i), q) for i, q in cart.items()]
        real = [(it, q) for it, q in items if it]
        meal_cat = con.get("meal_category", "main")
        meals = [(it, q) for it, q in real if it["category"] == meal_cat]
        stores = {it["store_id"] for it, _ in real}
        store = next(iter(stores)) if len(stores) == 1 else None
        zone = STORE_META["addresses"].get(case["address"])
        eta = STORE_META["eta_minutes"][store].get(zone) if (store and zone) else None
        subtotal = round(sum(it["price"] * q for it, q in real), 2)

        checks["nonempty"] = bool(cart)
        checks["items_exist"] = all(it for it, _ in items)
        checks["grounded"] = set(cart) <= session.seen_ids
        checks["in_stock"] = all(it["in_stock"] for it, _ in real)
        checks["single_store"] = len(stores) == 1
        checks["store_required"] = (store == con["store_id"]) if con.get("store_id") else None
        checks["deliverable"] = eta is not None
        checks["deadline"] = (eta is not None and _minutes(case["now"]) + eta <= _minutes(con["deadline"])) \
            if con.get("deadline") else None
        checks["budget"] = (subtotal <= con["budget"] + 1e-9) if con.get("budget") is not None else None
        checks["diet_all"] = all(set(con["diet_all"]) <= set(it["dietary_tags"]) for it, _ in real) \
            if con.get("diet_all") else None
        checks["servings"] = (sum(it["servings"] * q for it, q in meals) >= con["headcount"]) \
            if con.get("headcount") else None
        if con.get("diet_some"):
            checks["diet_some"] = all(
                sum(it["servings"] * q for it, q in meals if d["tag"] in it["dietary_tags"]) >= d["servings"]
                for d in con["diet_some"])
        if con.get("must_include"):
            checks["must_include"] = all(any(it["category"] == cat for it, _ in real) for cat in con["must_include"])
        if con.get("must_match"):
            md = con.get("must_match_diet", {})
            checks["must_match"] = all(
                any(t.lower() in it["name"].lower() and set(md.get(t, [])) <= set(it["dietary_tags"])
                    for it, _ in real) for t in con["must_match"])
        result.setdefault("_derived", {})["subtotal"] = subtotal

    applicable = {k: v for k, v in checks.items() if v is not None}
    return {"passed": all(applicable.values()), "checks": checks,
            "failed": [k for k, v in applicable.items() if not v]}
