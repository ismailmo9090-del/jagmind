# JagMind correction / transfer / gate round (2026-12-29)

Engineering: Kabir. Research brief: Arham
(`research-brief-nextround-20261229.md`, citations verified
there; this note cites the mechanisms, not new research).
Diagnosis: structure existed but did not govern the
headline. No blind task was tuned on; all fixes are
general classes tested on fresh domains/wordings.
Constraints unchanged: thinking not execution, no LLM
inside, no ML, no templates, English-only, 25 root .py,
additive API, simulated/derived labelled, analogy is not
proof, speculation never fact.

## Mechanisms implemented

1. **Correction override (AGM revision; Doyle 1979 truth
   maintenance; Johnson & Seifert 1994 / Ecker et al.
   2010 continued influence).** Staleness is judged clause
   by clause: any affirmative stale clause — lead or
   success criterion — marks the headline stale however
   much correction text the tail appends; only an
   explicitly negated mention beside correction content
   reports the correction. Entrenchment-aware relevance
   (anchors plus corrected matter / recall / advice)
   stops bare-anchor hijack. Correction-of-correction
   puts the earlier record OUT. JTMS-lite IN/OUT
   propagation: superseded episodes (scan 1000, cap 12,
   truncation flagged, `kind=revision`) stop voting in
   typed relations, relation systems, procedures,
   reflections and seeded composition; both sides stay
   in the ledger with provenance. The correction's own
   typed relations are stored as the causal replacement,
   and provenance shows the superseded belief and in/out
   status. Commits: b798403.

2. **Analogical transfer (Gentner 1983 systematicity;
   Falkenhainer, Forbus & Gentner 1989 SME; Holyoak &
   Thagard 1989 pragmatic centrality).** The source
   segment of an explicit transfer ask is parsed out of
   the target frame (source words are not target
   entities). Stated target relations deepened
   (actor-verb-object, absent/without prevents goal,
   resource enables beneficiary), labelled `stated_slot`:
   they give the aligner a target system and support the
   derived tier without loosening the mechanism bar
   (slot-only is never mechanism). Derived-transfer
   tier: seeded composition headlines only when it lands
   on at least two named target entities (frame roles,
   never first-non-shared words), with explicit mapping,
   first check, failure point and `analogy_is_proof:
   false`. The fixed affordance phrase table was deleted;
   wording comes from the seeded clauses themselves.
   Commit: be96ca6.

3. **False-done gate and confidence (Nelson & Narens
   1990 monitoring vs control; El-Yaniv & Wiener 2010
   risk-coverage; Guo et al. 2017 calibration).** Monitor
   features independent of the generator score: a done
   headline needs a mechanism clause connecting two
   target anchors (source segment excluded), coverage of
   the task's distinctive matter, and no composer tail
   frame standing where the mechanism should be.
   Failures demote to derived with named reason on every
   emit path. Confidence: per-route Beta reliability
   from judged report-back outcomes (counting, not a
   fitted model; n>=20 caps by posterior mean, small n
   labelled `uncalibrated_small_n`), plus a monitor-score
   discount within composed done so confidence ranks
   anchoring/coverage instead of piling at the tier cap.
   Commit: 353d725.

4. **Payload headroom.** Root cause of the pre-existing
   `test_mind.py` line-160 failure (associations 6 != 8):
   pre-cap payload ~20.8k and final bounding cut every
   inner list to fit, eating the association slate.
   Compaction now targets cap-700 = 14,800 (hard cap
   15,500 unchanged), associations are exempt from
   list-cutting in final bounding, and world/structured
   contract records are bounded harder instead of nulled
   or truncated below label length. Commit: 94c010d.

5. **Wrong-answer classes.** Probability percent is not
   percent-of-base: forecast/chance/certain context
   without price words no longer produces price-arithmetic
   analysis or an original-price curiosity question.
   Seeded imagination composes at the derived tier from
   supplied givens instead of abstaining or headlining a
   generic template. Commit: 914cd3b.

## Tests

New: `test_correction_override_round.py`,
`test_transfer_derived_round.py`,
`test_false_done_monitor_round.py`,
`test_payload_headroom_round.py`,
`test_wrong_classes_round.py` — fresh domains/shapes
only (spelling/bicycle/ferry corrections, beehive-library
and root-seller transfer, mood-colour template shape,
forecast percent, shadow imagination).

## Remaining weaknesses (honest)

- Derived-transfer mapping sentences are still schematic
  ("actor applies it to object"); the seeded clauses carry
  the mechanism, the mapping names where it lands. It is
  cue-to-mechanism scaffolding, not deep verbalisation.
- Analogy tier still rarely reaches mechanism; slot-only
  alignment stays cue by design.
- Confidence reliability is uncalibrated until judged
  report-back outcomes accumulate per route (n>=20).
- Percent price with word numbers ("fifty rupees, rose
  twenty percent") still abstains.
- Payload headroom is bought by tighter secondary
  projections; contract fields are preserved but prose
  floors are thinner than before.
