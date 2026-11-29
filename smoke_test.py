"""First paid run: a few cases, one at a time, with full per-case usage.

    ANTHROPIC_API_KEY="$(security find-generic-password -s anthropic-api-key -w)" .venv/bin/python smoke_test.py [ids...]

Checks the skeptic's "what would settle it" list: caching works (cache reads after call 1),
no no_terminal_tool notes, no timeouts or slow cases, and a $ total to compare with the Console.
Writes results/smoke.jsonl (not RESULTS.md: a smoke test isn't an ablation row).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
from run_eval import load_agent, load_cases, run_one  # noqa: E402

def main() -> None:
    ids = sys.argv[1:] or ["g01", "g03", "x06"]
    agent = load_agent("trial.agent:run")
    rows = []
    for case in load_cases(ids):
        r = run_one(agent, case, trial=0, timeout=300)
        rows.append(r)
        u = r.get("usage") or {}
        print(f"\n[{r['id']}] expected={r['expected']} got={r['got']} passed={r['passed']} "
              f"failed={r['failed'] or '-'} note={r.get('note') or '-'} error={r['error'] or '-'}")
        print(f"  turns={u.get('turns')} llm_calls={u.get('llm_calls')} cost=${u.get('cost_usd', 0):.4f} "
              f"latency={r['latency_s']:.1f}s (llm {u.get('llm_latency_s', 0):.1f}s)")
        print(f"  tokens: input={u.get('input_tokens')} output={u.get('output_tokens')} "
              f"cache_read={u.get('cache_read_input_tokens')} cache_write={u.get('cache_creation_input_tokens')}")
        if r["got"] == "cart":
            print(f"  cart: {[(l['name'], l['qty']) for l in r['cart']['items']]} subtotal=${r['cart']['subtotal']}")
        elif r.get("question"):
            print(f"  question: {r['question']}")

    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "smoke.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    tot = sum((r.get("usage") or {}).get("cost_usd", 0) for r in rows)
    print(f"\nTOTAL: {sum(r['passed'] for r in rows)}/{len(rows)} passed, ${tot:.4f}, "
          f"max latency {max(r['latency_s'] for r in rows):.1f}s, "
          f"notes={[r.get('note') for r in rows if r.get('note')]}")


if __name__ == "__main__":  # never runs on import (pytest used to collect this file and spend money)
    main()
