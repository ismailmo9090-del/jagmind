# JagMind blueprint round — human-inspired cognitive architecture (2026-12-29)

This document records one implementation round: the owner blueprint
`JAGMind_Prompt.txt` (863 lines, sections 1-14, ending mid-sentence)
plus `JAGMind_Prompt_part2.txt` (183 lines, completing section 14 and
adding sections 15-19), implemented in stages 1-8 on top of the
existing codebase at audit HEAD `13bee41`, reaching HEAD `90115a3`
before this document. Nothing was rebuilt from scratch; every
mechanism landed inside the existing 25 root `.py` files. The API
gained fields and routes additively; no existing route shape was
removed.

Standing constraints governed the whole round and override the
blueprint where they conflict: no LLM inside JagMind (the calling
agent lends verbalisation, proposal, critique and execution power
through the `agent_power` contract), no template frames deciding an
answer, no new ML component, English-only mind, owner examples only
as test fixtures, and honest grading. JagMind is not claimed to be
conscious or to literally think like a human; these are practical
computational mechanisms inspired by cognitive science.

## Starting point, stated plainly

Stage 0 audit (2026-12-29, HEAD `13bee41`, live build equal to HEAD):
16 capabilities mapped, 7 working, 9 weak, 0 wholly missing at top
level, but three load-bearing sub-capabilities missing — targeted
research, autonomous experimentation, procedural memory. The blind
evaluation of 2026-12-28 is the baseline this round is measured
against: 24 fresh tasks, JagMind arm 10 wins / 3 losses / 11 ties,
but contribution audit showed JagMind supplied the actual mechanism
in only 1/24, abstained `low_confidence` in 17/24, and the calling
agent rescued 21/24. Strict grade about 60-63/100, human-like about
40%. The audit traced that signature to code: mechanism generation
bounded by roughly 25 hand-written operators with no general
composition, and a grounding gate that made novel-but-derivable
mechanisms abstain by construction.

## What was implemented, stage by stage

### Stage 1 — Memory architecture (blueprint sections 4, 5, 15)

Commits `ae15e18`, `a7072ac`, `e6b995e`, plus follow-up fixes
`54f3d42`, `35935df`, `d35e27c`, `2a3679f`, `683aa9f`, `653f2d0`.

- Selective encoding: permission is a hard gate before any storage
  or predictor training (`permission=False`, or ambient input
  without explicit `permission=True`, stores nothing). Eight signals
  computed from real state — novelty against graph and recent
  episodes, goal relevance from open questions and goals, future
  usefulness, contradiction against stored relations, pattern,
  importance, source trust tier, permission — decide full encode,
  gist-only, duplicate-merged, or skipped. The decision is
  observable (`encoding`, `keep_score`, `signals`) and stored on
  the episode row. Contradiction raises the keep score and both
  sides stay stored; nothing is silently overwritten.
- Low-trust input is gist-only and never promoted to typed relations
  or facts. Near-duplicates reinforce the stored episode with
  `also_sources` provenance instead of duplicate rows, and repetition
  still teaches the graph (PPMI evidence) without inflating support.
- Adjacency no longer welds words into untyped semantic links: typed
  relations link their endpoints; remaining pairs link as explicit
  `co_observed` low-confidence rows, excluded from typed relation
  slates by default.
- Procedural memory (section 4D, previously missing): procedure
  records with preconditions, steps, expected results, limitations,
  failure cases, validation method, support ids, success/failure
  counts and confidence from the outcome record. Writers are real:
  deliberate feedback outcomes, repeated method success promotion,
  and experiment report-backs. `feedback(procedure_id=)` closes the
  outcome loop.
- Persistence hygiene: graph/fact learning is journaled (previously
  up to about 30 minutes of learning could be lost on redeploy),
  SQLite synchronous mode raised from OFF to NORMAL, and an auth
  warning is emitted when owner gating is unset.

