# Night cycle 2B — analogy transfer + many-hypothesis search

Branch `night2/b-analogy` on main `19313c2`. Scope:
`task_engine.py`, `deep_mind.py`, this file, tests. Nothing
template-based: every emitted mapping, hypothesis, response
and counter item is composed from this task's own held
arrows, walls, causes and domain words.

## Research (verified)

- Gentner (1983), structure-mapping: analogy maps a system
  of *relations* from base to target, drops object
  attributes, and prefers relations embedded in a connected
  system (systematicity) over isolated matches.
  https://archive.org/stream/crm_ai__dss/gentner1983a_djvu.txt
  http://matt.colorado.edu/teaching/highcog/readings/g83.pdf
- Gick & Holyoak (1980), analogical problem solving:
  Duncker's radiation problem is solved by transfer from
  the fortress story only when the correspondence
  (fortress→tumour, army→ray, small groups→weak rays) is
  noticed and mapped; disanalogous structure reduces
  transfer even when the solution shape matches.
  https://www.academia.edu/115975319/Analogical_problem_solving
  https://nmoer.pressbooks.pub/cognitivepsychology/chapter/problem-solving-by-analogy/
- Gick & Holyoak (1983), schema induction: making the
  correspondences explicit (schema) is what makes transfer
  reliable across disparate domains.
  https://cogsys.uni-bamberg.de/teaching/ws1314/km/practice/gickholyoak1983.pdf
- Cowan (2000), working-memory focus holds about four
  chunks; a mind that publishes rival hypotheses should
  exceed that limit explicitly and ranked, not truncate
  to it.
  https://clcs-sustech.github.io/course/cse5026/2026/readings/Cowan.2001.the-magical-number-4-in-short-term-memory.pdf

## Mechanisms

1. **Analogy-transfer skeleton** (`deep_mind.idea_skeletons`,
   5th method): a held mechanism arrow the bisociation
   slots did not spend, ranked by novelty × groundedness
   plus endpoint connectedness (systematicity proxy).
   Emits `analogy: {source, correspondences, broken,
   systematicity}` — each source end names the target role
   it plays here (identity when task-side), and broken
   mappings name the disanalogy: field mismatch (attributes
   stay behind), unnamed counterpart, a wall the source
   never held, collapsed one-to-one mapping, direction
   reversal risk. No grounded unused arrow → no skeleton.
   Evidence analogies in `build_evidence` (and the ask path)
   carry the same correspondences/broken fields instead of
   prose `maps_to`. A foreign-source analogy is a labelled
   hypothesis, never the headline.
2. **Many hypotheses** (`hypotheses` field): every distinct
   method the evidence earned — bisociation, inversion,
   constraint-relax, recombination, analogy-transfer, plus
   case-transfer / arrow-mechanism when a lived case or
   book arrow headlined — each naming mechanism and
   constraint, ranked novelty × groundedness. Skeleton
   slate cap raised 4→5 distinct methods; candidate slate
   expands from the headline trio to distinct-method
   skeleton mechanisms (≤7). Abstention publishes none.
3. **Sceptic addressed or confidence capped**: the worst
   failure cause's removal joins candidates as an explicit
   countermeasure naming the cause label, the blocking
   relation, domain and wall; inversion's removal step
   counts as addressed material. If the objection still
   stands, done confidence caps at 0.40.
4. **Counter-evidence**: earned inversion causes (failure
   word in held cause text), evidence book arrows arguing
   against, and analogy disanalogies (evidence + skeleton
   broken mappings) now surface; structural priors never
   fake the guard.
5. **Live-audit defect fixes** (same scope):
   - Internal/stored-task episodes never evidence/headline:
     `is_internal_episode` treats agent-task/agent-ask/
     request sources and meta-subject+meta-act text
     ("Fourth JagMind attempt…") as internal; propagates
     through memories, cases, perspective clauses,
     counter-evidence. Failures and request-relation arrows
     are filtered likewise (request arrows survive only
     with a task-word endpoint and non-task evidence).
   - Constraint completeness: `cannot deliver`,
     `can't offer discounts`, `must not use CCTV`,
     `hates crowds and loud noise`, `sensitive to noise`,
     `one staff member` extract as walls (audience kind
     for crowd/noise aversion); forbidden-means extraction
     covers cannot/must-not incl. delivery nominalisation.
   - Done gate: a stated quantity no longer bypasses
     unmet wall groups; mechanism + every wall required.
   - Confidence is not familiarity: associate relevance
     1.0 needs typed structure or lived support (co-
     occurrence scores 0.5); done with no case/memory
     grounding caps at 0.50, book-only at 0.45.

## Proof (bench-warmed mind, 12 unseen tasks)

Warm-up replicates bench (10 samples, 200 seeded ticks);
tasks are new phrasings not in bench/test lists.

- done 10/12, false-done 0 (every done headline passes
  anchor gate: domain + mechanism + walls)
- hypotheses per done task mean 4.9, >4 on 6/10 done,
  up to 7 distinct methods; candidates mean ~5-6/done
- sceptic addressed 10/12 (bench baseline unaddressed
  0.80); counter-evidence present 12/12 (baseline 0.25)
- analogy-transfer skeleton on 11/12, each with explicit
  correspondences + broken mappings
- defect probes: stored "Fourth JagMind attempt" episode
  and prior audit tasks do not reappear (leak False on
  repeat runs); bakery cannot-deliver/discount and shop
  no-CCTV/one-staff walls extracted, those tasks abstain
  rather than headline a wall-violating non-idea;
  birthday crowds/noise wall extracted and named in
  headline; ungrounded done confidence caps 0.40–0.45.
