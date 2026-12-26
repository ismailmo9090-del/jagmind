# Loop 99, round 3 — working memory: direct access, focus, interference, removal

Date: 2026-12-27. State in rotation: working memory (next:
episodic memory). Files: `workspace.py`,
`tests/test_working_memory.py`.

## Research (this round, verified sources)

- Cowan, N. (2001), "The magical number 4 in short-term memory:
  a reconsideration of mental storage capacity", *Behavioral
  and Brain Sciences* 24(1), 87–114,
  doi:10.1017/S0140525X01003922. When rehearsal and recoding
  into larger chunks are prevented, the focus of attention
  holds about four chunks. In the embedded-processes model
  working memory is not a separate box: it is the activated
  portion of long-term memory plus a capacity-limited focus.
  Engineering implication: capacity should be a property of
  what is currently maintained and bound, not of a display
  list, and the limit is on chunks, so similar contents that
  form one chunk should not each cost a full slot.
- Oberauer, K. (2013), "The focus of attention in working
  memory — from metaphors to mechanisms", *Frontiers in
  Psychology* 4:673 (PMC3797978). Three embedded states:
  activated long-term memory, a region of direct access of
  about four chunks held by temporary bindings to context,
  and a focus of attention that selects a single chunk for
  the next operation. The direct-access limit is not a fixed
  slot count in his account; it arises from interference
  between temporary bindings. The focus usually holds one
  item because taking in more would undermine selection.
- Oberauer, K. & Lin, H.-Y. (2017), "An interference model of
  visual working memory", *Psychological Review* 124(1),
  21–59, doi:10.1037/rev0000044. Retrieval probability follows
  relative activation; one object and its context can be held
  in the focus with higher precision and partly shielded
  against interference. Set-size effects emerge from
  interference between representations, not only from slots.
  Engineering implication: a held item's usable precision
  should be diluted by similar neighbours, and the focused
  item should decay more slowly than the rest.
- Barrouillet, Bernardin & Camos' time-based resource-sharing
  (TBRS) model, as formalised and extended by Lemaire, B. &
  Portrat, S. (2018), "A computational model of working
  memory integrating time-based decay and interference",
  *Frontiers in Psychology* 9:416 (PMC5891628). Processing and
  maintenance share one attentional resource: traces decay
  while attention is captured by processing and are refreshed
  during free time; distractors also interfere by confusion
  and superposition, with strength depending on overlap and
  similarity. Forgetting is therefore load-dependent, not a
  fixed clock, and refreshing is an active process.
- Ecker, U. K. H., Lewandowsky, S. & Oberauer, K. (2014),
  "Removal of information from working memory: a specific
  updating process", *Journal of Memory and Language* 74,
  77–90, doi:10.1016/j.jml.2013.09.003; and Ecker, Oberauer &
  Lewandowsky (2014), "Working memory updating involves
  item-specific removal", *Journal of Memory and Language*
  74, 1–15. No-longer-relevant information is discarded by an
  active, item-specific removal process, separable from
  encoding the replacement; longer removal time speeds
  updating and reduces similarity/repetition interference.
  Outdated contents do not merely fade: the system spends
  work removing them, and until removed they interfere.

## Gap found in JagMind

The workspace kept no maintained contents at all. Each tick
`compete()` scored the six activity bids from current inputs
plus selection history and returned the top five as "slots";
nothing was held across ticks, nothing decayed, similar
candidates did not interfere, and an outdated candidate had
no binding to lose. Continuity of thought therefore came only
from slower stores (episodes, chains, priority history), so
the loop could not show the basic working-memory phenomena:
maintenance of a small bound set, a single shielded focus,
similarity interference, load-dependent forgetting, or active
removal of what is no longer relevant. Live build before this
round was 2fcd49b; `/status` showed winner/slots with priority
history and no maintained set; keyless `/episodes` correctly
returned 401.

## Mechanism implemented (`workspace.py`)

Working memory is the maintenance side of the existing
workspace competition, not a new module or store:

- Direct-access region of capacity four chunks. Each chunk is
  a candidate bound to the need it currently serves, with an
  activation, age and refresh count.
- After each competition the strongest candidates enter or
  refresh direct access; the winner is the single focus chunk
  at full activation.
- Before the next competition, maintenance runs: the previous
  focus chunk is shielded (retention 0.78) and other chunks
  decay faster (0.58); retention falls further as incoming
  bid pressure rises (TBRS-style load dependence) and as
  similar held chunks interfere.
- Similarity is binding overlap: same served need is strong
  overlap (0.7), shared name tokens weaker. A held chunk bids
  with precision = activation / (1 + interference), so similar
  neighbours dilute its maintenance bias, and heavy
  interference is itself a small drag. Effective load counts
  similar chunks as sharing capacity (chunking), so load is
  below the raw count for a similar set and equal for a
  distinct set.
- Active removal, item by item, with recorded reasons:
  a chunk whose served need changed is removed as
  `binding_replaced` before competing on a stale binding;
  decayed chunks below threshold are removed as `decayed`;
  weak non-qualifying chunks as `displaced`; overflow beyond
  four as `capacity`, weakest precision first.
- The broadcast and `/status` workspace gain an additive
  `working_memory` field (capacity, focus, chunks with
  precision/interference, effective load, removals), and each
  scored bid gains an additive `wm` field. No existing field
  changed; API remains backward compatible.
- Working memory is deliberately not persisted: a restart
  holds nothing, unlike selection history, which is the
  longer-timescale record and stays persisted.

## Evidence

`tests/test_working_memory.py` (new) and
`tests/test_attention_priority.py` (previous round) both pass:

- Six bidders leave at most four chunks and exactly one focus,
  which is the winner.
- Maintenance changes a close competition: a held chunk at
  goal 0.50 beats a fresh 0.53 bidder it loses to without
  maintenance.
- Same-need held pair: lower precision, higher interference,
  effective load 1.2385 versus 2.0 for a distinct-need pair.
- A chunk that stops being bid for decays out and later bids
  with zero maintenance bias.
- A changed need binding is removed before competing
  (`binding_replaced`) and gets no bias on the new binding.
- Load-dependent decay: held activation at competition time
  0.3148 under high incoming pressure versus 0.3669 under low
  pressure, same competitors otherwise.
- A fresh workspace holds no chunks (restart honesty).

Full `test_mind.py` and bench numbers for this round are
recorded in the loop progress log.

## Honest limits

The chunks maintained are candidate activities bound to needs,
not arbitrary perceptual or verbal contents; similarity is
binding/name overlap, not a feature space; decay constants are
engineering choices informed by the cited mechanisms, not
fitted human parameters. This closes the maintenance/
interference/removal gap in the loop; it does not make the
mind human-like by itself, and the strict rubric grade is
unchanged by this round alone.
