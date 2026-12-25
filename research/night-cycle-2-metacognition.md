# Night cycle 2A — metacognition, habit vs goal, working memory

Owner direction (Mohammad Ismail): human-level thinking first,
nothing template-based. This note records the verified research,
the mechanism built on it, and measured probe numbers. Sources
were verified through web search result text on 2026-12-26;
URLs below are copied verbatim from those results. No citation
here is from memory.

## Research

### Monitoring and control (Nelson & Narens, 1990)

Nelson and Narens' framework splits cognition into an object
level (perceiving, remembering, thinking) and a meta level
holding a model of it. Monitoring is information flowing up
(object → meta: how is it going?); control is information
flowing down (meta → object: initiate, sustain, switch or
terminate activity — allocate study time, select a search
strategy, answer or withhold). Monitoring judgments include
ease-of-learning and feeling-of-knowing; monitoring without
control changes nothing, and control without monitoring is
blind.

- https://en.wikipedia.org/wiki/Metamemory
- https://www.theask.club/nalanda/metacognition
- https://psychologybybogdanova.com/publications/metacognitive-monitoring-vs-control-key-processes/

Design consequence: the monitor must produce a per-candidate
reading (not a global confidence), and control must be a
logged act that changes what happens next — proceed, search
more, ask, or abstain — never a score that decorates output.

### Feeling of knowing (Hart, 1965)

Hart's recall–judgment–recognition paradigm: for answers
people cannot recall, their feeling-of-knowing judgments
predict later recognition above chance. Later accounts treat
FOK as inferred from cue familiarity and partial accessibility
(material a failed retrieval attempt turns up), not read
directly off the store. Fast FOK also gates whether retrieval
is attempted at all (Reder & Ritter).

- https://ia800108.us.archive.org/view_archive.php?archive=/24/items/wikipedia-scholarly-sources-corpus/10.1037%252Fa0017364.zip&file=10.1037%252Fh0022263.pdf
- https://www.sciencedirect.com/topics/psychology/feeling-of-knowing
- https://becisions.com/dictionary/terms/feeling-of-knowing

Design consequence: FOK is computed from cue familiarity
(lived support, episode presence) plus partial accessibility
(neighbours on the chain), separately from groundedness of
the actual path. The gap (FOK − groundedness) is the search
signal: feels stored but path weak → search the neighbourhood;
nothing feels stored → ask or abstain instead of confabulating.

### Opting out as a control decision

Giving up / opting out under uncertainty is an adaptive
metacognitive strategy with its own confidence threshold,
trading error and resource costs (Ackerman & Thompson's
meta-reasoning framework; opt-out work reviewed 2022–2026).
Effort is traded against confidence: how much further
processing is worth deploying depends on estimated difficulty
and the cost of the effort itself.

- https://pmc.ncbi.nlm.nih.gov/articles/PMC9624363/
- https://psycnet.apa.org:443/doi/10.1037/xlm0001640
- https://pubmed.ncbi.nlm.nih.gov/33900198/

Design consequence: abstain/ask thresholds move with cognitive
load — under high load the same uncertainty asks sooner,
because search is dearer. The identical FOK-gap slate searches
rested and asks overloaded (asserted in tests).

### Habit vs goal-directed control (Daw; model-free / model-based)

Goal-directed behaviour maps to model-based control (value
computed online from an internal model, adapts immediately
when outcome value or contingency changes); habitual behaviour
maps to model-free control (cached state–action values from
trial-and-error, insensitive to devaluation). Daw, Niv &
Dayan proposed arbitration by relative confidence/reliability:
each system reports value and uncertainty, control follows the
more reliable. Extended training converts goal-directed
behaviour into habit; outcome devaluation separates the two.

- https://pmc.ncbi.nlm.nih.gov/articles/PMC3968946/
- https://www.cell.com/current-biology/fulltext/S0960-9822(20)30903-9
- https://www.cell.com/neuron/pdf/S0896-6273(13)01125-2.pdf

Design consequence: method success is cached per context
(need + fields of material). Habit strength grows with
repeated context-matched success (log-saturating) and is
discounted by context similarity — a context change devalues
the cached value. The goal bid is computed from the currently
pressing need (homeostasis steering). Arbitration weights
habit by its context-matched track record and goal by need
clarity; neither wins by fiat, and the controller per method
is logged.

### Working-memory capacity and chunking (Cowan, 2001)

Against Miller's seven, Cowan's review puts the pure capacity
limit at three to five chunks, averaging about four, when
rehearsal/recoding is controlled. The unit is the chunk: a
unit long-term memory already treats as one item (strong
intra-chunk associations), so related material occupies one
slot and unrelated material one slot each.

- https://pubmed.ncbi.nlm.nih.gov/11515286/
- https://clcs-sustech.github.io/course/cse5026/2026/readings/Cowan.2001.the-magical-number-4-in-short-term-memory.pdf
- https://psycnet.apa.org/record/2007-10255-010

