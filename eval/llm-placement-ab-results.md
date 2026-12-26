# LLM placement A/B -- mock results (generated)

Mock only: plumbing/gating proof, not real model quality. Fault rates/biases are predeclared assumptions in `eval/llm_placement_ab.py`. Latency is a lower bound.

| arm | rubric/3 answered | rubric abstain=0 | mech | obj | constr | abstain(answerable) | gated abstain | leak/headline | ungrounded | frame max_share (n) | chars | scaffold | calls/task | fallback |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| d_baseline | 3 | 1.5 | 1 | 1 | 1 | 0.5 | 2/2 | 1.2 (4 headlines) | 0.0 | 0.2 (n=5, distinct=5, canned=0) | 391.6 | 2.2 | 0 | 0.0 |
| a_verbalize | 2.8 | 1.4 | 1 | 1 | 0.8 | 0.5 | 2/2 | 1 (3 headlines) | 0.015 | 0.2 (n=5, distinct=5, canned=0) | 291.4 | 1 | 0.417 | 0.1 |
| b_propose | 3 | 1.5 | 1 | 1 | 1 | 0.5 | 2/2 | 0.8 (3 headlines) | 0.022 | 0.2 (n=5, distinct=5, canned=0) | 246 | 0.8 | 0.417 | 0.0 |
| c_critic | 3 | 1.5 | 1 | 1 | 1 | 0.5 | 2/2 | 0.8 (3 headlines) | 0.0 | 0.2 (n=5, distinct=5, canned=0) | 315.2 | 1.4 | 0.417 | 0.0 |
| e_current_sim | 3 | 1.5 | 1 | 1 | 1 | 0.5 | 2/2 | 0.8 (3 headlines) | 0.056 | 0.2 (n=5, distinct=5, canned=0) | 253 | 0.8 | 1.25 | 0.0 |

Per-task headlines and gate decisions: see the JSON beside this file.

Mock added latency (mean ms/task, lower bound only; real model
adds calls x per-call latency): d_baseline 0.007, a_verbalize
0.294, b_propose 0.443, c_critic 5.344, e_current_sim 0.326.
Mind time per task is in the JSON (`mind_seconds`).
