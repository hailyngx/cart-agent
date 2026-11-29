"""Baseline cart-builder agent: one model, manual tool loop, no extras."""
from __future__ import annotations

import json
import os
import time

from trial.llm import LLM

MODEL = os.environ.get("CART_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("CART_EFFORT", "medium")
MAX_TURNS = int(os.environ.get("CART_MAX_TURNS", "12"))
# Soft wall-clock budget, below the runner's 120s hard timeout: stop starting new LLM calls once spent,
# so a slow case ends cleanly (and stops spending) instead of being abandoned mid-run by the harness.
TIME_BUDGET_S = float(os.environ.get("CART_TIME_BUDGET_S", "90"))
MAX_TOKENS = 16000
NUDGE = "You must finish by calling submit_cart (if the cart is final) or ask_clarifying_question."

DIETS = ["vegan", "vegetarian", "gluten_free", "dairy_free", "nut_free"]
CATEGORIES = ["main", "side", "drink", "dessert", "snack", "produce", "pantry"]

SYSTEM_PROMPT = """You build grocery / prepared-food carts for customers from a natural-language request. \
The user message gives the request, the delivery address and the current time (24h clock).

Policy:
- Build ONE single-store cart using only items returned by search_items or get_item in this session. \
Never invent item ids.
- Every item must be in stock.
- Call get_delivery_eta for the chosen store and the delivery address. If the request has a deadline, \
now + ETA (minutes) must be at or before the deadline. A store that does not deliver to the address is unusable.
- Budget means the item subtotal only (no tax or fees). Stay within it.
- Make sure there are enough servings (see each item's servings field) of the food the customer asked for to feed everyone.
- A meal (breakfast, lunch or dinner) means ready-to-eat main dishes (category main) with enough servings for everyone; sides, snacks, desserts and drinks can be added but don't count toward feeding people. Only use cooking ingredients instead when the customer asks for groceries or ingredients to cook.
- Honor dietary needs for everyone, or for the stated number of people if only some have them.
- Include any explicitly requested items or categories.
- Before finishing, call view_cart and check every constraint against it, then call submit_cart.
- If the request is missing essential information (for example how many people), contradicts itself, or \
cannot be satisfied with what is available, call ask_clarifying_question with one concise question that \
says why. Do not guess, and do not leave a partial cart.
- Prefer sensible, appetizing carts (a balanced mix) over merely the cheapest one.
- Keep it concise."""

_FILTERS = {
    "type": "object",
    "description": "Optional filters.",
    "properties": {
        "category": {"type": "string", "enum": CATEGORIES},
        "dietary_tags": {"type": "array", "items": {"type": "string", "enum": DIETS},
                         "description": "Item must have ALL of these tags."},
        "max_price": {"type": "number", "description": "Max unit price in USD."},
        "in_stock_only": {"type": "boolean"},
    },
}

TOOLS = [
    {"name": "list_stores", "description": "List the available stores (store_id, name, details).",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "search_items",
     "description": "Search the catalog by keyword. Returns items with id, store_id, name, category, price, "
                    "servings, dietary_tags and in_stock. Dietary tags: " + ", ".join(DIETS) +
                    ". Categories: " + ", ".join(CATEGORIES) + ". An empty query lists everything matching the filters.",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string"},
         "store_id": {"type": "string", "description": "Restrict to one store."},
         "filters": _FILTERS,
         "limit": {"type": "integer", "description": "Max results (default 20)."}},
         "required": ["query"]}},
    {"name": "get_item", "description": "Get one item by id.",
     "input_schema": {"type": "object", "properties": {"item_id": {"type": "string"}}, "required": ["item_id"]}},
    {"name": "get_delivery_eta",
     "description": "Delivery time in minutes from now for a store and address; null if the store does not deliver there.",
     "input_schema": {"type": "object", "properties": {"store_id": {"type": "string"}, "address": {"type": "string"}},
                      "required": ["store_id", "address"]}},
    {"name": "add_to_cart",
     "description": "Add qty units of an item (must have been returned by search_items/get_item).",
     "input_schema": {"type": "object", "properties": {"item_id": {"type": "string"},
                                                       "qty": {"type": "integer", "minimum": 1}},
                      "required": ["item_id", "qty"]}},
    {"name": "remove_from_cart", "description": "Remove an item from the cart entirely.",
     "input_schema": {"type": "object", "properties": {"item_id": {"type": "string"}}, "required": ["item_id"]}},
    {"name": "view_cart", "description": "Show cart lines and item subtotal.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "submit_cart",
     "description": "Terminal. Call once the cart in the session is final and verified. Ends the task.",
     "input_schema": {"type": "object", "properties": {"summary": {"type": "string",
                      "description": "Short summary for the customer: store, subtotal, ETA, how constraints are met."}},
                      "required": ["summary"]}},
    {"name": "ask_clarifying_question",
     "description": "Terminal. Ask the customer ONE question instead of building a cart. Clears the cart. "
                    "Use when essential info is missing, the request contradicts itself, or it cannot be satisfied.",
     "input_schema": {"type": "object", "properties": {"question": {"type": "string"},
                      "reason": {"type": "string", "description": "Why the question is needed."}},
                      "required": ["question", "reason"]}},
]

