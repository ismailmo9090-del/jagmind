# Loop 99 Round 25 — Scene Binding: Seed Ledger, Construction Pre-Pass, Fast Schematic

Date: 2026-12-27. Core-generation round (owner priority override
16:59 IST): grounded mechanism + imagination seed fidelity +
latency first; state rotation in research briefs only. Research
and upgrade ran in parallel (Track B values-tradeoff brief,
Track C defect hunt 21:20 IST).

## Verified live defects driving this round

- Imagine (defect hunt 21:20, live 6c17caf): beekeeper/lantern/
  flooded-orchard seed returned honest silence after 2.13s,
  seed_fidelity 0.25, drift true, simulation_present false,
  chain beekeeper->farmer->crops->rain — yet score 0.778,
  coherence 0.817, gate.ok=true claimed success on a failed
  scene. Earlier rounds: silence after 7-13s, fidelity measured
  as bare word presence.
- Grounded rate task (same hunt): clinic generator 18L/10h
  returned false done 0.484 after 13.62s, headline led by a
  weather leak, no schedule arithmetic. Values tradeoff
  abstained honestly but took 10.98s and misread the wall.
  Epistemic-access task (untold stranger's dream) returned
  false done with shop/offer template residue. Declared 2.5s
  latency budget still unenforced on the full tier. These
  remain open; this round fixes the imagine half.

## Mechanisms with evidence

### Scene construction is binding, not element retrieval

Hassabis, Kumaran, Vann & Maguire (2007, PNAS 104:1726-1731,
PMC1773058): hippocampal amnesic patients asked to imagine new
experiences produced fragmented images lacking spatial
coherence; the hippocampus provides "the spatial context into
which the disparate elements of an experience can be bound."
Hassabis, Kumaran & Maguire (2007, J Neurosci 27:14365-14374)
define scene construction as generation, maintenance and
visualization of complex spatial contexts, distinct from
imagining single objects. Consequence: the seed phrase supplies
elements AND their intended binding; fidelity must measure
bound seed elements (place/entity/objects in one scene), not
word presence in a chain. JagMind now parses a seed constraint
ledger (place/entity/objects/goal/time/walls from node fields
and stated constraint phrases) and reports seed_coverage,
internal_boundaries, continuity_dims, unbound_seed,
wall_violations and broken_dimension separately, never blended.

### Construction precedes elaboration, and is the cheap phase

Addis, Wong & Schacter (2007, Neuropsychologia 45:1363-1377):
event simulation splits into a construction phase (event in
mind, button press) then elaboration (detail filling);
hippocampal recombination signal concentrates in construction.
JagMind previously did the reverse: up to two full gated ticks,
drift checked afterwards, hence seconds to silence. Now a
bounded construction pre-pass runs first (fragment preselection
capped at top-12 by contact/need overlap, bridge checks 6x6
with memoised edge lookups, counterfactual branch sources
capped). If no lived fragment touches the seed, the labelled
schematic returns at once; if the seed is absent from the
graph, honest silence names the missing piece immediately.
One gated tick maximum when seeded.

### Semantic scaffold simulation, honestly labelled

Schacter & Addis (2007, Phil Trans R Soc B 362:773-786):
constructive episodic simulation recombines retrieved details;
semantic/general knowledge also contributes to simulation. A
scene built from the seed ledger plus held semantic neighbours
is legitimate if labelled schematic and never lived. The
schematic return composes its wording from the ledger and the
held neighbours actually found, names why no lived fragment
bound, keeps ledger wall tokens out of the chain, carries
fragments=[] and lived=False, and ranks below any bound lived
scene. Silence remains only when the seed has no graph node.

### Event boundaries as drift detector

Zwaan's event-indexing model (time, space, entity, causation,
intentionality) and event segmentation (Zacks et al.): a
transition where space/entity/goal all change with no held
relation bridging is a boundary — two events juxtaposed, not
one scene. Internal boundary count (consecutive chain pairs
with no held edge) is now reported in fidelity.

## Implementation

- mind.imagine: seed ledger parse, construction pre-pass via
  generator._imagine_cand, fast schematic return, fast honest
  abstain for absent seed, drifted tick falls back to the
  constructed schematic instead of silence, additive fields
  seed_ledger/fidelity/thought_ms (API backward compatible).
- generation._imagine_cand: top-12 fragment preselection,
  6x6 memoised bridge checks, branch source caps (24/64).
- No LLM inside, no new ML component, no templates: schematic
  wording composes from that seed's ledger and held neighbours.

## Honest limits

Schematic scenes are word-level, not rich simulation; bound
lived scenes still depend on fragment contact. Grounded
false-done (rate/schedule shape), epistemic-access gate,
values-tradeoff operator (brief ready) and full-tier deadline
enforcement remain open. Strict grade unchanged ~60-63/100.
