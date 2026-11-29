# DESIGN — Cart Builder Agent

## Problem
Customers describe a goal with constraints: headcount, diet, budget, deadline. Today they turn
that into a cart by hand. The agent must produce a single-store cart that meets every **hard
constraint**, using **only real, in-stock catalog items**. When a request can't be satisfied, or
is too vague to act on, the agent should ask one clarifying question instead of guessing.

## The one success metric
**Valid-cart rate:** the % of eval scenarios that end in the correct outcome, judged by a
**deterministic validator**:
- **Satisfiable requests** (a cart is the right answer): the cart passes all hard checks:
  - total ≤ budget
  - every item matches the dietary constraints
  - all items in stock and from one store
  - ETA ≤ deadline
  - Σ servings ≥ headcount
  - every `item_id` came from a tool result in that session
- **Unsatisfiable or ambiguous requests** (a question is the right answer): the agent asks a
  clarifying question and does not commit a cart.

These are tracked but are *not* the target: $/task, p50/p95 latency, LLM calls per task, and an
LLM-judged "would a customer like this cart" score (spot-checked against my own labels).

## Assumptions
- Budget is item subtotal only. Tax and fees are excluded.
- One store per cart. The agent picks the store.
- `servings` is reliable. "Dinner for 4" means ≥ 4 servings of main-course items.
- Stock and prices don't change during a session.
- English, text only, CLI interface. The address is supplied with each request.
- The held-out set looks like the 15 examples. I'll add edge cases on top.

## Non-goals (today)
- Checkout, payment, promos, substitutions after ordering
- Memory or personalization across sessions
- Multi-store carts, multi-turn negotiation beyond one clarifying question
- UI, voice, images
- Fine-tuning or RL
- Multi-agent orchestration, unless baseline errors show context overload

## Clarifying questions for the interviewer
1. **Which error costs more:** a cart slightly over budget, or a cart that's under budget but
   missing something requested? (This decides validator strictness and the fallback policy.)
2. **Does a clarifying question count as success** on vague requests, or do you want a
   best-guess cart plus stated assumptions?
3. **Are the 15 examples representative of the held-out set?** And may I spend part of the $50
   on a simulated user and an LLM judge?

## Timeboxed plan → 3:30 code freeze
| Time | Work | Exit criterion |
|---|---|---|
| 9:00–9:30 | This doc and the questions | Interviewer has seen it |
| 9:30–10:15 | **Eval set first:** 15 given + 25 written (10 tight-constraint, 8 impossible/conflicting, 7 ambiguous). Deterministic validator. | `run_eval.py` scores a dummy agent |
| 10:15–11:30 | **Baseline:** one agent, tool-calling loop, structured cart output, logging tokens/$/latency per call, turn limit + timeout | Runs end to end on 5 cases |
| 11:30–12:00 | Full eval run | **Baseline row in results table** |
| 12:00–12:30 | Lunch + check-in | Show baseline + plan |
| 12:30–1:30 | **Iteration 1:** expose the validator as a `check_cart` tool so the agent verifies before finishing | New row; one variable changed |
| 1:30–2:30 | **Iteration 2:** chosen from baseline errors. Either a clarification policy, or cheap-model routing for search with the strong model for the final cart | New row |
| 2:30–3:00 | Error analysis: read 15 failures, build a taxonomy, fix the top category | Taxonomy with counts |
| 3:00–3:30 | 3× reruns for variance, README, cleanup | **Freeze at 3:30** |
