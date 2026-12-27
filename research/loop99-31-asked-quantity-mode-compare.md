# Loop 99 Round 31 — Asked-Quantity Coverage and Mode Comparison

Date: 2026-12-28. Core-generation round. Live defects motivating it:
a grounded task asking "how many kilns?" headlined a checkpoint pace
that recited stated numbers without ever answering the asked unit;
a mode/budget task ("which gives the most repairs?") produced no
comparison at all, and a fresh defect hunt found a mode-maximise
task false-done as a batch split that never consumed the budget,
either cost, or the maximisation. Root cause, verified in code:
nothing represented the asked quantity. Operators fired on whatever
quantity pattern they recognised, ranking was precondition-count,
and the coverage gate checked stated-number presence, not
asked-unit coverage.

## Research

- **Situation model vs direct translation (Kintsch & Greeno 1985,
  Psychological Review 92:109-129; Hegarty, Mayer & Monk 1995,
  Journal of Educational Psychology 87:18-32).** Successful word-
  problem solvers construct a model of the situation — relations
  among quantities plus the missing quantity — before selecting
  operations. Unsuccessful solvers use direct translation: fixate
  on numbers and keywords and move straight to arithmetic, which
  collapses on multi-step and inconsistent problems. Verified this
  round: https://psycnet.apa.org/record/1995-20055-001 and
  https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2021.727761/pdf
  Design rule: parse the unknown (kind, noun, direction) first;
  operator selection and coverage are judged against reaching it.
- **Means-ends analysis (Newell, Shaw & Simon).** Compare current
  state with goal state, pick the most important difference, select
  an operator that reduces that difference type; unmet
  preconditions become subgoals. Here the goal state is "asked
  quantity known, in its unit, inside all stated walls" and
  dimensional analysis (unit cancellation) is the difference table:
  rate x time x good-fraction -> per-unit capacity -> ceil to whole
  units. An operator that does not reduce the asked-unit difference
  is not a headline candidate, however well-formed.
- **Adaptive strategy selection (Payne, Bettman & Johnson 1993,
  The Adaptive Decision Maker; Payne, Johnson & Bettman 1990).**
  People hold a repertoire of decision strategies and select by
  accuracy/effort tradeoff for the task structure: non-compensatory
  pruning (elimination-by-aspects, Tversky 1972; conjunctive
  thresholds) before compensatory comparison. Verified this round:
  https://psycnet.apa.org/record/1993-98283-000 and
  https://ebrary.net/281487/psychology/attribute_based_choice
  Design rule: selection order is lexicographic on asked coverage
  first, then precondition score; stated limits are gates applied
  before any scoring; exact computation is spent where it is cheap
  (2-4 modes, small integer allocations).
- **Satisficing vs maximising (Simon 1955).** First-feasible against
  an aspiration level is right for "enough / at least / can it fit"
  and wrong for "most / best". The asked parse therefore carries
  direction: maximise demands exact optimisation over allocations;
  feasibility demands an exact verdict with shortfall/slack, never
  a relaxed wall.
- **Budget allocation is bounded knapsack.** Benefit/cost density
  ordering is optimal only for the fractional case; with whole
  occasions it strands budget and misses the optimum, and the
  optimum is often a mixed allocation beating either pure mode.
  Exact enumeration over repetition caps is trivially cheap at this
  scale and always correct; the binding constraint (calendar cap
  vs budget) and the leftover are reported as the explanation.

## Mechanism (this round)

- `deep_mind.asked_quantity(task)`: narrow parse of the unknown —
  count_needed ("how many <noun>"), duration ("how long"), choice
  with maximise direction ("which ... most <noun>"), feasibility
  ("can ... deliver N <noun>"), amount ("how much <noun>").
  Abstract asks (how much harm, how many ways) return None.
- Asked-quantity composition operator: yield/loss fractions typed
  ("1 in 6 cracks", "10% spoil", digit and small number-word
  forms); per-unit rate from "N noun in H hours" (the rate
  denominator is never the delivery horizon), "N noun per hour",
  or "each X verbs N noun an hour"; demand is the stated total of
  the produced noun, plural variants included. Count: per-unit
  good capacity over the stated horizon, ceil to whole units,
  shortfall with one less named. Duration: net rate after loss
  sets the time. Feasibility: stated units x rate x hours x
  good-fraction against the target, exact shortfall in unit-hours
  when infeasible. Wording is assembled from the steps that ran
  and the binding constraint, so different numbers read
  differently; `derived` carries `asked_value/asked_unit/
  asked_rule` plus the consumed quantities.
- Mode-compare operator for unnamed modes: segments split on
  "or"/";", each mode typed by its own cost-per-occasion and
  yield-per-occasion from the task text, weekday recurrence caps
  over a stated horizon ("a month" counted as 4 weeks with the
  assumption named in the text, never hidden), exact bounded
  enumeration including mixed allocations, margin over the best
  pure mode, leftover, and which constraint binds.
- Coverage gate: `_idea_anchor_gate` gains an asked-quantity axis.
  When the task asks a quantity with stated numbers, the headline
  must state a value in the asked unit (number beside the asked
  noun), a duration value, or an exact feasibility verdict;
  otherwise it fails with `asked-quantity:<noun>`, which flows into
  the honest low-confidence reason. Echoing stated numbers no
  longer passes a quantity ask.
- Selection: operator ranking is lexicographic
  `(asked_covered, score)` when an asked parse exists.
- API additive only: `inner_state.asked_quantity` on both result
  paths; `operators[].derived.asked_*`. No field removed/retyped.
  No LLM inside, no new ML component, English-only, 25 root .py
  files unchanged (all inside deep_mind.py / task_engine.py).

## Honest limits

- Count composition needs rate + demand + horizon (days x
  hours/day); a missing relation abstains honestly rather than
  inventing it, but the abstention does not yet name the exact
  missing relation in all shapes.
- Mode comparison covers cost/yield-per-occasion modes under a
  budget; multi-attribute unnamed modes without a stated objective
  still abstain (Pareto surfacing is designed in the Track B brief,
  not built), and satisficing allocation ("at least N, cheapest")
  is not built yet.
- Capacity-per-unit count asks ("each bus carries 40, how many
  buses") rely on the existing batch operator and the gate; the
  asked-value marking for that shape is not wired.
- Imagine simulation fragments and full-tier latency remain open;
  the strict grade does not move on this round alone.