Capability gained: observation admission is now selective and
permission-gated instead of unconditional; reusable methods exist
as inspectable records; learning survives redeploy better.
Tests: `tests/test_selective_encoding.py`,
`tests/test_procedure_reflection_records.py`,
`tests/test_persistence_journal.py`.

### Stage 2 — Associative retrieval (sections 4C, 6)

Commit `764f2cc`, fix `1ef72ec`.

`store.recall` expands cue terms through PPMI meaning neighbours
and graph neighbours before the lexical LIKE pool is fetched, so a
paraphrased cue sharing no content words with the stored wording can
still retrieve the episode. Expansion matches weigh below direct
encoded cues, are labelled `expansion_matched_terms` with
cue/via-word/strength, and never move direct recall scores.
`score_parts.components` exposes relevance, recency and importance
explicitly (the Generative Agents retrieval triad, computed, not
LLM-rated). Embeddings rebuild once on a small lived store with
none; corpus-scale recall never pays a rebuild. No vector-only
retrieval: PPMI and graph distance are the compliant substitute for
embeddings under the no-new-ML rule.

Capability gained: paraphrase recall where the old lexical prefilter
missed by construction. Test:
`tests/test_semantic_recall_expansion.py` (paired bridge/no-bridge
paraphrase control).

### Stage 3 — Reflection (section 10)

Commit `a7072ac` (shared with Stage 1 records).

Reflection records carry structured claim entities/relations,
evidence memory ids, confidence, derived-from and contradicts
links, merging by signature; originals are never overwritten.
Writers: consolidation co-occurrence patterns (at least 3 episodes,
claim exactly what the evidence entails) and repeated successful
outcome-marker chains, with counts set from evidence so repeated
sleep cannot inflate them. Generation actually reads both record
types: candidate ranking and evaluation add a record bonus — proven
procedure overlap bids up, failure-prone overlap bids down,
reflection overlap bids up by confidence — with
`procedure_support`/`reflection_support` ids on the candidate for
audit. Records are retrievable (`recall_records`, mind recall
`records` field).

Capability gained: derived higher-level records exist, are linked
to supporting memories, and measurably steer candidate ranking
(proven by with/without tests, not by module existence).

### Stage 4 — Curiosity (section 7)

Commit `f2bd1e6`.

Gap detectors emit structured gap records (missing, contradiction,
weak hypothesis, unexplored alternative, repeated failure,
unexplained pattern) with entities, known/unknowns and belief state.
Ranking uses an expected-information-gain style computation —
uncertainty times reducibility times goal relevance, divided by
cost and risk — instead of a fixed order. Queue discipline: dedup
by gap signature, refractory period after dispatch, per-gap attempt
cap, exploration budget; a dispatch store persists queue state.
Question slots are emitted structured; the calling agent verbalises
the actual question.

Capability gained: curiosity output is a ranked, budgeted,
loop-prevented queue of structured gaps rather than templated
question sentences. Test: `tests/test_curiosity_gaps.py`.

### Stage 5 — Imagination (sections 6, 8)

Commits `7e9e4a1`, `f7638a5`, `764bb94`, `90115a3`.

- General mechanism composition: slot vocabulary is induced from the
  task at runtime (stock, rate, groups, interval, protected subset,
  constraints); generic moves — buffer-priority, sequence, feedback
  threshold, inversion, constraint relaxation, pooling, relation
  transfer — compose over those slots with arithmetic actually
  computed and formula inputs named. Inversion, first-principles
  decomposition and constraint relaxation (blueprint strategies
  C/D/F) are move types, not prose. Structured
  `mechanism_candidates` are primary; text is a rendering of slots.
- Derived-confidence tier: a composed mechanism whose preconditions
  check and arithmetic closes may emit with provenance `derived`
  instead of abstaining solely for lacking stored grounding.
  Infeasible stated arithmetic abstains with the shortfall named; a
  protected subset without stock never headlines. This directly
  addresses abstention-by-construction, the 17/24 signature.
