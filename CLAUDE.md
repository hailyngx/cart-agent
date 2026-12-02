# Cart Builder — work trial (mock)

Agent that turns a natural-language food request into a valid single-store cart, or asks one
clarifying question. Problem: `PROMPT.md`. Design, metric and timebox: `DESIGN.md`.

## Commands
```bash
.venv/bin/python evals/check_labels.py                     # verify case labels (run after editing cases or catalog)
.venv/bin/python evals/run_eval.py --agent trial.agent:run --label "<what changed>"          # full eval, 1 trial
.venv/bin/python evals/run_eval.py --agent trial.agent:run --trials 3 --workers 8 --label "<...>"  # for claims
.venv/bin/python evals/run_eval.py --agent trial.agent:run --ids g01 t06 --no-record         # debug a few cases
.venv/bin/python evals/run_eval.py --agent evals.baselines:greedy_keyword --label "floor"    # non-LLM floor
.venv/bin/python -m pytest -q                              # unit tests (if any)
.venv/bin/python data/make_catalog.py                      # regenerate catalog (seeded; don't change casually)
```
Python: `.venv/bin/python` (Python 3.13, `anthropic` SDK; set up with `uv venv --python 3.13 .venv && uv pip install --python .venv/bin/python -r requirements.txt`).
Keep harness code 3.9-compatible (`from __future__ import annotations`, no `match`). Real LLM runs need `ANTHROPIC_API_KEY` in the env, and **every eval run costs money, so check before full or `--trials 3` runs.**

## Layout
- `trial/tools.py`: `ToolSession` (search_items, get_item, get_delivery_eta, add/remove/view cart). It records `seen_ids` for the grounding check.
- `trial/agent.py`: **the agent.** Contract: `run(request, tools) -> {"type": "cart"|"clarify", "question"?, "usage": {"llm_calls", "cost_usd"}}`. The final cart is `tools.cart`.
- `evals/`: `cases.jsonl` (40 labeled), `validator.py` (the one metric), `oracle.py` (label checker only), `run_eval.py`, `baselines.py`.
- `results/RESULTS.md`: one row per eval run. **This is the ablation table for the presentation.**
- `NOTES.md`: decision log. Append-only.

## Rules
- **The metric is valid-cart rate from `evals/validator.py`.** Never edit `validator.py`, `cases.jsonl` or `oracle.py` to make a number go up. If a label looks wrong, say so and stop.
- Agents must never read `constraints`, `expected` or `bucket` from the cases. They get `{id, text, address, now}` only.
- **One change per eval run.** Label runs by what changed. After every run, append to `NOTES.md`: `HH:MM | change | result | keep/revert | why`.
- Every user-visible item must come from a tool result in that session (`grounded` check).
- Log tokens, $ and latency for every LLM call through one client wrapper. Never call the SDK directly from elsewhere.
- Claims in the presentation need `--trials 3`. With n=40, under ~5 points of difference is noise.
- Keep the agent simple until the error analysis justifies more (see Non-goals in DESIGN.md).
- No secrets in code or logs. Read API keys from the environment.

## Subagents
- `implementer` (Opus 5.5, own worktree): give it one scoped change plus the eval command. It returns a diff, the eval row and a branch to merge.
  **Its worktree branches from the last commit on the default branch, so commit before delegating** or it won't see your latest changes.
  Run at most 2 at once, on changes that touch different files.
- `skeptic` (Opus; reads and re-measures, changes no files): give it a claim ("v2 beats v1 because X"). It tries to disprove it from the results files and code.
- `presenter` (Opus; edits only `slides/deck.html`): give it the claim, the skeptic's verdict, and the results row. It does not run until the skeptic has. A number does not go on a slide first.

## Paid runs
- Key per command, never printed: `ANTHROPIC_API_KEY="$(security find-generic-password -s anthropic-api-key -w)" <cmd>`.
- Smoke-test first (`.venv/bin/python smoke_test.py`), state the cost (~$0.06/case on Opus 5.5 medium), keep the machine awake.
- A run with more than 10% infra errors is marked INVALID by the runner. Never report it.

## Gotchas we already paid for
- Mac idle sleep mid-run produced 36 connection errors, and the timeouts never fired. Keep the machine awake.
- `pytest.ini` limits collection to `tests/`; `smoke_test.py` runs only under `__main__` (it used to spend money under plain pytest).
- A passing clarifying question can still state a wrong fact (x01's "$18"). The validator doesn't grade question text.
- The implementer's worktree only sees committed work. Commit before delegating.
