# JagMind failure-fix round (2026-12-29)

This round fixed mechanism classes exposed by the verification
round after the blueprint implementation (HEAD c634788), without
tuning on any blind or probe task wording. Every fix was tested
with newly invented fresh domains, and a new 14-task mini blind
(tasks and no-JagMind answers written before any code change)
measured the result. Constraints unchanged: no LLM inside, no
templates, no ML component, English-only, 25 root .py files,
additive API, provenance honesty, association is not proof.

## Evidence and fixes

1. False-done arithmetic. Root causes found in code: flow sign
   was searched across clause boundaries (commas are stripped
   in the normalised text, so an inflow was signed by the next
   clause's leak verb and vice versa); per-source multipliers
   ("three pipes each let in 40 per minute") were ignored;
   initial and target levels were not typed quantities; and
   the stated-quantity ledger returned stock-flow done before
   its numeral-coverage gate ran. Fixes: clause-bounded
   governing-verb signing with conjunction boundaries, signed
   inflow/outflow accounting with multipliers in both the
   operator path and the ledger, typed initial/target level
   nodes with duration-between-levels computation, coverage
   gate before any stock-flow done, and an unaccounted-
   quantity guard on every operator emit (every stated numeral
   used or listed unused; an unused rate-unit numeral is
   critical and tier-0/full/ask paths reject the candidate).
2. Aggregate misrouting. "What is / how many" aggregates routed
   to simple_recall (retrieval only, no dispatch, 1 s budget).
   Controller routing now overrides simple_recall when three
   or more quantities, or two quantities with aggregate
   signals, are stated. A typed aggregate ledger composes
   count x unit-price products against fixed and per-unit
   costs, per-event x frequency x window capacity chains, and
   parallel rates with a stated outage, under full numeral
   accounting. Aggregate composition runs before the ledger
   abstention path that previously pre-empted it.
3. General composition not firing. Slot parsing widened
   generally, without domain nouns: each-group rates, number-
   word group counts with adjectives, clause-level protected
   subsets (must never / reserved / priority forms), generic
   capacity stock phrasings, refill/top-up interval variants,
   second/minute periods. Stock plus protected/demand without
   a stated rate now emits a speculative-tier reserve/ration/
   threshold mechanism with the missing rate named in unknowns
   instead of abstaining; no number is invented. Candidate
   generation anchors to current-task entities: prior-task
   request memories and unbridged distant words no longer
   enter candidate entity lists.
4. Contradiction merge. Word sets drop negation markers, so a
   near-identical negated observation merged as a duplicate.
   Dedup now checks polarity: opposite polarity is a
   contradiction candidate, both sides stored, linked with a
   contradicts relation, keep score raised; exact duplicates
   still merge.
5. Dispatch empty under partial budgets. Gap detection and
   dispatch now run before expensive retrieval/candidate
   enrichment in the cognitive loop, an abstention always
   earns ask+explore whatever the surface class, and the loop
   budget floor rose so dispatch survives a partial main
   pipeline. Verified locally with a 0.06 s budget simulation:
   dispatch and curiosity queue present, retrieval skipped.
6. Imagine bound coverage zero. Seed entities now bind by
   stated-in-seed spatial/action relations parsed from the
   seed text, reported as seed_bound_coverage beside the
   lived bound_coverage. Fidelity ceilings and the schematic
   form are unchanged: seed binding is never claimed as lived
   simulation.

## Measurement

Mini blind 2 (14 fresh tasks, answers written first, sequential
run, as-run scores): mechanism supplied 4/14 (one an
infeasibility verdict naming protected need and shortfall, not
a proposed mechanism), light cue 3/14, wrong-rescue 0/14,
abstain 7/14. Baselines: 2026-12-28 blind mechanism 1/24,
abstain 17/24; 2026-12-29 mini blind mechanism 0/14, light cue
1/14, wrong-rescue 1/14, abstain 12/14. The improvement is
concentrated in grounded arithmetic and composition classes
(net flow, capacity chain, aggregate profit, protected-subset
feasibility). Imagine-scene, tradeoff, epistemic and creative
recombination tasks still abstain or cue only, and one
contamination instance ("via litres") remained in a done
headline. No false-done occurred in the blind run.

Strict grade, evidence-based: about 63-66/100, human-like
about 42%. The arithmetic/composition contribution is now
real on fresh wordings; scene imagination, tradeoff judgement
and recombination remain agent-rescued. This is a measured
step from the 60-63 strict baseline, not a transformation.
