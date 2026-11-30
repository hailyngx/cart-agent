| time | run | n×trials | valid-cart % | typical | tight | impossible | ambiguous | $/task | LLM calls | p50 s | p95 s | top failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 14:53 | harness test: oracle_cheat | 40×1 | **100.0** | 100 | 100 | 100 | 100 | 0.0000 | 0.0 | 0.00 | 0.00 | - |
| 14:53 | harness test: always_clarify | 40×1 | **40.0** | 0 | 0 | 100 | 100 | 0.0000 | 0.0 | 0.00 | 0.00 | outcome×24 |
| 14:54 | harness test: hallucinator | 40×1 | **0.0** | 0 | 0 | 0 | 0 | 0.0000 | 0.0 | 0.00 | 0.00 | grounded×24, budget×16, outcome×16 |
| 14:54 | harness test: greedy_keyword | 40×1 | **45.0** | 43 | 50 | 12 | 75 | 0.0000 | 0.0 | 0.00 | 0.00 | outcome×9, must_include×7, must_match×5 |
| 15:37 | baseline: opus-5.5 medium, single agent | 40×1 | **85.0** | 100 | 70 | 62 | 100 | 0.0570 | 4.1 | 10.00 | 16.12 | servings×3, outcome×3 |
| 16:43 | ~~iter1: meal = ready-to-eat mains~~ INVALID (Mac slept mid-run → 36 connection errors; $0.47) | 40×1 | ~~10.0~~ | 29 | 0 | 0 | 0 | 0.0118 | 0.7 | 0.47 | 3871.26 | outcome×36 |
| 10:49 | iter1: meal = ready-to-eat mains | 40×1 | **97.5** | 100 | 90 | 100 | 100 | 0.0491 | 3.7 | 8.42 | 11.56 | servings×1 |
