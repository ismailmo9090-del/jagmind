# Loop 99 Round 30 — Calibration Resolution and Imagine Fidelity Honesty

Date: 2026-12-27. Core-generation round. Live defects motivating it:
five unrelated abstentions all reported identical confidence 0.434,
and `/imagine` reported `seed_fidelity: 1.0, simulation_present:
true` for a schematic scene whose own text admitted weak binding,
with seed words past the first four silently dropped.

## Research

- **Bias vs sensitivity/resolution (Fleming & Lau 2014, Frontiers
  in Human Neuroscience 8:443).** Metacognitive bias (overall
  confidence level) is separable from sensitivity (how well
  confidence discriminates correct from incorrect judgments).
  A constant confidence can be calibrated-in-the-large with zero
  discrimination. Design rule: fix resolution first (task-sensitive
  evidence), then bias; a global bias correction must never ride
  through an abstention ceiling. Verified this round:
  http://www.ncbi.nlm.nih.gov/pubmed/25076880
- **Accessibility model of feeling-of-knowing (Koriat 1993,
  Psychological Review 100:609-639; Koriat 1995, JEP:General
  124:311-333).** FOK tracks the amount of partial information that
  surfaces, blind to its correctness; when accessible partial
  information tends to be wrong, FOK fails to predict recognition.
  Later work: FOK predicts recognition only on trials with correct
  partial knowledge. Design rule: confidence support counts only
  verified partial structure (lived case/memory, book at half
  weight, named mechanism and walls, derived quantities);
  associate volume, activation peak and word familiarity earn zero
  support; irrelevant associates and unknown words are
  counter-evidence.
- **Confidence as probability correct given evidence balance
  (Kiani & Shadlen 2009, Science 324:759-764).** Certainty grades
  with the balance of supporting vs opposing evidence actually
  gathered; opt-out (abstention) reveals graded certainty.
  Beta-binomial pseudocounts give the discrete analogue:
  `(alpha + support) / (alpha + beta + support + counter)`,
  shrinking thin ledgers toward the route prior. Counting only —
  no fitted model, no ML component, no LLM inside.
- **Construction vs elaboration and detail accounting (Addis,
  Wong & Schacter 2007, Neuropsychologia 45:1363-1377; Levine et
  al. 2002 Autobiographical Interview).** Imagining recombines
  elements of previous experiences; internal (event-specific)
  details index episodic specificity, external details are semantic
  or off-event material. A scene with zero recombined lived
  fragments is a semantic scaffold and must be labelled and scored
  as one. Seed words inserted by the prompt path are external by
  definition.
- **Scene coherence (Hassabis, Kumaran, Vann & Maguire 2007, PNAS
  104:1726-1731).** Imagined experiences without hippocampal
  binding lack spatial coherence — fragmented images, no holistic
  setting. Coherence is bound relations among elements, not word
  presence; a list of seed words is the fragmented condition.
- **Source monitoring (Johnson, Hashtroudi & Lindsay 1993,
  Psychological Bulletin 114:3-28).** Origin tags (lived /
  simulated-from-fragments / schematic) must stay exact; fluency
  of composed text never upgrades the tag or the fidelity number.

## Mechanism built

`task_engine.py`: `_confidence_ledger` replaces floored formulas on
every route (full pipeline, tier-0 operator, belief file,
rehearsal register). Support/counter terms, route priors
(full-done 2/2, hypothesis 2/2 (its counter unit carries the discount), abstain 1/3, tier0 2/2,
belief/rehearsal 2/2), no floors anywhere. `_confidence_ceiling`
(abstain 0.35, unnamed done 0.30, hypothesis 0.62, sceptic 0.45,
no-grounding 0.45/0.50, tier0 0.68, unknown-words 0.10, absolute
0.95) is applied last — after bias correction, belief/rehearsal
routes and headline demotion, and before provenance is stored, so
the stored prediction is the published number. Additive
`confidence_ledger` field publishes support/counter terms, prior,
ceiling and capped flag. Semantics: confidence is the estimated
probability the headline mechanism is grounded and would work;
for an abstention, the probability the best partial structure held
would have been correct — hence graded low, never a constant.

`mind.py imagine()`: fidelity denominator is every seed content
word (negated wall words excluded as constraints, not scene
elements); working anchors stay at most four, dropped words are
named in `dropped_seed`. A seed word counts bound only inside a
lived fragment or edged to another scene element; inserted words
are external details. Composite fidelity is
`0.4*bound_coverage + 0.3*detail_ratio + 0.3*coherence` with
ceilings: schematic-only 0.45, weak binding 0.65, wall violation
0.35. `simulation_present` is true only when lived fragments
exist; additive `scene_present`, `construction` and
`fidelity_detail` fields; `score` and `coherence` publish the
measured values instead of constants 0.3/0. Echoing seed words in
prose no longer counts as binding or against drift.

## Tests

`tests/test_calibration_ledger.py`: abstention resolution pair
(empty vs partial structure differ by at least 0.08, both under
ceiling), identical ledgers identical numbers, familiarity earns
nothing, irrelevant associates subtract, no floors, ceiling-last
against the live 0.35+0.084 breach, tier-0 discrimination by
derived count, imagine schematic honesty with dropped seed named
and fidelity at most 0.45 without fragments.

## Honest limits

This round fixes measurement honesty, not generation depth:
imagine simulation fragments are still often absent, aggregate
decomposition and asked-quantity coverage remain open (next
briefs), and stratified recalibration from feedback bins is
designed but not yet wired. Strict grade unchanged ~60-63/100.
