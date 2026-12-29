# JagMind Phase 2 — world model, simulation, hypotheses (2026-12-29)

Stages 9–16 implemented on top of `0831cf6` (live == HEAD at start).
Stage 17 (independent blind evaluation) is **not** done here and no
improvement claim is made beyond internal deterministic tests.
Constraints held: no LLM inside, no new ML, nothing template-based
(structured records out, agent verbalises), English-only, 25 root
`.py` files (engine in `predict.py`, integration in
`task_engine.py`, API in `api.py`, additive tables in `store.py`),
API backward compatible, simulated flag mandatory and stored in the
record, payload caps not raised.

## What was built, stage by stage

- **Stage 9 World model** (`predict.validate_world_spec`,
  `build_model_from_text`): typed model {entities with
  source-tagged properties (`stated|assumed|simulated`), relations,
  states, events, actions {preconditions, effects, cost},
  constraints, dependencies, transitions, outcomes, assumptions,
  unknowns, provenance}. Two inputs: (a) structured spec from the
  calling agent, validated, invalid pieces dropped with named
  errors; (b) task-text quantity parsing + existing
  `resource_wall_ledger` resources/walls. A partial model names its
  missing slots; no value or action is invented silently. A bare
  scalar in a spec is tagged `assumed`, never silently `stated`.
- **Stage 10 Simulator** (`simulate`, `simulate_scenarios`,
  `discovery_loop`): executes action plans over model state.
  Scenarios are parameter perturbations (demand scale + consumption
  effect scale, capacity scale, demand spike, network action
  unavailable, interruption pause, constraint tightening), not text.
  A perturbation that finds nothing to perturb reports
  `applied_perturbations: []` and is excluded from the robustness
  denominator. Step trace {trigger, preconditions, action,
  state_delta, errors, alternatives}; failures on unmet
  preconditions / violated constraints; comparison metrics
  {feasibility, margin, cost, robustness}. Deterministic:
  same model+scenario → byte-identical trace (asserted).
  Discovery loop: simulate → largest normalised failure deficit →
  computed revision (add reserve / reduce effect / reduce demand,
  tagged `assumed`, original preserved) → re-simulate; bounded by
  iteration/time budget, repeated-failure-pattern detection, and
  stop-on-no-improvement.
- **Stage 11 Recombination** (`recombine_mechanisms`): 8 operators
  (functional / mechanism / structural transfer, constraint-based,
  inversion, abstraction-reinstantiation, emergent combination with
  a coupling precondition, mechanism replacement) over mechanism
  structure (relations, action preconditions/effects, constraints),
  role mapping by property fit. Full Part 4 record fields,
  `analogy_is_proof: false`. Instantiable candidates are simulated
  before scoring; model-simulated outranks template-only in
  `evaluate_candidates` (bounded, named `simulation_adjustment`).
  `deep_mind.creative_recombination` is now labelled
  `template_only` / `rank_below: model_simulated_candidates`
  (headline behaviour unchanged, honesty labels kept).
- **Stage 12 Hypotheses** (`generate_hypotheses`,
  `update_hypotheses`): competing structured claims from gaps,
  candidate disagreement, simulation failures; {supporting /
  contradicting evidence ids, confidence, required investigation,
  EIG, cost, status, history}. Bayesian-odds updates; supporting
  one rival moves competitors the other way; same evidence id never
  counts twice; simulated evidence is logged but never moves
  confidence; pruning below 0.05 with a reason. Attention-ranked
  hypotheses steer which gap is dispatched first in
  `cognitive_loop`.
- **Stage 13 Attention + workspace** (`decide_attention`,
  `compress_workspace`): signals {goal relevance, novelty,
  importance, uncertainty, EIG, impact, time sensitivity, cost} →
  attend / ignore / remember / investigate / revisit; switching
  needs challenger > incumbent × 1.5 + margin; distraction guard
  caps switches. Feelings deficits steer weights (modulation only).
  Persisted problem workspace {objective, model_id, hypotheses,
  trace refs, evidence, assumptions, contradictions, open
  questions, candidates, next_action}; compression preserves
  decision-changing fields and demotes resolved branches to refs.
