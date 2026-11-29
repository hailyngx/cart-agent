"""Generate the mock catalog and store/ETA tables. Deterministic (fixed seed).

Run: python3 data/make_catalog.py   ->  data/catalog.json, data/stores.json
"""
from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).parent
ALL = ["vegan", "vegetarian", "gluten_free", "dairy_free", "nut_free"]
VEGAN = ALL  # vegan items here are also veg/gf/df/nf unless listed otherwise

# (name, category, servings, dietary_tags, base_price)
TEMPLATES = [
    # mains
    ("Rotisserie Chicken", "main", 4, ["gluten_free", "dairy_free", "nut_free"], 12.99),
    ("Chicken Alfredo Tray", "main", 4, ["nut_free"], 18.99),
    ("Beef Lasagna", "main", 6, ["nut_free"], 24.99),
    ("Veggie Lasagna", "main", 6, ["vegetarian", "nut_free"], 22.99),
    ("Margherita Pizza", "main", 3, ["vegetarian", "nut_free"], 13.99),
    ("Pepperoni Pizza", "main", 3, ["nut_free"], 14.99),
    ("Gluten-Free Cheese Pizza", "main", 3, ["vegetarian", "gluten_free", "nut_free"], 16.99),
    ("Tofu Pad Thai", "main", 2, ["vegan", "vegetarian", "dairy_free", "gluten_free"], 11.99),
    ("Chickpea Curry", "main", 3, VEGAN, 13.49),
    ("Black Bean Burrito", "main", 1, ["vegetarian", "nut_free"], 8.99),
    ("Steak Burrito", "main", 1, ["nut_free"], 10.99),
    ("Salmon Fillet Meal", "main", 2, ["gluten_free", "dairy_free", "nut_free"], 19.99),
    ("Mac and Cheese Tray", "main", 4, ["vegetarian", "nut_free"], 12.49),
    ("Vegan Buddha Bowl", "main", 1, ["vegan", "vegetarian", "dairy_free", "gluten_free"], 10.99),
    ("Turkey Sandwich", "main", 1, ["dairy_free", "nut_free"], 7.49),
    ("Caprese Sandwich", "main", 1, ["vegetarian", "nut_free"], 7.99),
    ("Pesto Pasta", "main", 3, ["vegetarian"], 12.99),
    ("Lentil Soup Quart", "main", 3, VEGAN, 8.99),
    ("Chicken Tikka Masala", "main", 3, ["gluten_free", "nut_free"], 15.99),
    ("Sushi Platter", "main", 2, ["dairy_free", "nut_free"], 21.99),
    ("Frozen Veggie Burgers 4pk", "main", 4, ["vegan", "vegetarian", "dairy_free", "nut_free"], 7.99),
    ("Frozen Cheese Pizza", "main", 3, ["vegetarian", "nut_free"], 6.99),
    ("Instant Ramen Cup", "main", 1, ["dairy_free", "nut_free"], 2.49),
    # sides
    ("Caesar Salad", "side", 4, ["nut_free"], 6.99),
    ("Garden Salad", "side", 4, VEGAN, 5.99),
    ("Garlic Bread", "side", 4, ["vegetarian", "nut_free"], 4.49),
    ("Roasted Vegetables", "side", 4, VEGAN, 7.99),
    ("Hummus and Pita", "side", 4, ["vegan", "vegetarian", "dairy_free", "nut_free"], 5.49),
    ("Mashed Potatoes", "side", 4, ["vegetarian", "gluten_free", "nut_free"], 5.99),
    # drinks
    ("Sparkling Water 6pk", "drink", 6, VEGAN, 4.99),
    ("Cola 2L", "drink", 6, VEGAN, 2.99),
    ("Orange Juice", "drink", 6, VEGAN, 4.49),
    ("Oat Milk", "drink", 4, ["vegan", "vegetarian", "dairy_free", "nut_free"], 3.99),
    ("Lemonade 1gal", "drink", 8, VEGAN, 5.49),
    # desserts
    ("Chocolate Chip Cookies", "dessert", 12, ["vegetarian"], 4.99),
    ("Vegan Brownies", "dessert", 6, ["vegan", "vegetarian", "dairy_free", "nut_free"], 6.49),
    ("Cheesecake", "dessert", 8, ["vegetarian", "nut_free"], 12.99),
    ("Fruit Cup", "dessert", 1, VEGAN, 2.99),
    ("Vanilla Ice Cream Pint", "dessert", 4, ["vegetarian", "gluten_free", "nut_free"], 5.49),
    # snacks
    ("Tortilla Chips", "snack", 6, VEGAN, 3.49),
    ("Salsa", "snack", 6, VEGAN, 3.99),
    ("Mixed Nuts", "snack", 8, ["vegan", "vegetarian", "dairy_free", "gluten_free"], 7.99),
    ("Popcorn", "snack", 4, VEGAN, 2.99),
    ("Cheese Platter", "snack", 8, ["vegetarian", "gluten_free", "nut_free"], 16.99),
    # produce
    ("Bananas", "produce", 6, VEGAN, 1.99),
    ("Apples 3lb", "produce", 8, VEGAN, 4.99),
    ("Avocados 4ct", "produce", 4, VEGAN, 5.99),
    ("Baby Spinach", "produce", 4, VEGAN, 3.49),
    ("Strawberries", "produce", 4, VEGAN, 4.49),
    # pantry
    ("Spaghetti", "pantry", 8, ["vegan", "vegetarian", "dairy_free", "nut_free"], 1.79),
    ("Marinara Sauce", "pantry", 6, VEGAN, 3.49),
    ("Rice 2lb", "pantry", 10, VEGAN, 2.99),
    ("Peanut Butter", "pantry", 16, ["vegan", "vegetarian", "dairy_free", "gluten_free"], 3.99),
    ("Gluten-Free Pasta", "pantry", 6, VEGAN, 3.29),
    ("Olive Oil", "pantry", 30, VEGAN, 8.99),
]

