# Final Quality Push — Mechanisms and Honest Limits

Date: 2026-12-25/26. Live build at writing: `c032622`.
Owner order: fix it and finish it, at least 99/100, and nothing
template-based. This document records what was built, how it was
measured, and where the evidence does not support 99.

## Rule that governed every change

Nothing template-based: a fixed sentence frame with swapped nouns is a
failure, synonym rotation and phrase lists are failures. Wording must
compose from that moment's evidence, state, and content, or the mind
abstains honestly. The purge gate in `test_mind.py` enforces this:
per-surface skeleton max share at most 0.02, canned phrases zero,
same chain with different evidence must change structure, different
tasks must not share a headline skeleton.

## Mechanisms built in this push

1. **Chain/text faithfulness.** Every content noun in an emitted
   thought must trace to the thought's own evidence (chain, relation
   endpoints, quoted episode, searched material, feeling state).
   Borrowed skeleton material naming another topic is dropped before
   composition; anything still untraceable is annotated and the emit
   gate refuses it. Number-aware grammar (plural agreement,
   possessives, count nouns) is applied at composition sites.
   Thought form is driven by evidence type: directed causal arrow to
   cause, opposition to warning, isa/field crossing to analogy, no
   route to question.

2. **Task quality and constraint respect.** Forbidden means
   ("without discounts", "avoid sugar", "discount-free", coordinated
   means) are banned from synthesis, candidates, skeletons,
   perspectives, and critic output, and are satisfied by absence —
   never required as anchors. Resource walls and gerund framing are
   not forbidden means. Calibration counts activated memories by
   shared domain anchors and source tier, so a well-grounded task no
   longer abstains at confidence zero. Need is inferred only from
   task words, else honestly `uncertain`. Perspectives compose from
   the task's own clauses, walls, and counter-evidence; thin-evidence
   core seats are repaired from ask geometry, never generic
   wants/fears. Counterfactual lever choice is a weighted search, so
   outcome delta is informative when a real lever exists. Headline
   clause structure composes from ask geometry (negative target,
   purpose clause, beneficiary, quantity, condition, evidence tier),
   so two asks lighting the same evidence do not share a skeleton.

3. **Memory relevance / leakage gate.** An episode or case is task
   evidence only with shared strong domain anchors, a narrow-task
   head anchor, or a matched stated quantity beside a domain anchor.
   Internal/meta episodes never surface as task evidence. Foreign-
   outcome arrows are excluded from evidence and synthesis. A
   false-done gate requires the idea to name task anchors, defining
   traits, and stated quantities, else recompose or abstain naming
   what is missing.

4. **Ask groundedness.** Confidence is computed from typed-path
   continuity, relation specificity, direction, source tier (lived
   above asker above book, book labelled), and hop penalty, present
   on every path including Hindi refusal (0.0). A specific mechanism
   beside the target's company earns done capped below a chain that
   reaches the target; vague related-only chains abstain. Abstaining
   asks carry no dressed-up evidence rows. Corpus science asks went
   from 9/20 to 13/20 done with honest abstentions.

5. **Feelings that steer.** Emotions are one scale: each need's
   weighted deficit under its emotion noun, so the largest emotion
   is always the top need's emotion. Expression composes from the
   ranked deficit geometry, appraisal hit-words, and trajectory.
   Steering method bias now reaches method selection every tick,
   scaled by deficit (care to social, play to imagine, and so on),
   monotonic in deficit. Social simulation draws varied lived
   moments instead of one deterministic candidate.

6. **Belief versioning.** Revisions persist previous strength,
   evidence, tick, and reason on edges and relations (additive
   migration, snapshot-safe). Weakened beliefs rank below peers and
   surface their versions; history is never invented.

7. **Persistence continuity.** A journal row holds thoughts, episodes,
   and state lived since the last full snapshot; new life reaches the
   remote store within about 30-40 seconds and folds into a full
   snapshot periodically. Restore never rewinds a newer local life;
   a staler instance is held rather than overwriting newer memory.

8. **API, dashboard, latency.** Keyless job polling uses an
   unguessable per-job token; sequential ids stay gated; memory
   routes stay owner-locked. Cached JSON packs use ETag revalidation
   and single-flight builds. Dashboard counts read one source
   (`/status`), legend and task bar work at phone width, inspector
   scrolls into view. Tick budgets cap composition and dream work;
   corpus-scale own-thought median measured 0.20s locally.

9. **Gate contract.** Thought surfaces never return a non-silent
   gate-failed thought: they regenerate on different seed material
   up to four tries, else honest silent composed from evidence.
   Competition candidates bid by contradiction salience and are
   judged on their own wording.

## Measurement

- `test_mind.py`: ALL OK, purge acceptance failures empty.
- Bench surface frame shares (n at least 100 per surface): all at
  most 0.0198, canned phrases zero on every surface.
- Baseline strict rubric on the pre-push live build scored 60.5/100
  because it weights raw task/ask idea quality and leakage heavily.
  The same rubric is re-measured on the pushed build; the final
  grade is whatever that evidence supports.

## Honest limits (why 99 may not be claimed)

- Raw `new_idea` quality without the calling agent as language sense
  is still the weakest surface; the mind is direction, memory,
  association, and feeling, and the agent verbalises. Scoring the
  raw headline as a finished answer understates the contract but is
  the strictest reading.
- Lived-experience depth is thin: book knowledge is labelled and
  discounted, and some domains (vaccines, magnets) honestly abstain
  because the corpus holds only vague arrows there.
- Render free tier cold start and shared-CPU latency spikes are
  infrastructure limits, bounded but not removable in code.
- Dashboard phone rendering is verified by code and JS harness, not
  by a live phone browser in this round.
