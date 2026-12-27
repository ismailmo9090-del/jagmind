# Loop 99 Round 33 — Aggregate Decomposition Ledger

Date: 2026-12-28. Core-generation round, implementing steps 4-5 of the
epistemic-aggregate decomposition brief (sub-demand ledger, numeral
assignment, shared-resource sums/bounds, dependency order, per-part
solving, 100%-coverage done rule), plus multi-asked-quantity
registration and container-chain composition. Capacity/rotation,
unlabelled tradeoff binding and the underdetermination fast path are
researched in the parallel brief for the next round, not built here.

## Defect

An aggregate demand states its own decomposition as a list, and
JagMind discarded it. Verified live before this round: an eight-part
festival plan returned low_confidence after 8.04 s with zero parts
listed; a camp-shaped plan (venue, 6+4 volunteers, publicity, 200
kits inside a budget, rain backup) abstained after 8.72 s with a
reason listing bare numerals ("it did not name 3; it did not name
4..."). `problem_root` kept one constraint and one object; the other
sub-demands were gone before any operator saw them, and a
three-quantity question (total crates, crates per van, bottles per
van) registered only the first asked quantity. Abstention was honest
in status, useless in content, and the most expensive path in the
system — the exact inversion of cheap abstention.

## Research

- **Hierarchical task network planning (Nau, Au, Ilghami, Kuter,
  Murdock, Wu & Yaman 2003, SHOP2, JAIR 20:379-404).** A compound
  task decomposes by methods into subtasks with preconditions;
  SHOP2 allows the subtasks of a method to be partially ordered, so
  plans interleave, and it handles temporal/metric bookkeeping in
  the state. Verified this round by web search.
  http://www.cs.cmu.edu/afs/cs/project/jair/pub/volume20/nau03a.pdf
  Design rule: the aggregate's method is already stated in the task
  text (the list). Parse the stated subtasks, attach each one's
  quantities, order by stated and precondition dependencies as a
  partial order, solve or flag each, compose. No domain method
  library is needed; JagMind must not discard the user's own
  decomposition.
- **Unpacking (Kruger & Evans 2004, Journal of Experimental Social
  Psychology 40(5):586-598).** People underestimate multifaceted
  tasks because they do not naturally unpack them into
  subcomponents; prompting enumeration lengthens and, in the later
  experiments, de-biases estimates, with the effect growing with
  task complexity. Verified this round by web search.
  https://psycnet.apa.org/record/2004-17814-002
  Design rule: surfacing the sub-demand ledger is itself the
  mechanism — shared-resource sums (people by role, money across
  parts) and dependency order only become visible once unpacked,
  and unmet preconditions become named missing pieces, not silent
  gaps.
- **Work breakdown 100% rule.** A breakdown's children must sum to
  exactly the parent's scope: nothing missing, nothing added, leaves
  small enough to own and track. Design rule: every stated
  sub-demand appears exactly once in the ledger with a status, every
  stated numeral lands in exactly one row or a shared wall, and
  done requires every part solved or explicitly conditional with no
  conflict; anything less is a partial plan with the uncovered
  remainder named.
- **Means-ends subgoaling (Newell & Simon).** An unmet operator
  precondition becomes a subgoal. Design rule: a part needing an
  unstated input (venue cost, kit unit price, people's availability,
  the place an announcement must name) is `missing_info` naming that
  exact input; parts are never solved by inventing prices, people
  or dates. A derived bound (200 kits inside a total budget allows
  at most a per-kit ceiling) is labelled an upper bound, never a
  price.

## Mechanism

`deep_mind.decompose_task` (existing file; root `.py` count stays
25), routed at Tier-0 in `task_engine.think_task_fast` after the
epistemic/rehearsal routes and before the operator incumbent, so a
list-structured task is decided from its text in milliseconds.

- Detection is narrow: a colon-introduced list of at least three
  parts with at least two quantity-bearing parts, or a multi-asked
  container chain. Anything else falls through unchanged.
- Each part becomes a ledger row: span, verb, object, typed
  quantities, status (`solved | conditional | missing_info |
  conflict`), dependencies, solution clause, exact missing input.
  Conditional parts (`if it rains`, backup) keep their trigger and
  are never sequenced as unconditional work.
- Per-part solving reuses stated arithmetic: rate parts (workers at
  a per-hour rate against the head quantity give duration),
  per-unit cost parts (unit cost times head quantity), buy-within-
  cap parts (unit bound computed, price still missing), venue /
  publicity / people-arranging parts (missing input named), and a
  depth-1 call into the existing `operator_candidates` for generic
  quantity clauses.
- Shared-resource ledger: people summed by role across parts with
  roles kept distinct; money summed against a stated budget with
  remainder, or a conflict naming the exact excess — the budget is
  never silently relaxed and no part is silently dropped.
- Dependencies are labelled `precondition` (venue before publicity
  that must name it) or `stated` (after/once/then markers); the
  headline renders rows in dependency order.
- Multi-asked chain: `asked_quantities` registers every asked
  unknown (the singular `asked_quantity` kept only the first).
  Packing into containers, reserving some, and splitting the rest
  equally composes across held parts; a non-divisible packing or
  split is a conflict naming the remainder, and an asked quantity
  the chain cannot derive is named missing. Done requires every
  asked quantity derived.
- Gate-reason fix: a bare numeral in the anchor gate's missing list
  now renders as "a stated quantity was not answered in its own
  terms", never "it did not name 200".
- API is additive only: `inner_state.decomposition` (sub_demands,
  shared_resources, dependencies, coverage, unassigned_quantities,
  asked_quantities) and `inner_state.asked_quantities` beside the
  existing `asked_quantity`. No field removed or retyped.

Anti-template discipline: headline clauses are the ledger rows
rendered in dependency order with computed sums, bounds and missing
inputs; a camp plan, a gift-pack plan and a container chain share no
fixed frame beyond grammar because different rows, statuses and
arithmetic fired. Tests assert structure (coverage counts, sums
recompute, derived values, conflict on over-subscription), never
specific sentences. No probe nouns or numbers are seeded; role and
verb sets are generic English vocabulary.

## Verification

Filled in after the round's test/bench/live probes; see the round
log. Honest strict grade stays ~60-63/100, human-like ~40%, until
live fresh probes plus bench plus a blind eval move it. Aggregate
demand moving from expensive wholesale abstention to structured
partial/full coverage is a grounded-mechanism and latency gain, but
capacity/rotation, unlabelled tradeoff binding, underdetermination
naming, imagine fragment binding and abstention latency on
non-list shapes remain open. Not 99; the loop continues.
