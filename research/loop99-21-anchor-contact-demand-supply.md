# Loop 99, round 21 — anchor contact, demand-vs-supply

Date: 2026-12-27. Core generation still first (owner
16:59 IST); ML permission withdrawn 17:13 IST, no ML
component; template ban and no-LLM-inside ban stand.

## Gaps found live (build 78710b2, defect hunts 18:20 + 19:00 IST)

- Imagine seed fidelity was measured but not enforced:
  a night-train conductor seed emitted a night/moon/sleep
  walk with seed_drift=true, fidelity 0.25,
  simulation_present=false. Fragments were chosen from
  lived episodes whether or not they touched the seed, so
  unrelated memory dressed as the requested scene
  (beekeeper -> farmer/farm/food, round 20).
- Demand-vs-supply arithmetic was missing: a tanker shape
  (6000 L, 80 houses, 100 L each) first false-done as
  "60 loads", then abstained after the capacity gate; a
  tailor shape (7 m cloth, 12 bags x 0.8 m = 9.6 m) still
  headlined a garbled skeleton as done, shortfall 2.6 m
  never computed, FOK 0.744 while wall words were missed.
- Checkpoint-feedback correction menu ("price, channel or
  pace") was a fixed frame pasted into a kitchen headline.

## Research (verified this round)

- Schacter & Addis 2007 (Phil Trans R Soc B 362:773-786),
  constructive episodic simulation: future scenes are
  built by flexibly recombining details gleaned from
  specific past events; the details must be *relevant* to
  the cued event. Addis & Schacter 2008 (Hippocampus
  18:227-237): anterior hippocampus tracks recombination
  of disparate details; disparateness is a cost, not free.
  Hassabis & Maguire scene construction: a coherent scene
  is maintained as one spatial context — fragments that
  do not touch the scene anchor do not belong in it.
  Implication: fragment admission needs anchor contact
  (seed word or its graph neighbourhood) and a
  distance-to-anchor cost; no contact anywhere means an
  honest schematic scene from the seed itself, labelled
  as such, not unrelated lived fragments in costume.
- Rationing under declared shortage: when verified demand
  exceeds supply in the window, some claims must receive
  less, later, or nothing; the accountable move is an
  explicit ration rule (equal share floor first, remainder
  by priority, burden audited) instead of implicit
  first-come distribution of harm. Shortage to be
  rationed = quantity demanded - quantity supplied.
  Implication: the operator derives need_total, supply,
  shortfall, cover percent and share per recipient from
  the task's own numbers, states the whole-items count
  when partial shares are useless, and never invents
  supply. When supply covers demand, no ration is
  proposed.

## Mechanism shipped

- generation._imagine_cand takes the full seed word list.
  Contact set = seed words present as nodes plus their
  graph neighbours. Fragment score carries a
  distance-to-anchor cost (-2.0 no contact, +0.6 per seed
  word touched). If no episode touches the contact set,
  the candidate is a schematic seed scene: chain from
  seed words and their own neighbours, fragments empty,
  anchor_contact=false, internal detail 0. Seed words not
  in the graph at all: fast honest None. Main simulation
  payload publishes anchor_contact and seed_words.
- mind.imagine drift gate: seeded imagine whose chain
  lost the seed and built no simulation is withheld as
  silent with an honest short reason, never emitted.
- deep_mind operator 15, demand-vs-supply: each/every
  recipient needs/takes/uses N unit, recipient count and
  supply of the same unit stated, supply < demand.
  Derived: need_total, shortfall, cover %, share each,
  full-items count. Batch-by-capacity still refuses
  per-recipient demand as container size.
- Checkpoint correction menu de-templated to the binding
  constraint.

## Honest limits

- Schematic seed scene is still word-level, not a spatial
  scene; simulation fragments remain episode-word sets.
- Demand operator covers the each-recipient shape only;
  aggregate demand vs supply (clinic 300 vs 500 Wh/day)
  still abstains honestly without naming the deficit.
- Latency unchanged this round (4.7-8.3 s live); Track B
  latency-pipeline brief (anytime/tiered cascade) is the
  next upgrade candidate.
- Strict grade unchanged ~60-63/100. Not 99.
