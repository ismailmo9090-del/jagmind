# Fix round 2026-12-29 — verdict hygiene, flow grammar, recombination honesty

Starting fact: Phase 2 blind round B (40 fresh tasks, independent judge):
mechanism 9/40, cue 6, abstain 18, wrong 7 (old wrong 6 — regression named).
No tuning on blind tasks; all fixes are general classes tested with fresh
wordings.

## Audit findings (three read-only tracks)

1. Nominal inflow ("inflow 20 litres per hour") did not merely abstain:
   missing inflow defaulted to 0.0 in the operative verdict while missing
   outflow blocked it, producing confident wrong "stock runs out" dones and
   overriding correct ledger answers at promotion. Asymmetry plausibly fed
   wrong=7.
2. Abstention was parse-completeness (narrow verb-adjacency grammars);
   done was first-parser-wins with lexical gates and no falsifier layer at
   promotion.
3. Recombination operators emitted byte-identical resulting mechanisms
   under different labels on word-bag input; bridge-path word adjacency
   minted fake relations defeating template_only honesty; cross-domain
   transfer could transfer the task to itself.

## Fixes (checkpoint commits 0248e66..6d1b34a)

- Payload: compact association/feelings projections, tighter agent_power
  contract; cap 15500 unchanged. Measured payload 14188 on the flake task
  (was 15815-16009).
- Flow grammar: noun-label rates (inflow/outflow/intake/refill rate/
  discharge/charging rate/shipments, of/is/colon/slash/hourly forms),
  value-first flow in/out, verb-at (enters at, leaks out at), current-level
  initial labels, full/half-full/starting N. Bound verdict when capacity
  and both flows are stated but initial is not (missing named, never
  invented).
- Verdict hygiene: missing inflow is a labelled assumption with
  missing_slots=[inflow_rate] and confidence 0.55, never silent zero;
  multiple stated flow sources sum; horizon-aware headlines;
  initial>capacity contradiction verdict; infeasible stated arithmetic
  (part-whole, exact divisibility) is done-infeasible with derivation;
  promotion falsifier gate (missing-rate operative verdict cannot
  override an existing done).
- Ledger sign stems: inflow/outflow/intake/discharge/loss/remove and
  post-rate flow in/out.
- Creative: typed-relation-only recombination structure, operator
  dedup by resulting-mechanism signature (duplicates named), mechanism
  slots (function, causal steps, constraints, testable prediction),
  functional vs structural vs abstraction genuinely differentiated,
  cross-domain requires distinct distant source, greedy max-min
  diversity selection, mechanism slots surfaced in compact payload.
- Money: price-change profit verdict from stated volume/price/cost.

## Mini blind (fresh, author-scored, 14 tasks)

Mechanism 6, cue 3, abstain 4 (1 correct underdetermined), wrong 1
(price-change profit, fixed as general class afterwards; not rescored).
Creative invention still abstains on fresh tasks; roster exact-per-shift
still abstains. Small author-scored sample — not comparable to blind B's
independent judge; reported as directional only.

## Still lacking

Creative headline generation (candidates are structured cues, verbalisation
is the calling agent's), roster grammar, tradeoff numeric surfacing,
epistemic span garbling, hypotheses content, discovery-loop iteration.
Grade remains strict ~70-72/100 until an independent blind round shows
otherwise.
