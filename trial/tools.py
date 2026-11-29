"""Tools the agent may call. One ToolSession per request.

The session records every item id returned by search_items / get_item, so the validator can
check grounding (the agent may only put items in the cart that it has actually seen).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

DATA = Path(__file__).resolve().parent.parent / "data"
CATALOG = json.loads((DATA / "catalog.json").read_text())
CATALOG_BY_ID = {i["id"]: i for i in CATALOG}
STORE_META = json.loads((DATA / "stores.json").read_text())


def _tokens(s: str) -> set:
    return set(re.findall(r"[a-z0-9]+", s.lower().replace("-", " ")))


class ToolSession:
    def __init__(self) -> None:
        self.cart: dict = {}           # item_id -> qty
        self.seen_ids: set = set()     # ids returned to the agent by a tool
        self.calls: list = []          # (tool name, args) log

    # ---- read tools -------------------------------------------------------------
    def list_stores(self) -> list:
        self.calls.append(("list_stores", {}))
        return [{"store_id": k, **v} for k, v in STORE_META["stores"].items()]

    def search_items(self, query: str, store_id: Optional[str] = None,
                     filters: Optional[dict] = None, limit: int = 20) -> list:
        """filters: {category, dietary_tags: [all required], max_price, in_stock_only}"""
        self.calls.append(("search_items", {"query": query, "store_id": store_id, "filters": filters}))
        f = filters or {}
        q = _tokens(query or "")
        hits = []
        for it in CATALOG:
            if store_id and it["store_id"] != store_id:
                continue
            if f.get("category") and it["category"] != f["category"]:
                continue
            if f.get("dietary_tags") and not set(f["dietary_tags"]) <= set(it["dietary_tags"]):
                continue
            if f.get("max_price") is not None and it["price"] > f["max_price"]:
                continue
            if f.get("in_stock_only") and not it["in_stock"]:
                continue
            text = _tokens(f"{it['name']} {it['category']} {' '.join(it['dietary_tags'])}")
            score = len(q & text) if q else 1
            if score:
                hits.append((-score, it["price"], it))
        hits.sort(key=lambda h: (h[0], h[1]))
        out = [dict(h[2]) for h in hits[:limit]]
        self.seen_ids.update(i["id"] for i in out)
        return out

    def get_item(self, item_id: str) -> Optional[dict]:
        self.calls.append(("get_item", {"item_id": item_id}))
        it = CATALOG_BY_ID.get(item_id)
        if it:
            self.seen_ids.add(item_id)
            return dict(it)
        return None

    def get_delivery_eta(self, store_id: str, address: str) -> Optional[int]:
        """Minutes from now, or None if the store does not deliver there."""
        self.calls.append(("get_delivery_eta", {"store_id": store_id, "address": address}))
        zone = STORE_META["addresses"].get(address)
        if zone is None or store_id not in STORE_META["eta_minutes"]:
            return None
        return STORE_META["eta_minutes"][store_id][zone]

    # ---- cart tools -------------------------------------------------------------
    def add_to_cart(self, item_id: str, qty: int = 1) -> dict:
        self.calls.append(("add_to_cart", {"item_id": item_id, "qty": qty}))
        if item_id not in CATALOG_BY_ID:
            return {"ok": False, "error": f"unknown item_id {item_id}"}
        if qty < 1:
            return {"ok": False, "error": "qty must be >= 1"}
        self.cart[item_id] = self.cart.get(item_id, 0) + qty
        return {"ok": True, "cart": self.view_cart(_log=False)}

    def remove_from_cart(self, item_id: str) -> dict:
        self.calls.append(("remove_from_cart", {"item_id": item_id}))
        self.cart.pop(item_id, None)
        return {"ok": True, "cart": self.view_cart(_log=False)}

    def view_cart(self, _log: bool = True) -> dict:
        if _log:
            self.calls.append(("view_cart", {}))
        lines = [{"item_id": k, "name": CATALOG_BY_ID[k]["name"], "qty": q,
                  "line_total": round(CATALOG_BY_ID[k]["price"] * q, 2)} for k, q in self.cart.items()]
        return {"items": lines, "subtotal": round(sum(l["line_total"] for l in lines), 2)}
