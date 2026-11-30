"""Run an agent over the eval set and score it.

    python3 evals/run_eval.py --agent evals.baselines:greedy_keyword --label "greedy baseline"
    python3 evals/run_eval.py --agent trial.agent:run --trials 3 --workers 8 --label "v1 llm agent"

Agent contract:
    fn(request: dict, tools: ToolSession) -> {"type": "cart" | "clarify",
                                              "question": str (if clarify),
                                              "usage": {"llm_calls": int, "cost_usd": float}}
    request = {"id", "text", "address", "now"}    # never the hidden constraints
The final cart is whatever is in tools.cart when the agent returns.

Writes results/<timestamp>_<label>.jsonl (per case) and appends a row to results/RESULTS.md.
--no-record writes nothing (used by the read-only skeptic agent).
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
from trial.tools import ToolSession  # noqa: E402
from validator import validate  # noqa: E402

CASES = ROOT / "evals" / "cases.jsonl"
RESULTS = ROOT / "results"


def load_cases(ids=None, buckets=None) -> list:
    cases = [json.loads(l) for l in CASES.read_text().splitlines() if l.strip()]
    if ids:
        cases = [c for c in cases if c["id"] in ids]
    if buckets:
        cases = [c for c in cases if c["bucket"] in buckets]
    return cases


def load_agent(spec: str):
    mod, fn = spec.split(":")
    return getattr(importlib.import_module(mod), fn)


def run_one(agent, case: dict, trial: int, timeout: float) -> dict:
    tools = ToolSession()
    request = {k: case[k] for k in ("id", "text", "address", "now")}
    t0 = time.time()
    error = None
    ex = ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(agent, request, tools)
    try:
        result = fut.result(timeout=timeout) or {}
    except FutTimeout:  # don't wait on a hung agent; mark it and move on
        result, error = {"type": "timeout"}, "timeout"
    except Exception as e:  # agent crash counts as a failure, not a harness crash
        result, error = {"type": "error"}, f"{type(e).__name__}: {e}"
    finally:
        ex.shutdown(wait=False)
    latency = time.time() - t0
    if error is None and result.get("type") in ("error", "timeout"):
        error = result.get("note") or result["type"]  # agent-reported failure (refusal, turn_limit, auth, ...)
    v = validate(case, result, tools)
    usage = result.get("usage", {}) or {}
    return {
        "id": case["id"], "bucket": case["bucket"], "trial": trial, "expected": case["expected"],
        "got": result.get("type"), "passed": v["passed"], "failed": v["failed"], "checks": v["checks"],
        "question": result.get("question"), "cart": tools.view_cart(_log=False), "store_ids":
            sorted({i.split("-")[0] for i in tools.cart}), "tool_calls": len(tools.calls),
        "llm_calls": usage.get("llm_calls", 0), "cost_usd": usage.get("cost_usd", 0.0),
        "usage": usage, "note": result.get("note"),
        "latency_s": round(latency, 3), "error": error,
        "config": {k: os.environ.get(k) for k in ("CART_MODEL", "CART_EFFORT", "CART_MAX_TURNS", "CART_TIME_BUDGET_S")},
    }


def pct(xs, p):
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def summarize(rows: list, trials: int) -> dict:
    by_trial = defaultdict(list)
    for r in rows:
        by_trial[r["trial"]].append(r["passed"])
    rates = [100 * sum(v) / len(v) for v in by_trial.values()]
    buckets = defaultdict(list)
    for r in rows:
        buckets[r["bucket"]].append(r["passed"])
    fails = Counter(f for r in rows for f in r["failed"])
    cr = sum((r.get("usage") or {}).get("cache_read_input_tokens", 0) for r in rows)
    denom = sum((r.get("usage") or {}).get(k, 0) for r in rows
                for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return {
        "cache_read_share": 100 * cr / denom if denom else 0,
        "n_cases": len(rows) // trials, "trials": trials,
        "valid_rate": statistics.mean(rates), "valid_std": statistics.pstdev(rates) if len(rates) > 1 else 0.0,
        "by_bucket": {b: 100 * sum(v) / len(v) for b, v in sorted(buckets.items())},
        "fail_counts": dict(fails.most_common()),
        "cost_per_task": statistics.mean(r["cost_usd"] for r in rows),
        "llm_calls": statistics.mean(r["llm_calls"] for r in rows),
        "p50_s": pct([r["latency_s"] for r in rows], 50), "p95_s": pct([r["latency_s"] for r in rows], 95),
        "errors": sum(1 for r in rows if r["error"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True, help="module:function, e.g. evals.baselines:greedy_keyword")
    ap.add_argument("--label", default=None)
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--workers", type=int, default=1)
    # 300 = worst case of the agent's 90s soft budget plus 2 attempts x 60s on the last call (270s), so the
    # harness never abandons a thread that is still spending.
    ap.add_argument("--timeout", type=float, default=300)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--buckets", nargs="*", choices=["typical", "tight", "impossible", "ambiguous"])
    ap.add_argument("--no-record", action="store_true", help="write nothing (no jsonl, no RESULTS.md row)")
    a = ap.parse_args()

    agent = load_agent(a.agent)
    cases = load_cases(a.ids, a.buckets)
    jobs = [(c, t) for t in range(a.trials) for c in cases]
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(lambda j: run_one(agent, j[0], j[1], a.timeout), jobs))

    s = summarize(rows, a.trials)
    label = (a.label or a.agent) + f" [model={os.environ.get('CART_MODEL', 'default')}, effort={os.environ.get('CART_EFFORT', 'default')}, workers={a.workers}]"
    RESULTS.mkdir(exist_ok=True)
    stamp = time.strftime("%H%M%S")
    slug = "".join(ch if ch.isalnum() else "_" for ch in label)[:40]
    if not a.no_record:
        (RESULTS / f"{stamp}_{slug}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    print(f"\n== {label}  ({s['n_cases']} cases x {s['trials']} trials)")
    print(f"VALID-CART RATE: {s['valid_rate']:.1f}%" + (f"  (±{s['valid_std']:.1f} across trials)" if a.trials > 1 else ""))
    print("by bucket:   " + "  ".join(f"{b} {v:.0f}%" for b, v in s["by_bucket"].items()))
    print(f"cost/task ${s['cost_per_task']:.4f}   llm calls/task {s['llm_calls']:.1f}   "
          f"cache-read {s['cache_read_share']:.0f}%   latency p50 {s['p50_s']:.2f}s p95 {s['p95_s']:.2f}s   errors/timeouts {s['errors']}")
    print("failed checks: " + (", ".join(f"{k} x{v}" for k, v in s["fail_counts"].items()) or "none"))
    failing = sorted({r["id"] for r in rows if not r["passed"]})
    print("failing cases: " + (" ".join(failing) or "none"))

    infra = sum(1 for r in rows if r["error"] and any(k in r["error"] for k in ("Connection", "timeout", "Timeout", "Overloaded", "RateLimit", "InternalServer")))
    invalid = infra > 0.1 * len(rows)
    if invalid:  # infra failures are not agent failures: don't let them pose as a score
        print(f"\n!! INVALID RUN: {infra}/{len(rows)} infrastructure errors (network/timeout/overload). Re-run; don't report this score.")
        label = f"INVALID ({infra} infra errors): {label}"
    if not a.no_record:
        table = RESULTS / "RESULTS.md"
        if not table.exists():
            table.write_text("| time | run | n×trials | valid-cart % | typical | tight | impossible | ambiguous "
                             "| $/task | LLM calls | p50 s | p95 s | top failures |\n"
                             "|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
        b = s["by_bucket"]
        std = f" ±{s['valid_std']:.1f}" if a.trials > 1 else ""
        top = ", ".join(f"{k}×{v}" for k, v in list(s["fail_counts"].items())[:3]) or "-"
        with table.open("a") as f:
            f.write(f"| {time.strftime('%H:%M')} | {label} | {s['n_cases']}×{s['trials']} | "
                    f"**{s['valid_rate']:.1f}**{std} | "
                    + " | ".join(f"{b.get(k, float('nan')):.0f}" for k in ("typical", "tight", "impossible", "ambiguous"))
                    + f" | {s['cost_per_task']:.4f} | {s['llm_calls']:.1f} | {s['p50_s']:.2f} | {s['p95_s']:.2f} | {top} |\n")


if __name__ == "__main__":
    main()
