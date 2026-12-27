# Loop99 round 41 — Incumbent inversion wave 0, net-flow ledger, mechanism-ask gate

## Defects (live defect hunt 2026-12-28 04:40 IST, build 53a9755)
1. Grounded-walls core probe regressed to false-done: peach crates
   with rope/pulley/sled/planks returned deadline-sequencing at
   confidence 0.68 in 0.42s — required pace restated, zero stated
   resources used, walls appended as "inside ..." clauses.
   Wall-append is not wall-handling; a pace is not a mechanism.
2. Silent wrong answer in the stated-quantity ledger (Track B,
   reproduced locally): a parsed inflow was stored and never
   read, so cover used gross outflow; and flow signing used a
   first-match 70-character lookback that crossed clause
   boundaries, signing both flows inflow when the inflow clause
   came first ("trucks add 90 an hour and the mill uses 130 an
   hour" produced no ledger verdict at all). Also "an hour" was
   not a flow period at all.
3. Abstention latency median ~5.6s with non-actionable reasons:
   the honest reject was composed only after the full pipeline,
   as a word list or monitor telemetry, naming no missing piece.

## Research basis
- Anytime algorithms and monitored stopping (Hansen &
  Zilberstein 2001, Artificial Intelligence 126:139-157): an
  anytime algorithm can be stopped at any time and returns its
  current solution; quality should improve with computation.
  Meta-level control either allocates time in advance (fixed
  allocation) or monitors progress and decides at run time;
  monitoring handles variance better. Horvitz's expected value
  of computation: run a stage only if expected improvement in
  decision quality beats its cost.
  http://www.cs.cmu.edu/~eugene/refs/f-thesis/Hansen-zilberstein-01.pdf
- Svegliato, Wray & Zilberstein (IJCAI-18): online performance
  prediction for meta-level control; stopping conditions from
  observed progress, not a fixed budget alone.
  https://www.ijcai.org/proceedings/2018/0208.pdf
- Search termination is failure-driven (Harbison, Davelaar &
  Dougherty): retrieval-failure count fits stopping better
  than total time; an empty wave is evidence. Nelson & Narens
  (1990): monitoring (feeling of knowing) is useful only when
  control acts on it — initiate, continue, or terminate search.
- Stock-flow reasoning is net accumulation (Cronin, Gonzalez &
  Sterman 2009): people systematically use gross flows or
  correlation heuristics instead of integrating inflow minus
  outflow; the identity is end = stock + (in - out) x horizon.
  A ledger that reads only outflow encodes exactly that error.
- Means-ends relevance (Newell & Simon): an operator is chosen
  because it reduces the detected difference. A how-mechanism
  question's difference is "what arrangement of these resources
  works"; pace operators reduce a scheduling difference the
  task did not ask about.
- Chow (1970) reject pricing: a reject's cost includes its
  latency and its reason quality; a cheap, specific reject is
  what makes the honest operating point sustainable.

## Mechanisms implemented
1. Net-flow ledger (`deep_mind.stated_quantity_ledger`): flow
   signing by the NEAREST governing verb inside its own clause
   (clause-bounded lookback, passive post-verbs recognised),
   "an hour" accepted as a period, every signed flow of the
   stock noun summed into gross out / inflow / net out.
   Cover and horizon need use the net rate; inflow >= outflow
   returns "does not run down while those flows hold" with the
   net gain and the flip condition; an unsigned same-noun flow
   abstains naming the missing direction instead of guessing.
   Derived ledger fields gross_out_per_day / inflow_per_day /
   net_out_per_day are additive.
2. Mechanism-ask gate (`operator_candidates`): how-mechanism
   ask + stated walls/resources + no schedule ask suppresses
   deadline-sequencing and checkpoint-feedback (recorded in
   suppressed_operators). A genuine schedule ask
   (sequenced/schedule/pace/rate/checkpoint named) keeps them.
3. Incumbent inversion phase 1 (`task_engine`): `_Deadline`
   gains incumbent/waves/exit_reason/reserve_s and publishes
   them compactly (counts/categories only). Wave 0
   `_abstention_incumbent` composes the honest abstention from
   cheap signals (asked quantity, stated quantities, partial
   operator structure, grounded fraction, unknown terms) with
   category + exact missing piece in the task's own terms,
   before graph/semantic/synthesis run. Stage-1 fast exit is
   conjunction-only (no partial structure, no asked quantity,
   grounded fraction < 0.25, unknown terms present, known
   ratio < 0.65) so familiar-cue tasks still deliberate.
   Full-pipeline abstentions now carry an additive
   `abstention` field (category/missing/grounded_fraction/
   partial_operators) beside the reason.

## Honest limits
Wave gates over the existing pipeline stages (failure stopping
after two empty waves, hard-deadline return, bookkeeping after
decision) are not yet wired; familiar-cue abstentions still pay
full pipeline latency this round. Determined-quantity coverage
(capacity-vs-demand, reserve-then-split, feasible interval,
sequential yield) remains the next brief. Strict grade stays
~60-63/100 until live evidence moves it.
