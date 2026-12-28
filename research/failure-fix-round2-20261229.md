# JagMind failure-fix round 2 (2026-12-29)

This round targeted the classes still weak in mini blind 2
(mechanism 4/14 concentrated in arithmetic; imagine,
tradeoff, epistemic and creative recombination abstaining
or cue-only; one via-word contamination; one flaky
monolith assert). No blind wording was tuned on: fixes are
general mechanism classes tested on fresh domains, and a
new 14-task mini blind 3 (tasks and no-JagMind answers
written before any code change) measured the result.
Constraints unchanged: no LLM inside, no templates as
answers (structured records, slot-assembled text), no ML,
English-only, 25 root .py files, additive API, provenance
honesty, association is not proof.

## Fixes

1. Tradeoff judgement (`structured_tradeoff` in
   deep_mind.py, tier-0 in task_engine.py). Labelled
   options with numeric criteria produce a scorecard
   parsed from the task (no hardcoded domain criteria;
   only generic direction semantics), dominance check,
   derived annual running cost when use-rate, unit price
   and yearly hours are stated, payback and weight-flip
   sensitivity, recommendation at derived provenance
   tier. Either/or qualitative choices with stated event
   frequencies produce an expected-loss comparison with
   quantified yearly exposure and an explicit flip
   threshold; options with no stated criterion abstain
   naming the missing criterion as a gap. Shared-resource
   batching (fixed batch cost vs waiting delay) emits a
   threshold-or-deadline policy with per-slot charging
   and sensitivity.
2. Epistemic structure (`epistemic_structure`).
   Either/or quantity in an uncounted container: known,
   unknown and assumed are separated, a conflicting label
   is flagged, no base rate means no probability is
   assigned, averaging is refused, and the evidence that
   would change the conclusion is named. False-belief
   access parsing was repaired generally: possessive
   objects, goes-to absence, pronoun is-out, tells-nobody
   non-access, comes-home return, and location clauses
   cut at and-verb boundaries.
3. Creative recombination (`creative_recombination`).
   Two anchored task concepts plus an objective emit
   three speculative-tier candidates, each with a named
   bridge (shared operating cycle, route/intake loop, or
   state encoding), assumptions and unknowns. The path
   reads only the current task text, so prior-task words
   cannot enter. The remaining via-word leak class was
   fixed in the hypothesis label: a driver word is named
   only with a provenance bridge (typed relation or task
   word); unbridged associates no longer headline.
4. Imagine scene (`imagine_scene`). Seed clauses are
   bound as setting, states, pending trigger, queued and
   placed entities; transitions resolve the pending
   trigger, advance the queue in order, and take up
   placed items. Fidelity is labelled seed-bound
   schematic; the only invented element, trigger timing,
   is named.
5. Monolith: full `tests/run_all.py` passed this round
   (64 total, 62 pass, 0 fail, 2 skipped-env for missing
   fastapi/httpx, test_mind.py pass in 369.8 s, live DB
   md5 unchanged). The previously flaky chain/text
   faithfulness assert did not reproduce; no exact
   remaining failure evidence exists this round. State/
   RNG dependence in the monolith remains a known risk,
   not a reproduced failure.
6. Aggregate/composition unchanged: unaccounted-quantity
   guard stays, zero false-done in blind 3.

## Measurement

Mini blind 3 (14 fresh balanced tasks, answers written
first, sequential run, strict as-run scoring): mechanism
supplied 8/14 (two verdicts: structured uncertainty and
protected-subset infeasibility), light cue 6/14,
wrong-rescue 0/14, bare abstain 0/14, no false-done, no
visible contamination. Baselines: 2026-12-28 mechanism
1/24, abstain 17/24; mini blind mechanism 0/14, abstain
12/14; mini blind 2 mechanism 4/14, light cue 3/14,
abstain 7/14. Remaining weakness is quality, not
presence: imagine scenes are schematics, recombination
moves are generic, one frequency form ("twice a year")
was missed in the qualitative tradeoff, and the
stock-demand speculative composition still omits the
protected reserve when no group total is stated.

Strict grade, evidence-based: about 66-68/100 (from
63-66), human-like about 44%. The judgement classes now
emit structured, checkable mechanisms instead of bare
abstention; rich scene simulation and specific invention
remain agent-rescued. A measured step, not a
transformation.
