# Mock Work Trial — "Cart Builder Agent"

*(Mock prompt modeled on the lab's Ask DoorDash work. Not a real DoorDash prompt.)*

## Context
Customers often know their goal ("dinner for 4, one vegetarian, under $60, by 7pm") but not
which items to buy. We want an agent that turns a natural-language request into a ready-to-review
cart from a single store.

## What you're given
- `catalog.json`: 195 grocery and prepared-food items across 3 stores (`data/stores.json` has delivery ETAs by address). Each item has `id`,
  `store_id`, `name`, `category`, `price`, `servings`, `dietary_tags`, and `in_stock`.
- A local Python tools module (`trial/tools.py`, one `ToolSession` per request):
  - `search_items(query, store_id=None, filters=None)`
  - `get_item(item_id)`
  - `get_delivery_eta(store_id, address)`
  - `add_to_cart(item_id, qty)`, `remove_from_cart(item_id)`, `view_cart()`
- `examples.jsonl`: 15 example customer requests. There are no labels.
- An LLM API key with a $50 spend cap. AI coding tools are allowed.

## Your task (9:00–5:00)
1. Build an agent that produces a cart for a request, or asks a clarifying question when it
   truly can't proceed.
2. Show us how you know it works, and how well.
3. 5:00–6:00: present your design, results, and the tradeoffs you made.

## Notes
- We care more about your judgment and evidence than about features.
- We'll run your agent on held-out requests similar to the examples.
- Nothing gets checked out. A cart the customer confirms is the end state.
