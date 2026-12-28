# Loop99 round 49 — imagine binding honesty + novel-seed rescue (F1)

Date: 2026-12-28. Core generation first (owner priority
2026-12-27 16:59 IST): grounded mechanism, then imagination
seed fidelity. No LLM inside JagMind, no new ML component
(owner revocation 2026-12-27 17:13 IST), template-based
generation banned. Brief:
`q4-imagine-fragments-20261228-brief.md` slice F1, plus the
Q4a direction-aware arrow fix that rides with it.

## Defects (reproduced read-only at da73477 by Track B)

1. **Book material counted as bound.** Two `conceptnet`
   episodes, zero lived material: `form=bound-scene`,
   `bound_coverage 1.0`, `seed_fidelity 0.95`. `_fidelity`
   counted fragment words from any source and graph edges
   alone, although its docstring said bound means inside a
   lived fragment. A dishonest metric is a grading defect:
   every report quoting fidelity quoted a number book
   scaffold could max out.
2. **Novel-seed lived fragments structurally discarded.**
   Seed words present in two lived episodes but absent as
   graph nodes returned schematic, bound 0, fragments [],
   claiming no lived fragment binds. The early return never
   consulted the cue-retrieved episodes, and fragment-word
   selection dropped episode words with no graph node.
   Novel seeds are the most human imagining case; bound 0
   there was partly manufactured by construction.
3. **Fragments claimed roles they did not supply.** A place
   word absent from both episodes, with a graph neighbour
   present, was labelled `roles_bound: [place]` and
   verbalised as "supplies place", while fidelity's
   roles_bound disagreed inside the same payload;
   `simulation_present` could be true with the stated place
   unbound.
4. **Direction-blind property arrows (silent-wrong).**
   `bind_properties` read both ends of every typed arrow,
   so `absorbent -has-part-> fringe` bound absorbent onto
   the fringe and headlined done — a whole's property
   attributed to its part.

## Research (verified on the web this round)

- **Constructive episodic simulation** (Schacter & Addis
  2007, Phil Trans R Soc B 362:773-786): imagining flexibly
  extracts and recombines elements of past experiences;
  the same flexibility causes miscombination and source
  confusion. Translation: `simulation_present` claims
  lived elements recombined across distinct episodes under
  seed constraints; neighbour-of-seed material is
  miscombination risk to label, book material is scaffold,
  neither is binding.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC2429996/
  https://pmc.ncbi.nlm.nih.gov/articles/PMC5289412/
- **Scene construction** (Hassabis, Kumaran & Maguire 2007,
  PNAS 104:1726-1731; J Neurosci 27:14365-14374):
  hippocampal amnesic patients imagining new experiences
  produced fragmented images lacking spatial coherence;
  scene construction is the generation/maintenance of a
  complex spatial context into which disparate elements
  are bound, dissociable from source attribution.
  Translation: a scene whose stated place is unbound while
  objects bind is the deficit signature, not a simulation;
  construction and source attribution are separate
  mechanisms, so fidelity splits bound-by-lived /
  scaffolded-by-book / staged-from-seed.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC1773058/
  https://pmc.ncbi.nlm.nih.gov/articles/PMC2571957/
- **Semantic scaffolding** (Irish, Addis, Hodges & Piguet
  2012, Brain 135:2178-2191; Irish & Piguet 2013, Front
  Behav Neurosci 7:27): semantic knowledge provides the
  scaffolding into which episodic details are integrated;
  novel events lean more on semantic memory, familiar
  events more on episodic. Translation: book scaffold
  legitimately supports a novel scene and is reported as
  scaffold coverage — the defect was counting it as lived
  binding, not using it.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC3615221/
  https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2016.01746/full

## Mechanism landed

- **Provenance-split accounting** (`mind.py` `_fidelity`):
  additive `bound_lived`, `scaffold_book`, `staged_seed`,
  `edge_only`/`held_beside`, `scaffold_coverage`,
  `lived_coverage`. `bound_coverage` is redefined as
  lived-bound only (field name kept; redefinition recorded
  here so round reports do not read the honest fidelity
  drop on scaffold shapes as regression). Internal detail
  and the no-lived ceiling (0.45) now key on lived
  fragments only. `form=bound-scene` requires lived bound
  coverage; book-only scenes are schematic.
- **Two-tier roles** (`generation.py`): `roles_supplied`
  (role word in the episode) is the only tier that binds,
  verbalises as "supplies", or passes the gate;
  `roles_touched` (neighbour contact) stays retrieval
  evidence and a small selection bonus. Fragment payloads
  carry both tiers plus `episode_seed_words`.
- **Frame gate** (`_sim_gate`): a stated place must be
  lived-bound, else a stated entity; the missing frame is
  named in `simulation_missing`. Near-duplicate
  gist/word-set fragments no longer count as distinct
  episodes, in selection or in the gate.
- **Novel-seed rescue**: the early schematic return fires
  only when no wall-filtered statement episode touches any
  seed word; stated seed words inside an episode are kept
  as fragment material without a graph node, and the
  construction pre-pass counts fragment seed coverage, not
  only chain membership. Schematic only when truly no
  lived contact.
- **Retrieval**: per-role cues whenever a ledger role is
  uncovered by the current pool (caps unchanged: at most
  three extra recalls, limit 4); top-12 truncation is
  coverage-aware and protects the sole supplier of a role.
- **Direction-aware arrows** (`deep_mind.py`
  `bind_properties`): `part`/`part-of` read part->whole
  (the whole receives the part); every other rel binds
  a->b only, matching `store._feature_rows`. A whole's
  property never binds its part.

## Paired controls

`tests/test_imagine_bound_coverage.py` (new): book-vs-lived
same material; edge-only held beside; novel seed bound vs
episodes removed; neighbour-touched place vs supplied
place (gate names the frame, then passes); sole place
episode among fifteen object episodes retrieved; near-
duplicate fragments fail the distinct gate while a distinct
second fragment passes; wall-violating fragment excluded
on novel and familiar paths.
`tests/test_means_ends_search.py` test 11: whole->part
property leak and reversed `has` partial naming moisture,
forward arrow composes.

## What this does not claim

No fragment integration/elaboration yet (F2): a bound scene
is still a labelled parts list with fragment atoms, not a
relationally integrated simulation. No generic-parts pass 2
yet (Q4a beyond the direction fix): a discharging property
one part/material hop away still abstains honestly. No
encoding of simulations into lived memory. Fidelity numbers
drop honestly on book/neighbour/edge shapes and rise on
novel seeds with lived material; neither move is regression
or progress by itself. Strict grade stays ~60-63/100 until
live evidence (fresh core probes, blind eval vs no-mind)
moves it. Not 99; loop continues.