PREPARED_ONLY = {"Tofu Pad Thai", "Vegan Buddha Bowl", "Chickpea Curry", "Sushi Platter"}
CORNER_MAINS = {"Instant Ramen Cup", "Frozen Cheese Pizza", "Pepperoni Pizza",
                "Margherita Pizza", "Turkey Sandwich", "Caprese Sandwich", "Steak Burrito"}
GREEN_BOWL_EXCLUDE = {"Beef Lasagna", "Pepperoni Pizza", "Steak Burrito", "Instant Ramen Cup",
                      "Frozen Cheese Pizza", "Frozen Veggie Burgers 4pk", "Chicken Alfredo Tray"}

STORES = {
    "s1": {"name": "FreshMart", "kind": "grocery", "price_mult": 1.0},
    "s2": {"name": "Green Bowl Kitchen", "kind": "prepared foods", "price_mult": 1.25},
    "s3": {"name": "Corner Market", "kind": "convenience", "price_mult": 1.3},
}
ADDRESSES = {
    "100 Market St": "A",
    "2200 Mission St": "B",
    "800 Sunset Blvd": "C",
    "45 Treasure Island Rd": "D",
}
# minutes; None = store does not deliver to that zone
ETA = {
    "s1": {"A": 40, "B": 50, "C": 70, "D": 95},
    "s2": {"A": 30, "B": 45, "C": 60, "D": 80},
    "s3": {"A": 15, "B": 20, "C": 35, "D": None},
}


def price(x: float) -> float:
    return round(int(x) + 0.49 if x % 1 < 0.5 else int(x) + 0.99, 2)


def variants(store: str, tmpl):
    name, cat, serv, tags, base = tmpl
    if store == "s1":
        if name in PREPARED_ONLY:
            return
        if cat == "main":
            yield name, serv, base
            if serv >= 2:
                yield "Family Size " + name, serv * 2, base * 1.7
        elif cat in ("produce", "pantry", "drink", "snack"):
            yield name, serv, base
            yield "Organic " + name, serv, base * 1.3
            yield "Value " + name, serv, base * 0.85
        else:
            yield name, serv, base
    elif store == "s2":
        if name in GREEN_BOWL_EXCLUDE or cat in ("produce", "pantry"):
            return
        yield name, serv, base
        if cat == "main":
            yield "Large " + name, serv * 2, base * 1.8
    elif store == "s3":
        if cat == "main" and name not in CORNER_MAINS:
            return
        if cat == "side" and name not in {"Garden Salad", "Hummus and Pita"}:
            return
        yield name, serv, base


def main() -> None:
    rng = random.Random(42)
    items = []
    for store, meta in STORES.items():
        n = 0
        for tmpl in TEMPLATES:
            for vname, serv, base in variants(store, tmpl):
                n += 1
                items.append({
                    "id": f"{store}-{n:03d}",
                    "store_id": store,
                    "name": vname,
                    "category": tmpl[1],
                    "price": price(base * meta["price_mult"] * rng.uniform(0.95, 1.05)),
                    "servings": serv,
                    "dietary_tags": sorted(tmpl[3]),
                    "in_stock": rng.random() > 0.08,
                })
    (HERE / "catalog.json").write_text(json.dumps(items, indent=1))
    (HERE / "stores.json").write_text(json.dumps(
        {"stores": STORES, "addresses": ADDRESSES, "eta_minutes": ETA}, indent=1))
    by_store = {s: sum(i["store_id"] == s for i in items) for s in STORES}
    print(f"{len(items)} items {by_store}; out of stock: {sum(not i['in_stock'] for i in items)}")


if __name__ == "__main__":
    main()
