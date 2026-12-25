# JagMind Architecture Map: Capability → Mechanism → Gap → Build

Audit basis: main at `dade00b` (2026-12-25), 25 `.py` files, corpus 71,506
concepts / 220,000 edges / 158,906 typed relations (ConceptNet CC BY-SA +
WordNet). Live: https://jagmind.onrender.com

## Current system in one paragraph

One integrated tick loop (sense → predict → broadcast → enrich → generate →
emit-gate → learn → dream) over a SQLite store (single connection, WAL) holding
nodes/edges/episodes/facts/relations/people/markers/provenance. Agent tasks run
spreading activation (2-hop, source fan damping, field priors, sense coherence,
PPMI semantic channel), tiered evidence (lived > request > book, book arrows
need lived corroboration), headline synthesis or labelled hypothesis, honest
`low_confidence` abstention. English-only; the calling agent is the language
sense and translates. No LLM calls in the thinking loop.

## Map

| Capability (human) | Current mechanism | Gap | Build (this mission) |
|---|---|---|---|
| Perception / gist+detail | RSS/weather senses, episode ingestion gate | Senses thin; gist/detail not separated in output | Tag sense material provenance; keep (roadmap) |
| Attention | Workspace salience competition, 5 slots | Single broadcast; unattended material not retrospectively searchable | Parallel streams exist (thinking/seeing/feeling/consolidating); arbitration metrics (roadmap) |
| Working memory (~4 chunks) | Sentence stack, workspace slots, graded activation over 72k concepts | Peak rescale destroys absolute faintness → irrelevant slates look real | **Raw peak preserved into confidence/slate quality; target-side fan damping; per-channel caps** |
| Episodic memory | Verbatim episodes, recall = overlap × recency × mood × workspace, score_parts | Substring matching; provenance only for best skeleton; ask has no provenance_id | **Ask/candidate provenance + source tier/age/corroboration on evidence items** |
| Semantic memory | Typed relation graph, book vs lived labels, corroboration gate | No inferred relations (isa-inheritance): planets→gravity chain missing though earth-isa-planet + earth-has-gravity exist | **Inferred-relation layer in chain expansion, labelled `inferred:isa`, discounted** |
| Procedural / habit | Method metacognition (per-method success rates), habit arbitration implicit | Habits not versioned/retired explicitly | Roadmap: versioned routines |
| Prediction | Word-transition predictor, surprise, curiosity verify | Prediction over word forms, not outcomes; confidence uncalibrated count | **Calibrated confidence: relevance-weighted evidence, outcome-scored calibration, abstain threshold** |
| Imagination | Imagine mode, REM recombination in dream, counterfactual wording | Counterfactuals never computed; not in task output | **Computed counterfactuals: remove headline lever, recompute outcome delta + alternative path, SPOF warning** |
| Language | English-only gate, language-sense task for agent, A–G loop | Ask focus errors (body vs vaccines) partly fixed by subject anchoring | Continue calibration |
| Reasoning | Evidence synthesis, hypothesis from associates, critic instructions | Generation/checking separation is prompt-side only | **Counter-evidence + bias flags in inner_state (disconfirmation stream)** |
| Creativity | 5 thought forms + skeletons, form fatigue, template metric = 0 | Question form 40%, causal content 14.3%, novelty decaying 0.22 | **Cause candidates from typed cause/intervention relations; form quota; causal_content metric; novelty from prediction error + recovery** |
| Emotion/homeostasis | 7 needs, appraisal, feelings diversity 1.0, steering bias | Steering effect on output weak/unproven | Metric: steering effect size in bench (roadmap) |
| Social / theory of mind | People models, social candidate in ticks, beneficiary guess | No stakeholder perspectives in task output; payer/operator/sceptic voiceless | **inner_state.perspectives[]: beneficiary, operator/payer, sceptic, known person — each grounded, objection carried** |
| Metacognition | Method stats, abstention, emit gate | Confidence = material count, not probability; no outcome record | **Calibration loop (above) + ECE/Brier/coverage-risk in bench** |
| Global workspace | Broadcast bus, salience competition | Losing candidates not re-entered with trace | Roadmap |
| Curiosity | Surprise mode, open questions, verify by headline overlap | No per-question information gain; generic teach-me ask | **curiosity_question naming the exact missing relationship in low_confidence output** |
| Sleep/consolidation | Dream replay, renormalisation, migration of junk nodes | Consolidation not versioned end-to-end | Roadmap: versioned consolidation |
| Belief revision | Contradicting thoughts on ticks, link weakening | No belief object/version history; task answers unchecked; evidence overwritten | **Beliefs table with version/supersedes/status; contradictions[] on task/ask; stale-belief leak = 0** |
| Bias guards | Sanity regexes, junk/sense gates, injection guard | No confirmation/base-rate guard; evidence fetches support only | **Counter-evidence fetch + loaded-pattern flag + bias_flags output** |

## Known defects targeted

1. Channel task `low_confidence` with irrelevant associates — corpus `channel`
   is feelings-field (canal/river/television); slate returned in full on
   abstention and counted into confidence. Fix: relevance-weighted confidence,
   target fan damping, slate annotation/suppression on abstention.
2. Ask book-fact relevance (vaccines → office → work → money) — endpoint-touch
   relevance + actionability shape reward. Fix: book facts must touch focus or
   1-hop typed neighbour; mechanism chains need intermediate relevance and
   field-distance penalty. (Partially landed in `8b87ad0`/`dade00b`; verify.)
3. Planets gravity chain — corpus gap, fixed by isa-inheritance inference.
4. Question form 40% / causal 14.3% — structural form mapping + causal
   under-measurement. Fix: cause generation + quota + honest metric.
5. Novelty decay — mechanical from recent-chain Jaccard and one-way node
   novelty decay. Fix: prediction-error novelty + time recovery + injection.

## Metrics that must move (bench/test)

- `calibration_ece`, Brier, coverage-vs-risk on labelled tasks
- `perspective_coverage`, `objection_grounded_rate`
- `counterfactual_delta` accuracy on synthetic graphs, SPOF precision
- `counter_evidence_rate`, stale-belief leak = 0, provenance completeness
- `causal_content` share, question-form share, novelty slope first100→last100
- Existing guardrails unchanged: duplicate emit ~0, template 0, stopword
  leak 0, ask relevance 1.0, feelings diversity 1.0, test_mind ALL OK

## Built 2026-12-25 (beyond-human round 1, live `4af8d2d`)

- Multi-perspective simulation + counter-evidence + bias flags in
  `inner_state` (bench: perspective_coverage 1.0, objection_grounded 1.0).
- Computed counterfactuals on the headline lever (bench coverage 1.0, mean
  outcome delta 0.348) + `curiosity_question` naming the missing relationship
  on every low-confidence task.
- Relevance-weighted calibrated confidence with raw-peak preservation and
  outcome-scored feedback (bench ECE 0.083, Brier 0.066, coverage@0.5 risk 0;
  unknown-task mean confidence 0.43 → 0.05).
- Isa-inheritance inferred relations in ask chains, labelled and discounted
  (planets → earth → gravity live; inferred planet-has-gravity when taught).
- Still open: belief versioning table, question-form/causal share, novelty
  decay, ask confidence field on all paths, steering effect size.

## Template purge (2026-12-25)

All emitted wording now composes from evidence/state atoms; fixed frames,
canned tails and phrase lists were removed across thought, task, feelings,
ask, story and sense surfaces. Per-surface frame share <= 0.0198, canned
phrases zero, same-chain different-evidence 10/10 distinct skeletons,
different tasks 24/24. Detail: template-purge.md.