- Associative contract: every association carries memory ids,
  relation type, confidence, potential usefulness, a structured
  `why_connected` bridge path and a provenance tier
  (stored/book/stated/speculative). Idea skeletons are labelled
  `kind=association_cue`, `is_mechanism=False` — a transferred arrow
  is never presented as a mechanism.
- Bound scene imagination: scene state with entities, relations and
  a drift ledger; invented elements are labelled; imagine has a
  deadline, and a deadline-partial chain is labelled staged seed
  only, never presented as a bound scene.

Capability gained: mechanism invention is no longer bounded to the
pre-written operator list for slot-shaped tasks, and composed
mechanisms can emit honestly instead of abstaining. Tests:
`tests/test_general_composition.py`,
`tests/test_associative_contract.py`,
`tests/test_imagine_bound_scene.py`.

### Stage 6 — Deep exploration (section 9)

Commit `2fd5e12`, report-back in `0ab71a7`.

JagMind cannot browse or execute under the no-LLM-inside and
no-server-key constraints, so exploration is a dispatch contract:
structured research dispatch records (question slots, known,
unknowns, budget, stop rules, permission scope, `requires_approval`,
`research_performed=False` until reported) emitted in the
`agent_power` contract. The calling agent executes with its own
tools and reports back via `/agent/report` with `dispatch_id`;
report-back selectively encodes new observations, updates beliefs
and closes the dispatch. Unreported dispatches expire and requeue
with attempt counts; identical denied dispatches are refused.
JagMind never claims research it did not perform.

Capability gained: a curiosity question can now become a targeted,
budgeted research task for the agent and the finding returns into
memory — the previously missing targeted-research loop, cut along
the internal/external action line. Test:
`tests/test_exploration_dispatch.py`.

### Stage 7 — Evaluation and learning (sections 11, 12)

Commit `7400be7`.

Per-candidate structured scorecard with separately computed
dimensions (novelty relative to JagMind memory, usefulness,
feasibility, complexity, cost, reliability, evidence, impact, risk,
limitations); feasibility or contradiction below floor vetoes
regardless of novelty, so no blended score hides a fatal dimension.
Critic slots name the weakest precondition, missing evidence and
simpler-alternative checks for the agent to verbalise and challenge;
improved candidates re-enter through the same gate, original and
improved both preserved. Experiment proposal emits an experiment
dispatch with hypothesis, predicted outcome and smallest-test slots;
report-back compares actual versus predicted, a failure report
demotes the procedure and appends the failure case, and a
`simulated` flag is mandatory — simulated outcomes update derived
memory in tests but are never counted as real-world learning or
used for confidence promotion. Global-originality claims are
banned: novelty is explicitly relative to JagMind memory unless a
research dispatch checked externally.

Capability gained: evaluation is dimensional with vetoes, critique
has an independent (agent) leg, and learning from outcomes —
including failures — is a recorded mechanism. Test:
`tests/test_evaluation_experiment.py`.

### Stage 8 — Main integration (sections 13, 14, 16)

Commits `cf4624a`, `0ab71a7`, `53e7b80`, latency/payload fixes
`d8d4fd1`, `2fc9581`, `f91ab41`.

An explicit cognitive controller classifies the task and routes an
operation plan (retrieve, ask, explore-dispatch, imagine-candidates,
evaluate, critique, experiment-propose, respond) over the existing
pipeline and parallel streams — no second agent loop. Simple recall
skips imagination and dispatch; creative tasks run
retrieve-associate-compose-evaluate. Per-operation latency budgets
are enforced with remaining-budget caps and incumbent-first partial
emission (`partial=true`, skipped stages listed). Observability
records state which memories were retrieved, why a connection was
generated (bridge path and scores), which exploration questions
were selected, how candidates were evaluated, why the controller
chose its plan, and per-stage milliseconds — structured evidence,
not hidden chain-of-thought. The section 16 deterministic
cognitive-loop test runs the blueprint fixture (test harness only,
never seed or production code) paired with a fresh-domain twin of
the same structure, asserting storage, direct and distant retrieval
with bridge, candidate diversity, assumptions/unknowns, dispatch,
scorecards, experiment proposal, simulated report-back labelling,
and originals preserved byte-identical. Memory inspection and
correction routes were added additively (`/memory/{kind}/{id}`,
`/memory/correct`, owner-gated like existing memory routes).

