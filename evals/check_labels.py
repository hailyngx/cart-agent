"""Sanity-check case labels against the oracle. Run after editing cases.jsonl or the catalog.

Every `expected: cart` case must be satisfiable; every `impossible` case must not be.
Prints budget slack so you can see how tight each case is.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import min_cost_ignoring_budget, solve  # noqa: E402

CASES = Path(__file__).resolve().parent / "cases.jsonl"


def load_cases() -> list:
    return [json.loads(l) for l in CASES.read_text().splitlines() if l.strip()]


def main() -> int:
    bad = 0
    print(f"{'id':<5} {'bucket':<11} {'expected':<8} {'min$':>8} {'budget':>7} {'slack':>7}  store  status")
    for c in load_cases():
        if c["bucket"] == "ambiguous":
            print(f"{c['id']:<5} {c['bucket']:<11} {c['expected']:<8} {'-':>8} {'-':>7} {'-':>7}  -      ok (by policy)")
            continue
        sol = solve(c)
        mc = min_cost_ignoring_budget(c)
        budget = c["constraints"].get("budget")
        feasible = sol is not None
        ok = feasible == (c["expected"] == "cart")
        bad += not ok
        slack = f"{budget - mc:.2f}" if (budget is not None and mc is not None) else "-"
        print(f"{c['id']:<5} {c['bucket']:<11} {c['expected']:<8} {mc if mc is not None else 'none':>8} "
              f"{budget if budget is not None else '-':>7} {slack:>7}  {sol['store_id'] if sol else '-':<6} "
              f"{'ok' if ok else 'LABEL MISMATCH'}")
    print(f"\n{bad} label mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
