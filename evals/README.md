# Eval set — Cart Builder Agent

**Metric:** valid-cart rate, scored by a deterministic validator. Cost per task, LLM calls, and p50/p95 latency are tracked alongside it.

## Files
| File | What it is |
|---|---|
| `cases.jsonl` | 40 labeled cases: 15 given + 25 written. Each has a request, a hidden `constraints` block, and an expected outcome (`cart` or `clarify`). |
| `validator.py` | Pass/fail per check, with **eligibility** (a check that doesn't apply is `None`, so it can't pass trivially). |
| `oracle.py` | Exact min-cost solver over the hidden constraints. Used only to verify labels. It is not an agent. |
| `check_labels.py` | Proves every `cart` case is satisfiable and every `impossible` case isn't, and shows the budget slack. |
| `run_eval.py` | Runs an agent over the cases (supports trials and workers), prints a summary, and appends a row to `results/RESULTS.md`. |
| `baselines.py` | Agents that test the harness itself, plus a non-LLM floor. |

## Case mix
| Bucket | n | Expected | What it tests |
|---|---|---|---|
| typical | 14 | cart | The given examples. Per-person diets, must-haves, deadlines. |
| tight | 10 | cart | Near-minimum budgets, deadlines right at the cutoff, store restrictions, nut traps (pad thai), an out-of-stock trap (rotisserie chicken), an address one store can't deliver to. |
| impossible | 8 | clarify | Budget too low, no store fast enough, diet impossible at the reachable stores, nut-free pesto, vegan cheesecake. |
| ambiguous | 8 | clarify | No headcount, conflicting asks (vegan + chicken; gluten-free + garlic bread), "the usual" (no memory). |

## Harness self-tests (all behave as designed)
| Agent | Valid-cart % | Why this result proves something |
|---|---|---|
| `oracle_cheat` | 100 | Labels and validator agree. |
| `always_clarify` | 40 | Equals the clarify share, so refusing isn't rewarded beyond it. **Always read the per-bucket split.** |
| `hallucinator` | 0 | The grounding check fires on items the agent never looked up. |
| `greedy_keyword` | 45 | The honest floor. It fails deadlines, must-haves, snack/pantry meals, and conflicts. |

## Commands
```bash
python3 evals/check_labels.py
python3 evals/run_eval.py --agent evals.baselines:greedy_keyword --label "greedy floor"
python3 evals/run_eval.py --agent trial.agent:run --trials 3 --workers 8 --label "v1"
```

## Known limits (say these in the presentation)
- The validator checks **validity**, not **quality**. The cheapest valid cart can be veggie burgers for everyone. A calibrated LLM judge for "would a customer like this" is the next layer.
- The 40% clarify share means a refusing agent scores 40%. Report the cart and clarify buckets separately.
- Ambiguous labels encode a **policy** (ask, don't guess). That's interviewer question #2 in DESIGN.md.
- n=40: a ~5-point difference is within noise. Use `--trials 3` and the reported ±.