Capability gained: selective activation by task complexity with
budgets and an auditable routing record; the full loop is covered
by a deterministic test. Tests: `tests/test_controller_routing.py`,
`tests/test_cognitive_loop_blueprint.py`.

Test infrastructure was also repaired (`3f7b7fb`, `d55281c`,
`8d5fc7a`, `acef8ff`): a runner for `tests/` plus the eval unit and
the `test_mind.py` monolith, which previously failed at HEAD on a
payload-size cap. At `90115a3` the full suite stands at 60 pass /
0 fail / 2 skipped (environment), 25 root `.py` files, clean tree.

## Research foundation — papers verified

All five blueprint section 3 papers exist; none is fabricated.
Verification was done against publisher, arXiv and PubMed pages;
claims beyond abstracts/highlights are marked unverified where full
text was not read. Two are human-cognition reviews, two are
LLM-agent architectures whose LLM placement does not transfer under
the no-LLM-inside rule, and one is a position sketch with no
empirical evaluation.

1. Benedek, M., Beaty, R. E., Schacter, D. L. & Kenett, Y. N.
   (2023). "The role of memory in creative ideation." Nature
   Reviews Psychology 2(4), 246-257. DOI 10.1038/s44159-023-00158-z.
   Perspective/review. Verified at abstract level: the MemiC
   framework — controlled retrieval, semantic and episodic memory,
   constructive memory processes, differential recruitment at four
   stages (memory search, candidate idea construction, novelty
   evaluation, effectiveness evaluation); memory as both foundation
   and fixation constraint. Full text paywalled; stage-internal
   details beyond the abstract are unverified and were not used as
   design requirements. Used here for: stage-differentiated
   retrieval modes and separate novelty/effectiveness evaluation.
2. Beaty, R. E. & Kenett, Y. N. (2023). "Associative thinking at
   the core of creativity." Trends in Cognitive Sciences 27(7),
   671-683. DOI 10.1016/j.tics.2023.04.004. Review; verified from
   abstract/highlights (PubMed 37246025). Associative thinking as
   search/navigation through a semantic memory network; highly
   creative people travel further, switch subcategories more, and
   make larger leaps; free versus goal-directed association. The
   exact forward-flow operationalisation is partially verified
   (secondary summary). Used here for: association as measured
   graph traversal with a bridge path, distance/leap diversity
   metrics. Human creativity correlations are not performance
   targets; leaps without a bridge are noise.
3. Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang,
   P. & Bernstein, M. S. (2023). "Generative Agents: Interactive
   Simulacra of Human Behavior." arXiv:2304.03442; UIST '23.
   Verified: memory stream, retrieval by relevance/recency/
   importance, reflection stored back into the stream, recursive
   planning; 25-agent sandbox demonstration. Exact ablation numbers
   seen only in a secondary summary — unverified, not cited. Used
   here for: the retrieval triad as explicit score components and
   reflection as a stored, linked, retrievable record. Does not
   transfer: the LLM does parsing, importance rating, reflection
   synthesis and planning in the original; "complete record of
   everything" contradicts selective encoding and privacy rules.
