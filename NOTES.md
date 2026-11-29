# Decision log

Format: `HH:MM | change | result (valid-cart %, $/task, p95) | keep/revert | why`

(rehearsal) | baseline LLM agent: Opus 5.5, effort medium, manual tool loop, 2 terminal tools, auto prompt caching | no paid run yet (no key); 16 unit tests, oracle 100% | keep | simplest agent that fits the contract; model/effort set by env so swaps need no code change
(rehearsal) | skeptic review → fixes: no cart/clarify inferred from free text (one nudge, then error); run same-turn tools before the terminal one; 60s per call + 1 retry under a 90s budget, harness timeout 300s; usage + cache share per row; drop "snack servings" prompt line (taught the validator) | scoring files untouched (git diff 08555ad) | keep | vacuous clarify passes could inflate 16/40 cases; dropped adds deflate; timed-out spend was invisible
