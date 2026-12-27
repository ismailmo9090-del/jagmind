# Loop 99, round 12 — metacognition

Date: 2026-12-27. State in rotation:
metacognition (next: theory of mind / social
understanding). Files: `task_engine.py`
(`_metacognitive_monitor` wired into the task path),
`mind.py` (post-error caution on feedback),
`tests/test_metacognition_monitor.py`.

## Research (this round, verified sources)

- Nelson, T. O. & Narens, L. (1990), "Metamemory: a
  theoretical framework and new findings", *Psychology of
  Learning and Motivation* 26:125-173. The organising
  architecture of the field: an object level does the
  thinking, a meta level holds a model of it; information
  flows up as monitoring (judgements of learning,
  feeling-of-knowing, confidence) and down as control
  (allocate more search, switch strategy, terminate,
  withhold an answer). Monitoring that never changes
  control is not metacognition in any functional sense.
  Engineering implication: JagMind's idle tick already
  had a monitor/control pair, but the task path — where
  users actually judge the mind — reported a fixed-formula
  confidence with no monitor over its own output. The
  monitor belongs there, reading signals the object level
  already produced.
- Hart, J. T. (1965), feeling-of-knowing: people predict
  later recognition of answers they cannot currently
  recall, above chance. Prospective FOK is a real signal
  distinct from retrieval success. Koriat, A. (1993,
  accessibility model; 1997 cue-utilization, *J Exp
  Psychol Gen* 126:349-370): FOK is inferred from the
  quantity of material accessed, and the correctness of
  accessed material is not evaluated — wrong-but-accessible
  content inflates FOK; extrinsic cues are discounted
  relative to their actual effect on recall.
  Engineering implication: familiarity (known words, a lit
  associate slate) must be reported as its own quantity,
  never blended into groundedness, and the gap between
  feeling-of-knowing and monitored groundedness is itself
  diagnostic — it is exactly the state in which a mind
  confabulates fluently.
- Fleming, S. M. & Lau, H. C. (2014), "How to measure
  metacognition", *Frontiers in Human Neuroscience*
  8:443. Three separable quantities: metacognitive bias
  (mean confidence relative to performance — calibration),
  sensitivity (trial-by-trial separation of correct from
  incorrect, meta-d' / type-2 AUROC), and efficiency
  (sensitivity corrected for first-order performance).
  Correlation measures confound bias with sensitivity.
  Engineering implication: JagMind already recorded scored
  feedback (confidence at prediction vs worked, Brier) but
  never read it back — calibration_summary was used only
  by bench/tests. Bias is the component that can be read
  back cheaply and honestly: mean confidence minus worked
  rate, shrunk by sample size, correcting the next
  reported confidence. Sensitivity (meta-d'-like type-2
  tracking) remains unbuilt and is named as such.
- Hampton, R. R. (2001), "Rhesus monkeys know when they
  remember", *PNAS* 98:5359-5362 (PubMed 11274360).
  Monkeys allowed to decline a memory test before seeing
  it decline most when memory is experimentally
  attenuated, and chosen-test accuracy exceeds forced-test
  accuracy; probe tests rule out environmental cueing,
  leaving detection of the absence of memory itself.
  Kornell, N. (2009), *Curr Dir Psychol Sci* 18:11-15:
  animals opt out, seek information, or wager by memory
  strength. Engineering implication: abstention earns its
  keep only when it is selective — concentrated on tasks
  whose own signals say the material is absent — and
  mid-range FOK should trigger information-seeking (ask
  one fact), a control move distinct from both answering
  and silent refusal. An abstention rate alone proves
  nothing; a timid mind also abstains.
- Danielmeier, C. & Ullsperger, M. (2011), "Post-error
  adjustments", *Frontiers in Psychology* 2:233
  (PMC3173829). Detected errors change ensuing trials:
  post-error slowing, post-error reduction of
  interference, post-error improvement in accuracy —
  partly independent adjustments, with slowing dependent
  on the response-stimulus interval and reliable within
  subjects over months. King et al. (2010), *J Neurosci*
  30:12759: error-related medial frontal activity recruits
  prefrontal/parietal control and suppresses
  response-related activity. Engineering implication:
  a failed outcome should raise the next tasks'
  abstention sensitivity and decay — a raised threshold
  for the next trials, not a permanent personality
  change, and not merely a link-weight decrement that
  leaves the decision rule untouched.
- Carried from the 11:35/11:50/12:05 audits (verified
  then): Metcalfe's region-of-proximal-learning control
  (effort allocated by monitored rate of learning, not
  hardest-first) and the hard-easy calibration effect
  (overconfidence on hard items, underconfidence on
  easy). Difficulty-conditioned bias is the natural next
  refinement of the bias read-back; this round implements
  the global bias and names the limitation.

## The gap this closes

Live probe, reproduced this round on build 53912e7: the
tea-stall power-cut task returned status done at
confidence 0.45 with an idea that never addresses the
power cut or the no-generator constraint ("put the tea
power offer where the shop already draws customers...").
Calibration in the same payload showed relevant
associates shop/market/cannot/money against four
irrelevant ones and no case/memory grounding. Every
signal needed to distrust that headline was already in
the output; nothing monitored it. The same probe
abstained honestly in other runs — abstention was
state/variance-dependent, not a monitored gate.

## Mechanism implemented

`_metacognitive_monitor` in `task_engine.py`, called on
every task result before provenance is finalised:

- Monitoring: uncertainty composed from constraint
  coverage of the composed idea (stated-wall terms
  actually addressed in idea/candidates), lived-grounding
  gap, slate noise (irrelevant share), evidence gap,
  unaddressed sceptic, and candidate margin.
  Feeling-of-knowing from known-word ratio and relevant
  slate share, reported separately with its gap to
  monitored groundedness.
- Control: abstain only on the conjunction — uncertainty
  at/above threshold AND constraint coverage below half
  AND lived grounding below 0.5 (selective decline);
  proceed_cautious caps confidence at 0.45; low
  confidence with partial FOK asks the curiosity
  question; otherwise proceed/abstain as before. A
  monitor-abstained result clears the headline idea,
  candidates, hypotheses and skeletons, states its reason
  from the actual missed terms and counts, and asks the
  missing-relationship question.
- Calibration bias read back: with at least 5 scored
  feedback records, correction = -(mean confidence -
  worked rate) shrunk by n/(n+10), bounded to +/-0.15,
  applied to the reported confidence. Thin history
  changes nothing.
- Post-error caution: `mind.feedback` raises a persisted
  caution value by 0.35 on failure and halves it on
  success; the monitor lowers its abstention threshold
  by up to 0.20 at full caution and decays caution by
  0.7 per task.
- Additive API field `metacognition` on task results;
  `metacognitive_caution` additive on feedback results.
  No fields removed or renamed.

## Honest limits

- Bias correction is global, not difficulty-conditioned
  (hard-easy effect unmodelled), and sensitivity
  (meta-d'-like type-2 separation) is not tracked in the
  loop; bench measures calibration offline only.
- Constraint coverage is lexical: an idea that addresses
  a wall in other words scores as missing it. The
  conjunction with thin grounding limits false
  abstentions, but a well-grounded paraphrase is the
  case this cannot see.
- The chosen-vs-forced audit (Hampton's criterion
  applied to the mind itself: are abstained tasks ones
  that would have failed?) needs scored outcomes on
  abstentions, which the feedback route does not yet
  collect. Named, not built.
- Ask-path confidence still comes from the chain
  assessor without this monitor; the task path is where
  the reproduced defect lived.
