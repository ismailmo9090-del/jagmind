# Loop99 round 38 — stated-quantity ledger

Date: 2026-12-28. Core-generation round (owner priority:
grounded mechanism first). Gap closed: arithmetic whose
every operand is stated was routed by surface nouns.
Stock-flow shortfall tasks produced a ration rate with no
verdict or abstained depending on vocabulary; aggregate
stated products (groups x per-group vs capacity) were
declared "unsettled" by decomposition, which ran before
the operator tier and pre-empted it; a capacity product
(per-trip x stated trips vs demand) was never compared
against the stated bound, so a headline could silently
relax it. The asked unknown was also unparsed for the
feasibility forms these tasks use ("will it last?",
"does it fit?", "can everyone cross?"), so no candidate
could be judged against the question. All of this is now
one typed ledger in `deep_mind.py`
(`stated_quantity_ledger`), called at tier-0 before
decomposition, with additive `quantity_ledger` /
`quantity_verdict` fields. No LLM inside, no new ML
component, no template generation: wording composes from
the derivation actually computed (verdict, clauses in
dependency order, walls, smallest closing changes) using
the task's own nouns and numbers, or the mind abstains
naming the exact missing operand.

## Literature basis

**Situation model before operation (Kintsch & Greeno
1985).** "Understanding and solving word arithmetic
problems", *Psychological Review* 92:109-129: the solver
builds a text base, then a problem/situation model — set
frames with object, quantity, specification and role
slots composed under higher-order schemata — and selects
operations against that model, not against keywords.
Cummins, Kintsch, Reusser & Weimer (1988, *Cognitive
Psychology* 20:405-438) show solution errors are
simulated by impairing comprehension strategies, not
set-relation knowledge. Design consequence: the ledger
node is the set frame made explicit — value, sort, role,
bound, span — and composition rules operate on roles.
Routing by whether surface nouns are graph-held is the
direct-translation failure (Hegarty, Mayer & Monk 1995)
reproduced in code.

**Units as types (Kennedy).** Andrew Kennedy's
units-of-measure type system (ESOP 1994; Cambridge
thesis 1995/96; POPL 1997 relational parametricity;
shipped in F#) treats unit expressions as types in a
free abelian group: addition requires equal units,
multiplication/division compose unit expressions, and
unit-incorrect programs are ill-typed rather than
approximately right. Design consequence: composition
here is type checking over sorts — `count[G] x
(X/count[G]) -> X`, `event[E] x (X/event[E]) -> X`,
`(X/day) x day -> X`, `X / (X/day) -> day` — and unlike
sorts never compose; no density or packing conversion
is invented when the task does not state one.

**Stock-flow identity and its levers.** End stock =
stock + net flow x horizon is an accounting identity;
solving it for each stated bound (extra stock, ration
rate, horizon that fits, inflow) enumerates exactly the
closing changes, each in its own unit. A lever closed
by a stated wall (no resupply) is reported as what
would have to change, never proposed as a plan that
relaxes the wall. Levers in incommensurable units are
not ranked as "the smallest" across units.

**Reject option (Chow 1970).** "On optimum recognition
error and reject tradeoff", *IEEE Transactions on
Information Theory* 16(1):41-46: when the cost of an
error exceeds the reject cost, abstention is the
optimal action. Here the reject is structural, not
probabilistic: if the asked sort is not derivable from
stated operands (missing flow, missing capacity,
approximate operand, conflicting bindings), the mind
abstains naming that exact piece — and the reject is
cheap (tier-0 milliseconds), replacing seconds of
association ending in a grounding-blame reason.

## Mechanism

Parse (local syntax only; nouns are variables): flow
(NUM NOUN a/per/each TIME, signed by governing verb),
horizon (for/over/next NUM TIME), capacity per event
(NUM NOUN a/per EVENT, or each EVENT holds NUM NOUN),
event bound (exactly/at most/only/will make NUM EVENT),
group products (NUM GROUP ... NUM NOUN each; each GROUP
... NUM NOUN with group count stated), stock (holds/
has/stored/available NUM NOUN, per-event tail vetoed),
demand (must/move/carry NUM NOUN; NUM NOUN must/waiting/
in total). Inflow wall (no delivery/refill can arrive)
is a stated node named in text. Approximation on an
operand or conflicting same-role bindings abstain
naming the problem; no exact verdict is invented.

Composition: stock-flow identity (need = rate x
horizon vs stock; cover = stock / rate; ration = stock
/ horizon), capacity product (per-event x event bound
vs demand; events needed = ceil(demand / per-event)),
aggregate sum of group products vs stock or derived
capacity product — including the feasible direction,
which previously emitted nothing. Verdict first, then
derivation clauses, walls, smallest closing changes if
infeasible, and an observable recount check.
Confidence 0.68 (derived-mechanism ceiling; exact
arithmetic, no lived evidence).

Underdetermined outcomes name the exact missing operand
(daily use, stock, available quantity) at 0.35.
Shapes that do not bind return None and the pipeline is
unchanged; design-framed tasks only headline on a
feasibility ask.

Also fixed: `asked_quantity` now parses generic
feasibility syntax (will...last, does/will...fit,
is...enough, can everyone/every/all + verb, what must
change), and `_is_capacity` in batch-by-capacity vetoes
rate quantities ("9 litres a day" near "holds" is daily
use, not container capacity).

## Verification

`tests/test_stated_quantity_ledger.py`: stock-flow
infeasible/feasible, noun-swap invariance (same verdict
and derived numbers, text differs only in nouns),
operand deletion -> named abstention, capacity bound
flip flips verdict, aggregate feasible + missing
capacity, duration ask, approximation abstention,
non-shape None controls, asked-feasibility forms.
Related suites (asked quantity, underdetermined,
capacity rotation, tradeoff, roster) pass; test_mind
and bench200 reported in the round log.

## Honest limits

One flow, one stock, one demand per shape; multi-flow
netting, interval arithmetic for approximate operands,
unit conversion beyond kg/g and litre/ml scales, and
material-unassigned-quantity fatality are not yet
implemented. Grounded mechanism generation beyond
stated arithmetic, imagination fragments, and
non-ledger abstention latency remain open. Strict grade
unchanged ~60-63/100 until live evidence moves it.
