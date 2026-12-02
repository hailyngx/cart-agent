# Cart agent

Worked example for [How I Designed an Evaluation Loop That Keeps an Agent's Score Honest](https://haily.yevklnekqt.blog/posts/how-i-run-an-agent/).

A customer describes a meal. The agent returns one store's cart, or asks one question. The number is valid-cart rate, computed by `evals/validator.py`. Read `CLAUDE.md` before changing the agent.

## Setup

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Real runs need `ANTHROPIC_API_KEY` in the environment. A full eval spends money. Smoke three cases before a 40-case run. On Opus 5.5 at medium effort that has been about $0.06 a case.

```bash
.venv/bin/python evals/check_labels.py
.venv/bin/python smoke_test.py
.venv/bin/python evals/run_eval.py --agent trial.agent:run --label "<what changed>"
.venv/bin/python evals/run_eval.py --agent trial.agent:run --trials 3 --workers 8 --label "<claim>"
.venv/bin/python evals/run_eval.py --agent trial.agent:run --ids g01 t06 --no-record
.venv/bin/python evals/run_eval.py --agent evals.baselines:greedy_keyword --label "floor"
.venv/bin/python -m pytest -q
```

## Layout

- `trial/agent.py` is the agent. `run(request, tools)` returns a typed outcome. The cart that gets scored is `tools.cart`.
- `trial/tools.py` is one `ToolSession` per request. `seen_ids` is the grounding set.
- `trial/llm.py` is the only file that calls the model SDK.
- `evals/validator.py`, `evals/cases.jsonl`, `evals/oracle.py`, and `data/` are frozen. If one looks wrong, say so and stop.
- `results/RESULTS.md` is the ablation table. Raw run logs stay local.
- `NOTES.md` is the decision log. Append a line. Do not rewrite one.
- `.claude/agents/` holds the implementer, the skeptic, and the presenter. The presenter edits only `slides/deck.html`, and only after the skeptic has returned a verdict.
- `slides/slide-template/` is the deep-dive layouts. `slides/template.html` is the blank readout. `slides/deck.html` is this run. Arrows move. `N` shows the speaker notes.

The agent is given the request text, the address, and the time. It is not given the labels.
