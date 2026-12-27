# Loop 99, round 11 — creativity / bisociation

Date: 2026-12-27. State in rotation:
creativity/bisociation (next: metacognition). Files:
`deep_mind.py` (measured semantic distance in `_creativity`,
novelty/feasibility separate heads, preinventive hold in the
incubation pool), `tests/test_creativity_bisociation.py`.

## Research (this round, verified sources)

- Mednick, S. (1962), "The associative basis of the creative
  process", *Psychological Review* 69:220-232. Creative
  thinking combines associative elements that meet specified
  requirements; the more mutually remote the elements, the
  more creative the combination. Koestler's bisociation
  (1964) is the frame-level cousin: two self-consistent,
  habitually incompatible matrices perceived together.
- Benedek, M. et al. (2013), revisiting Mednick,
  *Journal of Creative Behavior* 47:273-289 (PMC3924568).
  Associative hierarchies did not differ between high- and
  low-creative people; associative fluency and uncommon
  responses did. Engineering implication: what separates
  creative reach is effective access to uncommon associates,
  not a special memory organisation — so novelty should be
  measured as uncommonness of the associate for its cue,
  not read off a field label.
- Beaty, R. E. et al. (2021), "Automating creativity
  assessment with SemDis", *Behavior Research Methods*
  (PubMed 32869137); Patterson, J. D. et al. (2023),
  multilingual semantic distance, *Psychology of Aesthetics,
  Creativity, and the Arts* 17:495-507 (N=6,522, 12
  languages). Computational semantic distance between cue
  and response reliably predicts human creativity/novelty
  ratings across divergent-thinking tasks. Engineering
  implication: a mind with its own graph should measure
  distance in that graph (direct links into the task
  context, hub-ness of the candidate) instead of assigning
  every distant-field word the same novelty.
- Finke, R. A., Ward, T. B. & Smith, S. M. (1992),
  *Creative Cognition* (Geneplore model); *Principles of
  Creative Cognition* (2003). Generation produces
  preinventive structures — novel, ambiguous, not yet
  interpreted — which exploration then interprets under
  product constraints, in cycles. Constraints during
  generation can raise creativity. Engineering implication:
  a candidate that is novel but not yet feasible is not
  waste; it is a preinventive structure to hold and
  re-explore in a changed context (JagMind's incubation
  pool), not a candidate for one multiplied gate to drop.
- Mueller, J. S., Melwani, S. & Goncalo, J. A. (2012),
  "The bias against creativity", *Psychological Science*
  23:13-17. An uncertainty motive activates an implicit
  bias against creativity relative to practicality and
  impairs recognition of creative ideas; novelty and
  feasibility are judged as inversely related. Engineering
  implication: novelty and feasibility must be scored on
  separate heads, and a high-novelty candidate must not be
  silently vetoed by a single product threshold.
- Carried from the 10:35/10:50/11:05 audits (verified
  then): Nijstad et al. (2010) dual pathway — originality
  via flexibility (category switching) or persistence
  (within-category depth), mood-steered; Sio & Ormerod
  (2009) incubation meta-analysis — benefit largest for
  divergent tasks, problem-specific, fixation-forgetting
  and opportunistic assimilation among the mechanisms.

## Gap found in JagMind

`_creativity` novelty was a coarse field bucket
(0.15 same-field / 0.45 glue / 1.0 distant): every
distant-field word was equally novel even if it was a hub
wired straight into the task, and every same-field word
equally obvious even if its held arrow landed wholly
outside the task context. The incubation pool admitted
only product >= 0.08, so a genuinely novel but
not-yet-feasible arrow was dropped instead of held as a
preinventive structure — exactly the silent veto Mueller
et al. describe.

## Mechanism implemented

- Measured distance: from the candidate's held relations,
  `direct_link_share` = share of its neighbourhood already
  touching the task context; hub factor from associative
  degree. `measured_distance = 0.15 + 0.85 * (1 - direct)
  * (1 - 0.5 * hub)`, clipped to [0.1, 1]. Novelty =
  0.55 * field bucket + 0.45 * measured distance, so
  ranking inside the bisociation pool changes with the
  graph, not only the label.
- Separate heads: `feasibility = groundedness *
  constraint_respect` reported beside `novelty`;
  `product` kept for API/ranking compatibility (fields
  only added).
- Preinventive hold: the deferred/incubation pool now also
  admits arrow-holding candidates with novelty >= 0.75 and
  respect > 0 even when product < 0.08, stored with their
  novelty/feasibility heads and `preinventive: true`;
  `incubated_skeleton` may resurface such a candidate in a
  changed context under the same guard. Forbidden-endpoint
  candidates (respect 0) are still never held.

## Honest limits

Distance is measured on held relations only (no embedding
space, no multi-hop path length yet); degree is the
candidate's local relation count, not global graph degree;
dual-pathway mood-steered search modes (flexibility vs
persistence) and constraint-shaped generation are not yet
implemented. Strict grade unchanged ~60-63/100.
