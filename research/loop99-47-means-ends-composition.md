# Loop99 round 47 — means-ends qualitative composition (Q1–Q3)

Date: 2026-12-28. Core generation first (owner priority
2026-12-27 16:59 IST). No LLM inside JagMind, no new ML
component (owner revocation 2026-12-27 17:13 IST),
template-based generation banned.

## Defects found live (build b42c7f8, Track C hunt 07:35 IST)

1. **Grounded walls, resources never engaged.** A clinic
   cold-chain ask (2–8°C, 72h, nightly cuts; water tank,
   clay pots, wet jute, solar fan stated) abstained after
   11.88s naming "a grounded link for day" — honest status,
   wrong missing piece, stated resources unused.
2. **Ask-type routing.** Epistemic and quantity asks fell
   through to lexical abstention (4.5–5.9s) instead of
   their operators; imagine dropped all constraint words
   (seed_fidelity 0.33, bound_coverage 0.067).
3. The resource/wall ledger (round 45, M3 slice 1) parsed
   resources and walls but differences were only wall
   kinds and no held/book property was ever bound, so no
   qualitative mechanism could ever compose.

## Research (verified sources, means-ends brief 2026-12-28)

- **Means-ends analysis** (Newell, Shaw & Simon, GPS
  1957/1959): compare current with goal state, take the
  most important difference, select an operator relevant
  to it, and turn unmet preconditions into subgoals. The
  documented weakness — GPS does not find its own
  differences or operators — is engineered around here:
  differences derive from the task's goal cues and typed
  walls, operator preconditions are property classes bound
  from stated/held/book evidence at run time.
  https://signalpath.in/t/means-ends-analysis
- **STRIPS / partial-order planning** (Fikes & Nilsson
  1971): operators as pre/add/delete lists, plans checked
  by simulation, threats (a step deleting a causal link's
  fluent) resolved by ordering or rejection. Here wall
  fluents are invariant-checked after every step — the
  mechanical wall-relax ban — and seal/cover (deleting
  airflow) cannot co-headline with ventilate.
  https://leanpub.com/read/AI-Prolog/planning-and-scheduling
- **Constraint propagation** (Mackworth 1977 AC-3; MRV):
  prune (resource × operator) bindings that use a
  prohibited means or need an unheld property before
  search; assign the most constrained difference first;
  an emptied domain names the missing property, and
  infeasibility is claimed only over stated/held
  resources, never from search exhaustion.
  https://www.cse.iitd.ac.in/~rohanpaul/teaching/data/2021-COL333/L05-Constraint-Satisfaction.pdf
- **Functional fixedness / generic parts** (Duncker 1945;
  McCaffrey 2012, Psychol Sci 23:215–218): solvers overlook
  feature types of common objects; describing parts
  function-free raised insight solving 67%. A resource
  therefore enters search only as a property bundle
  (stated adjectives, held/book property arrows); its
  name/design function (used-for arrows) binds nothing.
  https://pubmed.ncbi.nlm.nih.gov/22318998/
- **Affordances** (Gibson 1979; 738-study review): action
  possibilities are property-grounded and competing.
  Bindings are ranked by provenance (stated > held >
  book); a book-only property caps confidence and is
  named as the assumption to verify.
  https://lakens.github.io/psyarxiv_metacheck/h22fh_v1/
- **Qualitative process reasoning** (Forbus QP theory
  1984): signed influences without numbers. Each operator
  carries an observable sign effect; the done headline
  includes a checkable intermediate (what should already
  be true after step 1, and what refutes the step).
  https://cdn.aaai.org/AAAI/1982/AAAI82-050.pdf
- **Satisficing / hierarchical planning** (Simon; Correa
  et al. CogSci 2020): depth ≤ 3 composed steps, node
  cap 200, first wall-clean complete plan headlines.
  Latency is a correctness property: classify-then-route
  runs composition before the associative walk on
  mechanism-ask shapes, on task and ask paths.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC4653221/

## Mechanism implemented (Q1–Q3 of the means-ends brief)

`deep_mind.qualitative_differences` derives difference
rows (moisture, temperature, protection, exposure,
separation, containment, location, access) from goal cues
and typed walls, with the task's own target span.
`deep_mind.bind_properties` binds property classes with
provenance: stated adjectives, then held/book typed
arrows (used-for/isa/similar suppressed). A bare resource
stays bare. `deep_mind.compose_mechanism` propagates
domains (prohibited means/resources pruned), searches
means-ends with MRV ordering, precondition subgoal
(carry across with protection open needs contain/pad
first), threat check (airflow deletion vs ventilate),
depth ≤ 3, and a headline gate: every difference closed,
every wall discharged in state (deadline walls are never
discharged qualitatively — no timing is invented),
checkable intermediate present. Partial results name
closed vs open differences and the exact missing property
class. Wording composes clause-per-bound-step from the
plan found; changing the stated property changes the
operator and the text (paired anti-template test).

Wiring: task path tier-0 after the numeric operator
(asked-sort gate preserved), ask path for task-shaped
asks before the chain walk, and the wave-0 abstention
incumbent's resource-wall reason upgraded to the partial
composition. Payload gains an additive `composition`
field (steps/closed/open/walls_discharged/domains).

## Tests

`tests/test_means_ends_search.py`: property present vs
absent, prohibition prune, precondition chain load-bearing,
threat pair, anti-template property swap, noun-swap
invariance, held vs book provenance (confidence cap +
named assumption), used-for function-only guard,
non-mechanism controls. Local probes: ask done 0.01s,
ask partial exact 0.0s, task done 45ms (was seconds-scale
wrong-reason abstention on this shape).

## Honest grade

Strict grade unchanged ~60–63/100, human-like ~40%:
qualitative composition now exists for stated-property
shapes, but generic-parts pass 2 (Q4), epistemic E1
(silent-wrong tier-0, brief ready), imagine fragments,
and blind eval vs no-mind remain open. Not 99; loop
continues. Next: epistemic E1a–E1c or Q4.
