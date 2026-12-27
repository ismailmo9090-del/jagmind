# Loop 99, round 13 — theory of mind / social understanding

Date: 2026-12-27. State in rotation: theory of mind
(next: language / inner speech). Files: `task_engine.py`
(`_belief_files` wired into the task path),
`tests/test_theory_of_mind.py`.

## Research (this round, verified sources)

- Apperly, I. A. & Butterfill, S. A. (2009), "Do humans
  have two systems to track beliefs and belief-like
  states?", *Psychological Review* 116:953-970. A fast,
  efficient system tracks belief-like "registrations":
  agent-object-property links (e.g. location) that stay
  valid until the agent encounters the object in a new
  state. Registrations have signature limits — they do
  not cover Level-2 perspective (how the object appears
  to the agent), identity/aspectuality, or beliefs about
  mental states; a slower flexible system handles those.
  Engineering implication: the minimal honest unit is a
  per-agent registration with an update rule keyed to
  that agent's access, not a global world model read
  out as everyone's belief. JagMind had role seats
  (beneficiary/payer/sceptic) but no per-agent file at
  all, so a task whose point was another mind's outdated
  belief abstained identically whether the agent was
  absent or watching (live probes 2026-12-27 12:50,
  13:05, 13:20 IST).
- Birch, S. A. J. & Bloom, P. (2007), curse of
  knowledge in false-belief reasoning; Ryskin, R. A. &
  Brown-Schmidt, S. (2014), *PLoS ONE* 9(3):e92406 —
  seven large experiments put the adult effect at less
  than half the original size, same direction. Debska &
  Komorowska (2013), *Psychology of Language and
  Communication* 17:269-284: controlling for priming,
  only knowledge of reality shifted judgements.
  Engineering implication: privileged facts must be
  quarantined structurally from another agent's belief
  file, not discounted after the fact — and evaluation
  needs paired access variants (absent vs present vs
  told) scored as discrimination, because a single
  canonical probe can pass by outcome-knowledge
  contamination.
- Baker, C. L., Saxe, R. & Tenenbaum, J. B. (2009),
  "Action understanding as inverse planning",
  *Cognition* 113:329-352. Observers invert a rational
  planner: goals and beliefs are inferred jointly,
  because the same action is rational under one belief
  and irrational under another. Engineering implication:
  predicted first action is computed under the agent's
  believed state plus their goal (find the object),
  never under the world state; belief and desire are
  one file, not separate modules.

## Gap closed

`perspective_state` seats wants/fears/objections from
task words but records nothing about who saw what.
Live, the absent-helper, told-then-moved, and
present-helper probes all returned the same honest
low_confidence shape with lexical coverage 1.0 — zero
belief signal, zero discrimination between access
conditions.

## Mechanism implemented

`_belief_files(task)` in `task_engine.py` parses
task-stated events in order (moves, placements,
testimony, stated locations) and builds one file per
named/role agent: believed location, world location,
access (saw / absent / told / unstated), belief source,
false-belief flag, privileged fact, predicted first
search, completeness. Registrations persist across a
move the agent was absent for; witnessing or later
testimony updates them; testimony creates a belief
that an unseen move leaves stale. Unstated access
yields an incomplete file — the loop asks the access
question instead of guessing. On a mental-state
question with a complete focal file, the task path
answers done from the believed state, names the
privileged fact only as what to tell the agent, and
publishes a compact additive `theory_of_mind` field.
Belief content is composed only from task clauses;
nothing is seeded.

## Honest limits

Location registrations only (the signature-limit
system, deliberately): no Level-2/aspectual beliefs,
no second-order nesting yet, no desire inference
beyond search-for-object, clause parsing is lexical
and will miss paraphrases — those abstain rather than
confabulate. Strict grade unchanged ~60-63/100,
human-like thinking ~40%. Not 99; loop continues.
Next state: language / inner speech.