4. Sumers, T. R., Yao, S., Narasimhan, K. & Griffiths, T. L.
   (2023). "Cognitive Architectures for Language Agents."
   arXiv:2309.02427. Framework/survey, verified at abstract and
   skimmed full text. Working/episodic/semantic/procedural memory,
   internal versus external actions, decision procedure. Used
   here for: the memory taxonomy mapping and the internal/external
   split that justifies the dispatch contract. Does not transfer:
   LLM-as-core placement, and prompt-template "procedures" —
   JagMind procedures are learned, inspectable records.
5. Lewis, P. R. & Sarkadi, S. (2023). "Reflective Artificial
   Intelligence." arXiv:2301.10823. Position/architecture sketch,
   not an empirical result, and not the Reflexion paper (Shinn et
   al., arXiv:2303.11366 — different work; its benchmark numbers
   must not be imported under this citation). Verified from
   abstract and excerpts: reflection separated from
   decision/action, tiered reflective processes, what-if
   consequence checking with veto power. Higher-tier details were
   not fetched — unverified, not designed against. Used here for:
   reflection/critic as a separate pass that can block emission or
   force abstention, and predicted-outcome comparison on experiment
   report-back. The blueprint's "reflection can improve agent
   behavior" is a hypothesis in this source, not a demonstrated
   result.

Jointly the five license: stage-differentiated memory use,
association as measured traversal with a bridge, reflection and
procedure as stored linked records, and the internal/external
action split. None licenses consciousness or human-like claims.

## Dispatch contract — division of labour

JagMind performs internal actions: observe/encode selectively,
retrieve, associate, detect gaps, compose mechanism candidates,
evaluate on a scorecard, propose research/experiment/critic
dispatches with budgets, stop rules and permission scope, and learn
from report-backs. The calling agent performs external actions:
verbalising structured records, proposing variants, critiquing,
searching, running experiments, and any consequential act — under
its own permission rules, reporting back with `dispatch_id`,
outcome, evidence references, actual-versus-predicted and the
mandatory `simulated` flag. `/agent/protocol` declares
`server_llm:false` and the `agent_power` contract. JagMind cannot
self-approve a `requires_approval` dispatch, refuses to re-dispatch
a denied action unchanged, expires unreported dispatches instead of
assuming them done, and never marks simulated outcomes as real
learning.

## Honest limits

- Mechanism composition covers slot-shaped tasks (stocks, rates,
  groups, intervals, protected subsets, stated constraints). A
  mechanism family outside the generic move vocabulary still
  abstains or returns a labelled association cue; there is no
  operator induction from first principles for arbitrary qualitative
  domains. Whether the derived tier moves the blind mechanism rate
  above 1/24 is an empirical question for fresh-task evaluation,
  not settled by unit tests.
- The critic's internal leg is still the same heuristics that
  generated the candidate; independence comes only from the agent
  critic dispatch and experiment report-back, which depend on the
  agent actually executing and reporting.
- Recall expansion is PPMI/graph based and corpus-bound; paraphrase
  gains are measured on paired tests, not guaranteed generally, and
  book-corpus neighbours can still crowd lived memory (provenance
  tiers label this; labelling is not a cure).
- Reflection claims are exactly what co-occurrence/outcome evidence
  entails by construction — conservative, and correspondingly
  shallow. Procedure confidence decays only through reported
  outcomes.
- Scene imagination binds entities and relations with a drift
  ledger; it is not a physical simulator and invented elements,
  though labelled and capped, remain invented.
- Latency budgets are cooperative: stages check deadlines and
  frontiers are capped, but a single stage can still overrun its
  estimate; partial results are flagged, not hidden.
- The corpus (ConceptNet/WordNet-derived graph) still dominates
  node count over lived memory; book associations can surface as
  structure, honestly labelled by provenance tier.
- Feelings/homeostasis appraisal remains keyword-based and
  negation-blind; character presets modulate salience only.
- Nothing in this round demonstrates consciousness, human-like
  thinking, or global originality of generated ideas. Novelty is
  relative to JagMind memory unless externally checked by dispatch.
