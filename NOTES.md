# Decision log

Format: `HH:MM | change | result (valid-cart %, $/task, p95) | keep/revert | why`

(rehearsal) | baseline LLM agent: Opus 5.5, effort medium, manual tool loop, 2 terminal tools, auto prompt caching | no paid run yet (no key); 16 unit tests, oracle 100% | keep | simplest agent that fits the contract; model/effort set by env so swaps need no code change
(rehearsal) | skeptic review → fixes: no cart/clarify inferred from free text (one nudge, then error); run same-turn tools before the terminal one; 60s per call + 1 retry under a 90s budget, harness timeout 300s; usage + cache share per row; drop "snack servings" prompt line (taught the validator) | scoring files untouched (git diff 08555ad) | keep | vacuous clarify passes could inflate 16/40 cases; dropped adds deflate; timed-out spend was invisible
(rehearsal) | first paid smoke test: g01 g03 x06, Opus 5.5 medium, 1 worker | 3/3 passed, $0.177 total (~$0.06/case), max 12.9s, 3-5 LLM calls/case, cache-read share ~65%, no notes/timeouts | keep | caching works; full 40-case run est. ~$2.40 (x3 trials ~$7); x06 question cites a price the validator can't check (claims in clarify text aren't graded)