- **Stage 14 Prediction + counterfactual** (`make_prediction`,
  `score_prediction`, `prediction_calibration`, `counterfactual`):
  falsifiable prediction over a model property with evidence,
  assumptions, confidence, falsification condition; report-back
  with a numeric actual scores it (Brier + calibration bins);
  a miss names missing variables / possibly-wrong assumptions.
  Counterfactual = re-simulate with one flip (remove component,
  resource 10%, assumption false, alternative mechanism,
  simultaneous ops), labelled hypothetical, diff vs base naming the
  flipped assumption, outcome delta, hidden dependencies.
- **Stage 15 Metacognition + consolidation**
  (`evaluate_process`, `consolidation_pass`,
  `task_engine.consolidate_phase2`): post-task process record from
  scorecards/traces (candidates considered, rejection reasons,
  stopping reason, unsupported assumptions, repeated failure kinds,
  calibration state); strategy bias bounded to ±0.12 (inside
  existing method-bias scale), persisted and applied to future
  ranking, no core-rule rewriting. Consolidation (hooked into
  `Mind.dream`) re-evaluates open hypotheses / stale predictions
  into research questions in the gap queue; bounded,
  deadline-interruptible, no ambient collection.
- **Stage 16 Performance**: latency block gains
  `time_to_first_candidate_ms`, `simulation_ms`, `simulation_cost`,
  `simulation_skipped`; deadline checks inside simulation loops;
  simple recall skips simulation entirely (asserted). Measured on
  the fixed 5-task set × 3 (`tests/bench_phase2_latency.py`):
  baseline `0831cf6` median 4.2 ms / p95 4.8 ms / max 13.4 ms;
  after Phase 2 median 5.2 ms / p95 6.2 ms / max 10.7 ms (n=15,
  first run cold in both). Simple recall unchanged (~2.8 ms).
  `simulate_world_spec` (7 scenarios + discovery + persistence)
  median 3.2 ms. The +1.0 ms median is the cost of
  hypothesis/workspace/prediction persistence; no accuracy claim
  is made from speed.

Integration: `cognitive_loop` gains simulate / simulate_candidates /
recombine / hypotheses / attention / prediction / workspace stages
for creative/complex/research classes, `afford()`-gated, compact
projection (ids + metrics; full records in store). `agent_power`
contract describes the `world_spec` input and record discipline.
Additive API: `POST /world/simulate`, `GET /world/predictions`
(owner-gated), `GET /world/models/{id}` (owner-gated). Report-back
(`report_dispatch`) updates linked hypotheses and scores linked
predictions; simulated reports do neither as real learning.

## Worked example (computed, simulated — not a measurement)

Tank level 100 (stated), serve drains 30, plan = serve ×2,
constraint level ≥ 0:

- normal: 100 → 70 → 40, feasible, margin 0.40
- heavy_usage (demand ×2, consumption ×2): 100 → 40 → −20,
  constraint violated, infeasible
- low_resource (capacity ×0.5): 50 → 20, second serve
  precondition unmet (20 < 30)
- robustness 4/6 = 0.667 (network_failure perturbs nothing in
  this model and is excluded from the denominator)
- discovery loop revision: `add_reserve` +22.01 (deficit 20 × 1.1
  + 0.01, tagged assumed, original 100 preserved) → level 122.01 →
  robustness 1.0, stop reason `feasible_all_scenarios`

## Mechanism → capability mapping (research brief tiers)

Only claims the 2026-12-29 research brief verified are cited;
tiers are the brief's. Anything else is flagged unverified.

