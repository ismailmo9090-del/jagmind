# Loop99 round 48 — epistemic ledger E1 (access-bound belief fold)

Date: 2026-12-28. Core generation first (owner priority
2026-12-27 16:59 IST). No LLM inside JagMind, no new ML
component (owner revocation 2026-12-27 17:13 IST),
template-based generation banned.

## Defect: silent-wrong tier-0 belief answer

`_belief_files` decided witnessing by character window
(90 chars before, 220 after the event verb). The same
stated facts answered differently with longer clauses:
watched placement, then left, then unseen move published
done 0.74 with believed = new location in short clauses
and the stale location in long ones. Two further leaks
wrote believed content with no access event: the move's
from-location was written into every agent's file
(prior-registration leak) and a narrator state clause was
written into every file (narrator-state leak), conflating
ignorance with false belief. Actor was always None, so a
mover's own move was unknown to themselves. Track C hunt
2026-12-28 08:10 IST also found a live epistemic
false-done at 0.713 on build da73477.

## Research (verified sources)

- **False belief + controls** (Wimmer & Perner 1983;
  Baron-Cohen, Leslie & Frith 1985): prediction runs on
  the agent's representation; control questions separate
  memory from belief. Each element of (believed, world,
  access-evidence) needs its own stated source.
  https://psycnet.apa.org/record/1983-27705-001
- **Curse of knowledge** (Birch & Bloom 2007, Psychol Sci
  18:382-386, verified this round): privileged knowledge
  biases false-belief reasoning; quarantine must be a
  code invariant, not a docstring intention.
  https://psycnet.apa.org/record/2007-09389-004
- **Ignorance is not false belief** (Hogrefe, Wimmer &
  Perner 1986, Child Development 57:567-582, verified
  this round): ignorance attribution precedes false-belief
  attribution; an agent with no accessed registration has
  no predicted search location.
  https://psycnet.apa.org/record/1986-26831-001
- **Perceptual access reasoning** (Flavell level-1; PAR
  monograph): seeing is a channel, presence is not
  seeing; present-not-perceiving is decided non-access.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC9292623/
- **Event indexing / event sourcing** (Zwaan, Langston &
  Graesser 1995; Fowler/Young): state is a left fold over
  an ordered event log; agent files are projections.
  Allen interval containment suffices for presence.
  https://psycnet.apa.org/record/1996-25273-001
- **DEL observability**: an event updates only its
  observers; audience is a property of the event, decided
  once from its own syntax + presence intervals. No
  logical omniscience: unstated stays unstated.
  https://arxiv.org/pdf/2205.00784
- **Source monitoring** (Johnson, Hashtroudi & Lindsay
  1993): content and origin are separate judgements;
  every believed write records channel + event position.
  https://john1hsu.github.io/critical-thinking-graph/a/source-monitoring-framework.html

## Mechanism landed (task_engine.py, root .py stays 25)

- `_access_segments`: sentence segments; evidence binds
  iff same sentence and no other ledger event stands
  between evidence and event. Character windows deleted.
- `_presence_intervals`: stated absence intervals
  (left/was out ... returned/came back); return after an
  event never rewrites its access; no opener = presence
  unknown, never assumed present.
- Actor binding by segment syntax (last agent governing
  the verb; pronoun subject = ambiguous, never guessed;
  perceiver of an actor is a witness, not the actor).
- `_event_access` strict order: acted > explicit absent /
  present-not-perceiving > explicit saw > presence
  interval > unstated. Explicit saw + explicit non-access
  on one event = conflict (inconsistent), never a vote.
  Evidence patterns cannot cross another agent's mention
  ("Priya was out and Kabir watched" binds each correctly).
- Fold quarantine: believed written only by acted /
  perceived / told events; from-location and narrator
  state never write a file. Only undecided/conflicting
  events after the last accessed write can block
  completeness (superseded history does not).
- Additive payload: state (knows / false_belief /
  ignorant / unstated_access), channel, outcome
  (determined / underdetermined / inconsistent), missing
  (exact missing access fact in task terms), alternatives.
  Headlines select clauses by (state, channel, access);
  abstention reason/curiosity compose from `missing`.
- Existing tests amended honestly: the absent case in
  test_theory_of_mind.py / test_epistemic_access.py now
  states prior access; the no-prior-access shape is the
  ignorant control asserting no predicted location.

## Tests

tests/test_epistemic_ledger.py: 14 paired controls ALL OK
(absent/watching flip, distance invariance, actor,
return, two moves, three states, narrator leak,
present-not-perceiving, testimony order, unstated
missing+alternatives, conflict, anti-template headline
variation + noun-swap, witness-of-actor, payload keys).
test_theory_of_mind, test_epistemic_access,
test_world_elimination ALL OK.

## What this does not claim

E1 removes one silent-wrong tier-0 path and two
quarantine leaks. E2-E5 (move-to/pronoun extraction,
direct-belief shapes, asked_epistemic gate, second-order
folds) remain; grounded mechanism composition and
imagine fragments remain the core gaps. Strict grade
unchanged ~60-63/100 until live core probes + blind eval
move it. Not 99; loop continues.
