# Loop99 round 44 — Mechanism composition (M1 chaining + M2 asked-sort)

## Defect (brief mechanism-composition-c2-resource, verified at HEAD be3a543)
`operator_candidates` built a flat list: one operator's derived
output never became another's precondition, and stated
resources were never composed against stated walls. Verified
fresh shapes before this round: trips x trip-duration vs
window produced a batch fragment plus pace operators and no
verdict (9 x 35 min vs 5 h never composed, `asked_quantity`
None for "can one X do it in time"); trips x per-trip cost vs
budget and resources x yield x periods vs demand produced no
verdict; rate + percent loss + count-needed composed neither
loss nor count. The grounded core probe therefore abstained
honestly but composed nothing — the main strict-grade loss.

## Research basis (verified this round)
- Means-ends analysis (Newell & Simon, GPS 1957/1959; Human
  Problem Solving 1972): compare current vs goal state, name
  the most important difference, select an operator relevant
  to that difference from a difference-operator table; if the
  operator's preconditions are unmet, satisfying them becomes
  a subgoal solved by the same method. Operators are chosen
  backwards from the goal, executed forwards.
  https://signalpath.in/t/means-ends-analysis
- STRIPS (Fikes & Nilsson 1971, Artificial Intelligence
  2:189-208): an operator is precondition + add list + delete
  list over a world model; search composes operators so one
  effect satisfies the next precondition, guided by
  means-ends analysis, unmet preconditions becoming subgoals.
  https://www.cs.cmu.edu/afs/cs.cmu.edu/user/reids/www/planning.mmv/readings/strips.pdf
- HTN decomposition with typed preconditions (Nau et al.
  2003, JAIR 20:379-404, SHOP2): methods decompose a compound
  task only when preconditions hold in the current state;
  execution-order state makes numeric conditions checkable
  where they bind. Translation: typed derived nodes
  (sort + noun) as state, chaining only where one effect sort
  matches the next precondition sort.
- Situation model vs text base (Kintsch & Greeno 1985,
  Psychological Review 92:109-129): direct translation of
  numbers into operations is the failure mode; a chain whose
  leftover sort is not the asked sort is wrong however clean
  the arithmetic — the asked-sort gate (M2).
- Mechanism as organised parts (Baetu 2016, Synthese
  193:3311-3327, on Woodward): a composition must carry its
  organisation and a checkable intermediate, or it is a
  dependency claim, not a mechanism (M4 check per chain).

## Mechanism implemented (deep_mind.py, task_engine.py)
- `_composition_pass` runs inside `operator_candidates`
  after all single operators are built, depth cap 2:
  typed derived nodes are registered from batch
  (`trips: count[trip]`, `final_load`), capacity-rotation
  (`slots: count[slot]`) and rate-schedule
  (`required_rate: count/time`); untyped derived values
  never chain.
- Four difference-operator schemas, each requiring typed
  preconditions, sort cancellation to a feasibility verdict,
  full numeral coverage (every stated numeral consumed by
  exactly one named role; an unexplained numeral vetoes the
  chain), and a counterfactual intermediate check:
  1. trips x trip-duration vs window — verdict, exact
     spare/shortfall, smallest closing change computed
     (window growth, or carrier capacity that makes the
     affordable trip count suffice);
  2. trips x per-trip cost vs budget — verdict likewise
     (budget growth or capacity);
  3. resources x per-period yield x periods vs demand —
     verdict, extra periods or extra resources computed;
  4. rate x horizon x good-fraction vs demand — sequential
     loss/good percent typed by its verb, extra periods or
     required rate computed.
- Wording is the chain trace: this task's numbers, load noun,
  carrier noun and binding wall. Direction flip and noun
  swap change the text with the evidence (paired tests);
  no fixed frame with swapped nouns.
- M2 asked-sort gate: `asked_quantity` gains feasibility
  forms ("can one X do it in time", "will X manage",
  "finish/complete ... within/before", "within budget").
  Composition fires only on a feasibility ask; once a
  verdict chain exists, pace fragments (deadline-sequencing,
  checkpoint-feedback, required-rate rate-schedule) are
  suppressed and recorded in `suppressed_operators` — they
  answer a schedule question nobody asked. A genuine
  schedule ask keeps them (paired control).
- Additive audit: candidate `composition: {links, binding,
  check}` and `typed_derived`; tier-0 `inner_state` gains
  `composition`. No existing field changes shape; API
  additive only. No new root .py (25), no LLM, no new ML,
  English-only, OWNER_KEY routes untouched.

## Tests (tests/test_mechanism_composition.py)
Paired controls in the same commit: trips-duration
infeasible (315 vs 300 min, 15 over, closing change) /
feasible (125 spare, wording flips); missing trip duration
-> no chain (honest abstention shape preserved); noun swap
(crates/van -> loaves/cart follows the nouns); trips-cost
infeasible/feasible; yield-demand short/enough; rate-loss
enough/short with extra-days closing change; unexplained
numeral veto; count ask does not chain; genuine schedule
ask keeps rate-schedule. Related suites re-run:
test_wave_gates, test_operator_mechanism, test_rate_schedule,
test_stated_quantity_ledger — ALL OK.

## Honest remaining gaps
- M3 qualitative resource/wall/difference ledger (the owner
  grounded-walls probe shape: stated materials + exclusivity
  / protection walls, no deciding arithmetic) is NOT built
  yet; that probe still abstains or names partial structure.
  Property binding must carry provenance (stated/held/book)
  or it becomes template assertion — next slice.
- Composition schemas cover the four verified numeric
  shapes; other compositions (stock/net-rate chain form,
  rotation slots x per-slot yield) remain for later rounds.
- Strict grade stays ~60-63 until live evidence plus a
  blind eval vs no-mind baseline move it; this round converts
  four zero/fragment shapes into typed verdicts at tier-0
  latency, which is necessary, not sufficient.