| Mechanism here | Capability | Brief basis |
|---|---|---|
| Structured state + explicit dynamics + bounded rollouts | simulate before acting, cheap rejection | Daw, Niv & Dayan 2005 model-based vs model-free arbitration (Tier A/B); functional decomposition of world models, not the neural implementation (Ha & Schmidhuber 2018; Hafner et al. 2020; Schrittwieser et al. 2020 — all ML systems, **not** imported) |
| Counterfactual re-simulation with one flip | hidden dependencies, load-bearing assumptions | Pearl structural causal models: abduction/action/prediction given a model (Tier A formal); Byrne 2005 fault lines as selection heuristic (Tier B) |
| Mechanism transfer by relation/property structure | cross-domain candidates that are structural, not lexical | Gentner 1983 structure-mapping; Falkenhainer, Forbus & Gentner 1989 SME (Tier A/B). Analogy ≠ proof; retrieval remains the weak point (Tier B) |
| Prediction records + Brier + calibration bins | confidence that means something measurable | Brier 1950 proper scoring (Tier A formal); Fleming & Dolan 2012 confidence dissociable from performance (Tier A/B); Guo et al. 2017 for recalibration method only |
| Attention scoring + switching guard; bounded workspace | prioritise, forced selection, decision-field preservation | Cowan 2001 ~4 chunks (Tier A/B; Miller 7±2 as capacity is Tier D, not used); Miyake et al. 2000 separable executive functions (Tier A) |
| Consolidation re-evaluation into research questions | abstraction without ambient collection | Diekelmann & Born 2010; McClelland et al. 1995 complementary learning systems (Tier A/B). "Sleep reliably produces insight" is Tier D and not claimed |
| Process evaluation + bounded strategy bias | improve strategy selection within testable bounds | Nelson & Narens monitor/control as used in existing code; brief §8 control policy |
| Novelty scored separately from simulated effectiveness | originality **and** effectiveness | Runco & Jaeger 2012 standard definition; Boden combinational/exploratory/transformational (Tier B definitional). P-creativity at most, with evidence |

Explicitly **not** claimed (brief Tier C/D): predictive processing
as a proven unified theory; grid-cell concept coordinates;
Dunning–Kruger as popularly told; counterfactuals from data alone;
analogy = embedding similarity; any human-like percentage or grade
from module counts. The Phase 1 numbers (baseline 1/24, mini-blind
8/14) remain reported, author-scored, not independently verified;
they were not reproduced as a rerun in this track.

## Tests

New deterministic tests (top-level assert scripts, picked up by
`tests/run_all.py`): `test_world_model_phase2.py`,
`test_recombination_hypotheses_phase2.py`,
`test_prediction_loop_phase2.py` — Part 17 A–M each with a
behaviour assert, plus scenario failure discovery, counterfactual
diff, opposite-direction hypothesis update, Brier/calibration,
attention switching, workspace compression survival, discovery
loop bound, simple-task no-simulation, fresh-domain twin.
Full quick suite: 66 files, 64 pass, 0 fail, 2 skipped-env
(fastapi/httpx absent in this environment; API routes are
compile-checked and wrap the tested `simulate_world_spec` entry,
but were not exercised over HTTP here — unverified surface).
`test_mind.py` monolith not run in this track (quick suite only;
its payload-cap task measured 15,232 chars in an approximate
setup vs 14,704 at `0831cf6`, under the 15,500 cap, but the exact
monolith setup was not reproduced).

## Honest gaps

- Text-only tasks usually yield a partial model (quantities and
  walls, no actions), so simulation does not run until the agent
  supplies a `world_spec`. That is the designed split, but it means
  simulation quality is bounded by agent-supplied structure.
- Candidate-variant simulation only binds when candidate entities
  overlap model entities/actions; otherwise the candidate is
  template-only for ranking purposes.
- Recombination role mapping is property-fit + order, not full
  SME alignment; greedy mapping can lock in wrong correspondences.
- Prediction scoring needs a numeric actual on report-back;
  qualitative outcomes do not score predictions yet.
- Hypothesis generation is structural (gap/candidate/failure
  shapes), not semantic; claims are records for the agent to
  verbalise and investigate, not explanations by themselves.
- No Stage 17 independent blind evaluation yet; internal tests
  verify contracts and computed behaviour, not generalisation.
