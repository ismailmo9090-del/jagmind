# Loop 99 Round 24 — Aperture Fit and Multi-Group Claims

Date: 2026-12-27. Core-generation round (owner priority override
16:59 IST): grounded mechanism first, state rotation in research
briefs only. Research and upgrade ran in parallel (Track B
scene-binding/aperture brief, Track C defect hunt 20:45 IST).

## Verified live defects driving this round

- Dimension-vs-aperture (defect hunts 20:20 and 20:45, live
  8671bdf/1c0e303): a 72 cm deep upright freezer against a 68 cm
  stair turn, and a 210x95x60 cm aquarium against an 82x205 cm
  doorway, both returned generic low_confidence. The geometric
  wall (72 > 68) was never named; the orientation solution
  (present the 60 cm face, 22 cm clearance) was never found.
  operators: [] in both.
- Heterogeneous priority claims (defect hunt 20:45, live
  1c0e303): 900 litres, 40 infants at 3 L/day with stated
  priority, 120 adults at 2 L/day, 4 days. Fully determined
  allocation (infants full 480 L, adults 0.875 L/day) returned
  low_confidence 0.434 after 14.04s; arithmetic never ran.
- Imagine (same hunt): drift now blocks emit (good), but the
  seed is truncated to four content words, no simulation forms,
  silence takes ~7s, and the silent payload still leaks a
  drifted consequence. Scene binding remains the open half.

## Mechanisms with evidence

### Aperture passability as a ratio judgement

Warren & Whang (1987, J Exp Psychol Hum Percept Perform 13:
371-383) showed aperture passage is judged body-scaled: the
critical aperture-to-shoulder-width ratio for walking without
rotation is about 1.30, judged passability about 1.16, and an
aperture narrower than the narrowest horizontal body dimension
does not afford passage at all — the actor must find another
route in advance. Somers' ACT-R 3D aperture model (ICCM 2021)
formalises the same comparison of body-schema geometry against
environment geometry. For a rigid object the corresponding rule
is the silhouette/cross-section rule: in the chosen orientation
the maximal cross-section perpendicular to travel must clear
the opening; orientation changes which silhouette is presented
(mental rotation, Shepard & Metzler 1971, is the human analogue
of enumerating those orientations).

Engineering implication (labelled as such): parse stated object
dimensions and stated opening dimensions, normalise units,
enumerate presentable faces (upright-only prohibitions remove
faces), compare narrowest presentable face against the opening,
and report one of three verdicts with the binding numbers —
impossible as stated (deficit cm, exact change required),
orientation-dependent (present the narrow face, clearance,
sweep/diagonal named as the unmeasured risk), or fits
(clearance). Prohibitions stated in the task are quoted back
untouched; the operator never relaxes a wall, it names it.
Missing dimensions are never guessed from standard sizes.

Sources verified this round:
- Warren & Whang 1987 abstract and critical ratios A/S = 1.30
  (free walking) and 1.16 (judged passability):
  https://www.ovid.com/journals/jephp/fulltext/00004788-198708000-00008~visual-guidance-of-walking-through-apertures-body-scaled
- Aperture passage modelling in ACT-R 3D (Somers), ICCM 2021:
  https://iccm-conference.neocities.org/2021/papers/603.pdf
- Silhouette/cross-section fitting rule (aperture-passing
  spatial reasoning): https://www.varsitytutors.com/learner/subjects/dat-perceptual-ability/lessons/determine-whether-3d-objects-will-fit
- Mental rotation (Shepard & Metzler 1971) overview:
  https://abstractopedia.org/domain-specific/mental_rotation/

### Multi-group claims with priority

Round 23 implemented homogeneous claims (O'Neill 1982 claims
problem; equal share = proportional = constrained equal awards
when claims are identical). Heterogeneous claims separate the
rules: with a stated priority the allocation is lexicographic —
priority claims paid in full first, the remainder shared at an
equal fill rate; without stated priority, equal fill rate
across all claims (proportional rule) is the named default.
The operator publishes groups, allocated_each, rule and the
allocation_sum invariant (sum of allocations x counts x
periods = supply) so the caller can verify no litre is
invented or lost.

## What landed

- deep_mind.operator_candidates: aperture-fit operator
  (dimension parsing with unit normalisation, nearest aperture
  noun, upright-only detection, prohibition quoting, three
  verdicts with ratio/deficit/clearance derived numbers) and
  multi-group-claims operator (group parsing, period window,
  priority detection, lexicographic/equal-fill allocation).
  Both carry derived numbers, so Tier 0 can headline them in
  milliseconds instead of 7-14s deliberation ending in
  abstention.
- Tests: aperture impossible named (72 vs 68, deficit 4),
  aperture orientation (60 cm face through 82 cm doorway),
  aperture abstains without dimensions, multi-group priority
  (need 1440, allocation_sum 900, infants 3.0, adults 0.875).

## Still open (honest)

- Imagine scene binding: seed constraint ledger + construction
  pre-pass incumbent + fast labelled schematic are briefed
  (scene-binding-aperture-brief.md) but not built; imagine
  still silent-without-scene at ~7-13s.
- Latency: non-operator tasks still take 7-14s; the 2.5s
  deadline is not enforced on the deliberation path.
- Values-tradeoff tasks abstain with word-coverage reasons;
  tradeoff-ledger operator briefed, not built.
- Strict grade stays ~60-63/100. Not 99; loop continues.
