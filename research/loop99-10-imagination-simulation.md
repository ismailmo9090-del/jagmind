# Loop 99, round 10 — imagination / episodic simulation

Date: 2026-12-27. State in rotation:
imagination/episodic simulation (next:
creativity/bisociation). Files: `generation.py`
(detail accounting, scene slots, temporal-distance
budget, specificity carryover, simulation value in
candidate ranking), `mind.py` (emitted recall/scene
primes specificity; imagine horizon), `api.py`
(additive `horizon_days` on `/imagine`),
`tests/test_imagination_simulation.py`.

## Research (this round, verified sources)

- Schacter, D. L. & Addis, D. R. (2007), constructive
  episodic simulation hypothesis; Schacter (2016),
  "Remembering the past and imagining the future",
  *Memory Studies* 9:245-255 (PMC5289412). Future
  simulations are built from retrieved details of
  specific past experiences, flexibly recombined into
  novel events; the same flexibility produces
  miscombination and source-confusion errors. Semantic
  memory also scaffolds future thinking (Irish et al.
  2012, cited there), so a simulation's episodic and
  semantic contributions are separable quantities, not
  one fluency score. Engineering implication: JagMind
  recombined two lived fragments with provenance, but
  never accounted how much of the resulting scene was
  episodic detail versus semantic filler — a schematic
  scene scored like a detailed one.
- Madore, K. P., Gaesser, B. & Schacter, D. L. (2014),
  *J Exp Psychol Learn Mem Cogn* 40:609-622
  (PMC4006318); Madore & Schacter (2016), *Q J Exp
  Psychol* 69:285-298 (PMC4545482); Madore, Jing &
  Schacter (2019), *Memory* 27:250-260 (PMC6339596).
  An episodic specificity induction — brief training
  in recollecting details of a past experience —
  selectively increases internal (episodic: who, what,
  where, when) details in later remembering and
  imagining, with no effect on external (semantic,
  off-topic) details and no effect on picture
  description. The targeted process is event
  construction: assembling and maintaining a scenario
  of settings, people and actions. Engineering
  implication: recent detailed recall should carry
  over into the next simulation's internal-detail
  budget; JagMind had no such state, so recall and
  imagination were independent modes.
- Trope, Y. & Liberman, N. (2003), "Temporal
  construal", *Psychological Review* 110:403-421;
  Liberman, Sagristano & Trope (2002), *J Exp Soc
  Psychol* 38:523-534. Temporally distant events are
  represented in higher-level, abstract, schematic
  terms (the why, central features); near events keep
  concrete, incidental detail (the how). Engineering
  implication: a simulation's detail density should
  fall with its horizon; JagMind used one fixed
  fragment size for every imagined future.
- Episodic future thinking and choice (carried from
  the 09:35 audit, verified then): Bulley, Henry &
  Suddendorf (2016), *Review of General Psychology*
  20:29-47 — explicit future simulation with its
  affective consequence makes delay choice flexible,
  and an uncertain future can rationally favour
  immediacy; Peters & Büchel (2010), *Neuron* —
  subject-specific episodic cues reduce delay
  discounting. Engineering implication: simulation
  must price selection, not decorate thought, and
  uncertainty must be able to flip the sign.

## Gap found in JagMind

`generation.py::_imagine_cand` already recombined
fragments from two distinct lived episodes with
provenance, need steering, one counterfactual branch
word and a simulated-not-lived label. Missing: (1)
internal-vs-external detail accounting; (2) scene-slot
structure (who/what/where/when/feeling from episode
provenance); (3) a temporal-distance detail gradient;
(4) specificity carryover from recent detailed recall;
(5) any downstream price — simulation value never
entered candidate ranking, so a detailed likely scene
and a schematic unlikely one bid identically.

## Mechanism implemented

- Detail accounting on every simulation (additive
  `simulation.detail`): chain words borrowed from a
  fragment episode are internal detail; need, branch
  and anchor words no fragment contained are external.
  Ratio, counts, budget, carryover, horizon and
  temporal distance are reported. The no-episodes path
  is honestly all-external with ratio 0 and value 0.
- Scene slots (additive `simulation.scene_slots`):
  who (fragment persons), what (fragment words), where
  (internal words in place/location/world fields, empty
  when none — never invented), when (fragment episode
  ids), feeling (fragment emotion tags).
- Detail budget per fragment = 1 + int((1 - distance)
  + 1.5 * specificity + 0.5), clipped to 1..3, where
  distance is log-scaled horizon (1 day ~ 0.12, 365
  days = 1; no horizon = 0.5). No horizon and no
  carryover keeps the old budget of 2 exactly; a
  year-ahead scene drops to 1 (gist), a primed
  near scene rises to 3.
- Specificity carryover: `Generator.note_emitted`,
  wired into the tick EMIT path — an emitted
  recall/scene raises specificity toward 1 in
  proportion to its chain length; any other emitted
  thought decays it by 0.7. It changes the next
  simulation's fragment budget, so it is loop
  behaviour, not a report.
- Simulation value (additive `simulation.value`):
  valence from fragment emotion tags plus a need-
  prospect term when the need word is in the scene;
  likelihood from shared words and a lived-edge
  branch; uncertainty from external share plus a
  single-fragment penalty. Steering value =
  valence * likelihood * detail ratio - 0.2 *
  uncertainty (positive prospects only), added to
  candidate ranking at weight 0.25. Uncertain
  schematic scenes bid down; detailed likely ones
  bid up.
- `/imagine?horizon_days=` (additive, default off)
  threads through `mind.imagine` to the generator for
  that call only.

## Honest limits

- Internal detail is word-level provenance, not the
  Autobiographical Interview's clause-level scoring;
  who/where slots are only as rich as episode metadata
  (person/emotion tags, node fields) actually held.
- Specificity carryover is in-memory generator state;
  it does not persist across redeploys, and one emitted
  recall is a weaker induction than the laboratory
  protocol — the direction is modelled, the dose is
  an engineering choice.
- Valence reads stored emotion tags only; an untagged
  lived fragment contributes no affect, and the
  need-prospect term is a constructed prior, not a
  measured forecast.
- The largest gaps remain grounded mechanism
  generation on agent asks (tea-stall still honest
  low_confidence) and seconds-scale ask latency.
  Strict grade unchanged at ~60-63/100, human-like
  thinking ~40%. Not 99; the loop continues.
  Next state: creativity/bisociation.