def _opt(args: dict, key: str, typ, default=None):
    v = args.get(key, default)
    if v is not None and not isinstance(v, typ):
        raise ValueError(f"'{key}' must be {typ.__name__ if isinstance(typ, type) else typ}")
    return v


def _req(args: dict, key: str, typ):
    if key not in args:
        raise ValueError(f"missing required argument '{key}'")
    return _opt(args, key, typ)


def _dispatch(name: str, args, tools):
    if not isinstance(args, dict):
        raise ValueError("tool input must be an object")
    if name == "list_stores":
        return tools.list_stores()
    if name == "search_items":
        filters = _opt(args, "filters", dict)
        if filters:
            if filters.get("category") not in (None, *CATEGORIES):
                raise ValueError(f"category must be one of {CATEGORIES}")
            bad = [t for t in (filters.get("dietary_tags") or []) if t not in DIETS]
            if bad:
                raise ValueError(f"unknown dietary tags {bad}; valid: {DIETS}")
        return tools.search_items(_req(args, "query", str), store_id=_opt(args, "store_id", str),
                                  filters=filters, limit=min(_opt(args, "limit", int, 20), 50))
    if name == "get_item":
        r = tools.get_item(_req(args, "item_id", str))
        return r if r is not None else {"error": "item not found"}
    if name == "get_delivery_eta":
        return {"eta_minutes": tools.get_delivery_eta(_req(args, "store_id", str), _req(args, "address", str))}
    if name == "add_to_cart":
        qty = _req(args, "qty", int)
        if isinstance(qty, bool) or qty < 1:
            raise ValueError("qty must be an integer >= 1")
        return tools.add_to_cart(_req(args, "item_id", str), qty)
    if name == "remove_from_cart":
        return tools.remove_from_cart(_req(args, "item_id", str))
    if name == "view_cart":
        return tools.view_cart()
    raise ValueError(f"unknown tool '{name}'")


def _first_message(request: dict) -> str:
    return (f"Request: {request['text']}\n"
            f"Delivery address: {request['address']}\n"
            f"Current time (now): {request['now']}")


def run(request: dict, tools, client=None) -> dict:
    llm = LLM(client)
    try:
        return _loop(request, tools, llm)
    except Exception as e:  # keep the spend visible even when a call fails (auth, 4xx, exhausted retries)
        return {"type": "error", "note": f"{type(e).__name__}: {e}"[:300],
                "usage": {**llm.usage(), "turns": len(llm.calls)}}


def _loop(request: dict, tools, llm: LLM) -> dict:
    t0 = time.time()
    messages = [{"role": "user", "content": _first_message(request)}]
    turns = 0
    nudged = False
    terminal_names = ("submit_cart", "ask_clarifying_question")

    def done(result: dict, note=None) -> dict:
        result["usage"] = llm.usage()
        result["usage"]["turns"] = turns
        if note:
            result["note"] = result.get("note", note)
        return result

    while turns < MAX_TURNS:
        remaining = TIME_BUDGET_S - (time.time() - t0)
        if remaining <= 0:
            return done({"type": "error", "note": "time_budget"})
        turns += 1
        resp = llm.create(timeout=min(60, max(5, remaining)), model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT, tools=TOOLS,
                          messages=messages, output_config={"effort": EFFORT},
                          cache_control={"type": "ephemeral"})
        stop = resp.stop_reason
        if stop == "refusal":
            return done({"type": "error", "note": "refusal"})
        if stop == "max_tokens":
            return done({"type": "error", "note": "max_tokens"})

        # Keep the assistant turn unchanged (preserves thinking blocks).
        messages.append({"role": "assistant", "content": resp.content})
        uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]

        if stop == "pause_turn" and not uses:
            continue
        if not uses:
            if stop == "end_turn" or stop == "stop_sequence":
                # Never infer cart/clarify from free text: demand a terminal tool, once.
                if nudged:
                    return done({"type": "error", "note": "no_terminal_tool"})
                nudged = True
                messages.append({"role": "user", "content": NUDGE})
                continue
            return done({"type": "error", "note": f"unexpected_stop:{stop}"})

        # Run every non-terminal tool first (in order), then honor the FIRST terminal tool.
        results = []
        for b in uses:
            if b.name in terminal_names:
                continue
            try:
                out = _dispatch(b.name, b.input, tools)
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out)})
            except Exception as e:  # bad input / unknown tool / tool crash -> let the model recover
                results.append({"type": "tool_result", "tool_use_id": b.id, "is_error": True,
                                "content": f"{type(e).__name__}: {e}"})
        term = next((b for b in uses if b.name in terminal_names), None)
        if term is not None:  # no further API call, so no tool_results needed
            if term.name == "submit_cart":
                return done({"type": "cart"})
            tools.cart.clear()  # never leave a draft cart behind when asking
            q = (term.input or {}).get("question") if isinstance(term.input, dict) else None
            return done({"type": "clarify", "question": q or "Could you tell me more about what you need?"})
        messages.append({"role": "user", "content": results})
    return done({"type": "error", "note": "turn_limit"})