Design consequence: the evaluated candidate pool is long-term
activation; what the mind holds and compares is an explicit
slate of 3–5 chunks. Candidates chunk when they share a chain
associate, a lived episode/person, or a stored edge joins
their associates — never merely for sharing a method label.
Overflow candidates are dropped and counted, not silently
compared anyway.

### Cognitive load (Sweller)

Cognitive-load theory: working memory is the bottleneck;
intrinsic load is element interactivity inherent in the
material, extraneous load is effort spent without advancing
the task, and total load must fit the limited workspace.

- https://en.wikipedia.org/w/index.php?title=Cognitive_load&oldid=1369222288
- https://eltiverse.dqnotes.com/terms/cognitive-load-theory

Design consequence: load is derived from lived need state —
intrinsic = how many needs press at once (elements steering
the next thought simultaneously), extraneous = safety/calm
deficit depth plus last-appraisal arousal. Load sizes the
slate inside Cowan's 3–5 range and prices metacognitive
search. It persists with the mood snapshot, so a restart is
not a rested mind by fiat.

## Mechanism (mind.py / generation.py / homeostasis.py only)

- `Homeostasis.cognitive_load()` — load in [0,1], intrinsic /
  extraneous split, capacity 3/4/5 chunks.
- `Generator.focus_slate(cands, capacity)` — ranked candidates
  admitted into ≤ capacity chunks (≤3 per chunk); related
  associates chunk; returns slate + held/dropped/chunk record.
- `Mind._monitor_candidate(cand)` — uncertainty from coherence,
  groundedness, field coherence, repetition, rival score,
  method track record, predictor uncertainty, score margin;
  feeling of knowing from lived familiarity + accessibility;
  FOK gap.
- `Mind._metacognitive_control(slate, load)` — one logged
  decision: proceed (slate filtered to trusted candidates),
  search_more (targeted second wave over the felt-known
  chain's neighbourhood; switch only if surer, logged),
  ask_curiosity (claim converted to a question composed from
  the weak link's evidence), abstain (silent, score ≤ 0.29,
  silent_reason logged). Competition thoughts are exempt:
  surfacing the conflict is the honest response to that
  uncertainty. Decision + readings ride the tick return,
  `metacognition_log`, metrics and `/status` (additive).
- `Mind.habit_strength / habit_goal_bias` — context-keyed
  cached method values, reliability arbitration against the
  goal bid; `_record_method` now records context (tick and
  feedback paths), persisted in the existing method_stats
  state, backward compatible with unkeyed history (weak,
  unkeyed habit).

No wording is generated by this cycle: ask/abstain reuse the
existing evidence-derived question composer; the monitor reads
evidence numbers, never text frames.

## Measured probes (2026-12-26, this branch)

Synthetic slate through the real monitor/control:

- sure candidate (coherence/groundedness 0.95): proceed,
  uncertainty 0.09.
- FOK-gap candidate (lived chain, groundedness 0.2):
  search_more; identical slate at load 0.85: ask_curiosity.
- high uncertainty + familiar cue: ask_curiosity.
- unknown material (no lived support, no neighbours):
  abstain, FOK 0.0, uncertainty 0.66.
- mixed slate (unknown top-scored + sure candidate):
  proceed, trusted = 1 — control filters, not hostage.

Habit (10 successes at 0.9 in care/feelings+life context):

- home context: strength 0.668, reliability 1.0,
  context_match 1.0; settled needs → recall bias 0.148,
  controller "habit".
- changed context (seek/nature) + seek pressed: strength 0.0,
  reliability 0.0, recall bias gone; blend (goal bid) 0.25,
  controller "goal" — habit overridden after context change.

Working memory (capacity 4):

- 8 unrelated candidates: held 4, dropped 4, 4 chunks.
- 8 candidates sharing one associate: held 8 in ≤3 chunks.
- capacity 3, unrelated: held 3.
- live ticks: held average 13.7, dropped average 4.1 per
  wave (lived mind) — the slate binds in real operation.

Live tick strategies, 24 ticks each:

- lived material (4 observed episodes): proceed 24/24.
- seed-only (no lived episodes): search_more 16, proceed 7,
  ask_curiosity 1; a targeted search wave actually ran on
  11/24 ticks. Abstain was not observed live (seed material
  always carries some accessibility); it is proven on the
  synthetic unknown slate above, stated plainly.

Frame share (max skeleton share, 24 thoughts each):
lived 0.0417 (24/24 unique skeletons), seed-only 0.0417
(24/24 unique) — no template frame introduced.

Load: settled needs → load low, capacity 5; safety/calm/
seek/care/play pressed → capacity 3 (asserted in tests).

## Honest limits

- FOK accessibility has a floor for book/seed material (any
  neighbour counts), so live abstention is rare; unknown-
  material abstention is synthetic-proven only.
- Habit contexts key on need + field, coarse by design;
  transfer within a field is assumed, not measured per word.
- Arbitration weights are principled in shape (reliability-
  weighted, log-saturating repetition, Jaccard devaluation)
  but the constants are chosen, not fitted to outcome data.
