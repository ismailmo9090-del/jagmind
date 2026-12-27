# Loop 99, round 17 — curiosity / information-seeking

Date: 2026-12-27. State in rotation: curiosity /
information-seeking (next: narrative identity). Files:
`mind.py` (learning-progress pursuit ranking, no
force-resolution, specific/diversive explore mode, costed
verify, curiosity-state encoding boost), `task_engine.py`
(gazetteer-definition candidate rejection, defect-hunt fix),
`tests/test_curiosity_progress.py`.

## The gap this round closes

JagMind had the vocabulary of curiosity — open questions, an
`info_gain` score, seek deprivation/restoration — but the
loop was open. Questions were scored once at opening and
never re-valued, so a gap opened in ignorance outranked a
live one forever. The score was monotone in uncertainty: a
chain of pure noise scored highest and kept scoring highest
(the "noisy TV" failure), because epistemic (learnable) and
aleatoric (irreducible) uncertainty were indistinguishable
to the ranker. The queue cap `(pending+done)[-20:]` kept the
*lowest*-gain pending questions and evicted the best.
Verification sensed generic feeds on a calendar and then
force-resolved: sensed material touching nothing still
marked the question verified, weakened every chain link and
restored seek as if the gap had closed — satiation without
information. Encoding was curiosity-blind: an answer the
mind had begged for was learned at the same rate as feed
noise. Explore was one generic activity whether the mind
was bored or held a named gap.

## Research (verified sources)

- Loewenstein, G. (1994). The psychology of curiosity: a
  review and reinterpretation. *Psychological Bulletin*,
  116(1), 75–98. Curiosity is cognitively induced
  deprivation from a perceived gap between what one knows
  and what one wants to know — topic-specific, transient,
  satiating when the gap closes.
- Kang, M. J. et al. (2009). The wick in the candle of
  learning: epistemic curiosity activates reward circuitry
  and enhances memory. *Psychological Science*, 20(8),
  963–973. Reported curiosity is an inverted-U in
  confidence P, predicted by P(1−P), peaking near P = 0.5:
  knowing almost nothing does not pique curiosity, knowing
  almost everything satiates it. Subjects spent scarce
  tokens and waiting time in proportion to curiosity —
  seeking is priced behaviour, not a free reflex.
- Oudeyer, P.-Y., Kaplan, F. & Hafner, V. V. (2007).
  Intrinsic motivation systems for autonomous mental
  development. *IEEE Transactions on Evolutionary
  Computation*, 11(2), 265–286. Intelligent Adaptive
  Curiosity maximises *learning progress* — decrease in
  prediction error per region over time — which focuses the
  agent on situations neither too predictable nor too
  unpredictable; once learned, a region stops providing
  progress and attraction moves on by itself (built-in
  satiation). Schmidhuber (2010) makes the same point for
  compression progress: irregular noise is unpredictable
  and boring because no progress is available there.
- Berlyne, D. E. (1954/1960); Litman, J. A. (2008).
  Specific exploration investigates a particular gap;
  diversive exploration is boredom-driven search for
  something to be curious about. Litman's I-type (interest,
  diversive) and D-type (deprivation, specific) factors are
  related but separable.
- Gruber, M. J., Gelman, B. D. & Ranganath, C. (2014).
  States of curiosity modulate hippocampus-dependent
  learning via the dopaminergic circuit. *Neuron*, 84(2),
  486–496. Memory improved, immediately and one day later,
  both for answers participants were curious about and for
  incidental material presented during high-curiosity
  states.
- Kidd, C. & Hayden, B. Y. (2015). The psychology and
  neuroscience of curiosity. *Neuron*, 88(3), 449–460.
  Information-seeking has measurable value and cost;
  seeking is a decision, not an assumption.
- Settles, B. (2009). Active learning literature survey.
  Uncertainty sampling chases outliers/noise; expected
  error reduction asks what a label would *change*. The old
  ranker was pure uncertainty sampling; pursuit is its
  expected-change analogue.

## Mechanism implemented

1. **Pursuit ranking** (`_pursuit`, `_rank_open_questions`):
   frozen `info_gain` is re-valued live as
   `gain × partial × reducible − age_decay`, where
   `partial = 4k(1−k)` with k = held-knowledge share
   (1 − stored uncertainty) is the Kang inverted-U, and
   `reducible` comes from the region's error trajectory:
   per-region fast/slow error EMAs persisted in
   `curiosity_regions` JSON state; error falling
   (slow − fast > 0) raises reducible toward 1, flat-high
   error sinks it toward 0.05. Unvisited regions get a 0.5
   prior decayed by failed attempts. Stale gaps fade after
   200 ticks. Refractory regions score ×0.25. Cap fixed:
   top-16 pending by pursuit + last-4 verified.
2. **No force-resolution** (`_resolve_curiosity`): sensed
   material that does not touch the gap closes nothing.
   A failed verify attempt increments `attempts`, sets a
   refractory window (`tick + min(200, 25×attempts)`),
   touches the region error record, and leaves seek and
   chain links untouched. Seek is restored only on
   evidence-gated resolution, in proportion to pursuit
   actually closed. Near-duplicate re-opens (chain Jaccard
   ≥ 0.6 against a pending row) merge without re-charging
   seek.
3. **Costed, mode-aware seeking**: `_curiosity_verify`
   runs only when top pursuit exceeds the sense cost 0.15
   (priced seeking); below that it logs the skip and leaves
   the question pending. `_bids` explore reports
   `curiosity_mode`: specific when a pending question's
   pursuit ≥ 0.25 (novelty becomes directed, 0.25×pursuit,
   chain published on the bid), diversive otherwise.
4. **Curiosity-state encoding boost** (`observe`): when a
   pending question with pursuit ≥ 0.25 touches the
   observed words, learning rate is multiplied by
   `1 + 0.5×pursuit` (capped at 1.0) and the record carries
   `curiosity_encoding {question_chain, pursuit,
   multiplier}`. No touching gap, no boost.
5. **Defect-hunt fix** (`task_engine._candidate_clean`):
   definitional gazetteer text ("X is a market town with N
   residents in the district of…") is rejected as a
   mechanism candidate. It had headlined a novel farmer
   task as done at confidence 0.793 (live defect hunt,
   2026-12-27) because the definitional filter covered
   book_facts but not cases. A task actually asking
   what/where a place is may still use such text.

## Honest limits

Region EMAs from few touches can mislabel learnable as
noise; mitigated by the neutral prior, the 0.05 floor and
refractory caps — pursuit only re-ranks, never deletes a
question or blocks abstention. The stakes/reference-point
term from the brief (chain overlap with live task/need) is
not yet in pursuit. Task-path curiosity questions are not
yet stored into the queue, so their payoff is not learned.
Sense-feed selection is still round-robin, not chosen for
the question. The gazetteer fix closes one false-done
surface; the deeper defect (status decided before headline
quality, geometry splice manufacturing task-specificity)
remains for the grounded-mechanism work. Strict grade
unchanged at ~60–63/100; grounded mechanism generation and
latency remain the largest losses. Not 99.
