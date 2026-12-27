# Loop99 round 37 — epistemic world elimination + underdetermined-quantity fast path

Date: 2026-12-28. Core-generation round (owner priority:
grounded mechanism first). Gap closed: two shape families
where the task text alone decides the answer — or decides
that no unique answer exists — previously fell through to
the full associative pipeline and abstained after seconds
with a coverage/grounding reason naming no exact missing
piece. A stated seeing/hearing + sequential-denial task
needs counterfactual world elimination, not association;
a trivially underdetermined quantity task needs its
missing operands named, not vocabulary blame. Both are
now tier-0 mechanisms in `deep_mind.py`
(`world_elimination`, `underdetermined_quantity`), wired
in `think_task_fast` via `_tier0_text_result`, with
additive `epistemic_worlds` / `underdetermination`
fields. No LLM inside, no new ML component, no template
generation: wording is composed from the elimination
trace or the verified witness pair and the task's own
names, nouns and units.

## Literature basis

**Dynamic Epistemic Logic and Public Announcement Logic.**
DEL studies model-transforming actions — announcements,
observations, denials — on Kripke models: a set of
possible worlds plus, per agent, an indistinguishability
relation between worlds the agent cannot tell apart. An
agent knows a proposition at a world iff it holds at
every world indistinguishable to her from it. Public
Announcement Logic (Plaza 1989) is the simplest fragment:
a truthful public announcement deletes every world where
the announced statement is false, and everyone sees the
deletion, which upgrades mutual knowledge toward common
knowledge. The Stanford Encyclopedia entry names the
Muddy Children puzzle and Cheryl's Birthday as PAL's
canonical examples and stresses the standing assumptions:
announcements truthful, completely trustworthy, accepted
by all. JagMind therefore caps confidence and names the
assumption when truthful/logical/public-hearing is
implicit rather than stated (0.62), and uses the existing
epistemic tier-0 level (0.74) only when stated.
Sources: https://plato.stanford.edu/entries/dynamic-epistemic/
and its appendix
https://seop.illc.uva.nl/entries/dynamic-epistemic/appendix-B-solutions.html
(verified 2026-12-28).

**Silence as a public announcement.** In the muddy-children
structure, worlds are all assignments of the binary
attribute to N agents; each agent's arrows flip only her
own digit. The opening announcement deletes the all-clean
world; its real content is the higher-order levels
(everyone knows everyone heard it). Each round of public
denial is itself an announcement: "nobody knew" deletes
every world in which some agent would have known. After k
silent simultaneous rounds, worlds with at most k marked
are gone; in round k+1 exactly the marked agents know.
Easley & Kleinberg, *Networks, Crowds, and Markets*,
ch. 17 gives the formal claim and induction proof.
Sources: https://www.cs.cornell.edu/~rafael/networks-html/chapter17.html
and https://reasoncore.dev/post/common-knowledge-from-the-muddy-children-puzzle-to-a-quantum-agreement-theorem
(verified 2026-12-28). Hat variants add two parameters
that must be parsed, not assumed: a pool constraint
(shown counts per value, rest hidden) and visibility
topology (all-see-all-but-own vs line/queue vs stated
pairs). If visibility or speech order is unstated, the
honest move is to name that slot, not default silently.

**Underdetermination and the two-witness proof.** A system
is underdetermined when unknowns exceed independent
relations; free parameters are unknowns minus rank.
The operational test for naming missing operands:
construct two completions satisfying every stated
condition but giving different values for the asked
quantity. If both exist, the task is provably
underdetermined and the variables differing between the
witnesses are exactly the missing operands. The witnesses
make the abstention checkable and the curiosity question
exact: not "more information needed" but which operands,
with minimal sufficient additions computed from the
schema graph (which variable sets make degrees of
freedom zero). Sources:
https://en.wikipedia.org/wiki/Underdetermined_system

**Missing-information detection is not automatic.**
Rehder (1999), "Detecting Unsolvable Algebra Word
Problems", *Journal of Educational Psychology*
91(4):669–683: a hint that problems might be unsolvable
sharply improves detection, implying the means exist but
deployment requires conscious effort; moderate-ability
solvers succeed mainly with familiar cover stories; and
the hint also causes some solvable problems to be
abandoned prematurely (false abstention). Design
consequences: JagMind needs the explicit sufficiency
gate, and the gate needs paired solvable controls plus a
derivability check (schema solver first; derivable means
return None and let the operator path answer) and an
operator-cover cross-check, so the gate never abstains
over a solvable task. Source:
https://bpb-us-e1.wpmucdn.com/wp.nyu.edu/dist/4/20443/files/2021/01/Rehder-99-JEdPsych.pdf
(verified 2026-12-28).

**Abstention calibration.** Chow (1970), "On optimum
recognition error and reject tradeoff": with a calibrated
posterior, answer only when P(correct) exceeds
1 − c_reject/c_error; a wrong confident headline costs
more than an abstention, but an abstention naming the
exact missing operand is worth far more than a generic
one. Geifman & El-Yaniv (2017), selective classification:
report risk on the answered subset against coverage.
Confidence here grades the parse, not the logic: world
elimination and two-witness underdetermination are exact
conditional on the parsed structure and stated
assumptions, so confidence is computed from parse
completeness, capped at the existing epistemic tier-0
level, never floored; abstentions keep 0.35 with exactness
carried by reason/curiosity. Sources:
https://arxiv.org/abs/1705.08500 (Geifman & El-Yaniv) and
Chow 1970 as summarised therein (verified 2026-12-28).

## Mechanism A — world elimination

Parse slots, every one from stated text: agents (counted
role group or named list, N in 2..7, cap named honestly
above that), binary attribute pair stated as alternatives
(or pool counts, or one value with negation), visibility
topology (all-see-all-but-own, line, stated pairs;
unstated abstains naming it when the rest of the shape is
present), public constraint (at least/at most/exactly k
of a value, or pool caps), speech events in order
(simultaneous rounds of nobody-knows, value-group knows,
sequential ordinal/named denials and knows-is-value), and
the asked quantity (count of a value, who has it, one
agent's value). Elimination core: enumerate assignments
satisfying pool caps, filter by the announcement, then
per speech event delete worlds where the speaker's
knowledge state (own value across indistinguishable
surviving worlds) contradicts what she said. Simultaneous
rounds evaluate every speaker against the same pre-round
world set; sequential turns update after each speaker.
Outcomes: determined (done, headline answer first then
the elimination chain with actual world counts and derived
bounds), underdetermined (low_confidence naming surviving
alternatives, what all survivors agree on, and a computed
next-round settling check), inconsistent (zero worlds;
names the emptying event and the indicted assumption),
unparseable slot (names visibility/order). One loop covers
muddy-children, hat-pool and line topologies — only the
indistinguishability predicate and initial filter change,
which is the anti-template proof.

## Mechanism B — underdetermined quantity

Relation schemas as dependency graphs, not wordings:
part-whole split, remainder, sum of parts, rate×time,
unit price, average, percent of base, rectangle, ratio,
difference anchor. Recognition discipline: an asked
quantity, exactly one schema bound by its relation
markers, a pure quantity question (design/walls tasks
excluded), and the asked quantity not derivable (schema
solver first, operator-cover cross-check when several
numerals are stated). Witnesses assign concrete values to
free variables respecting stated comparatives, positivity
and stated numerals, and are verified against the schema
relation in code before emitting. Missing operands are
the free variables on the asked quantity's dependency
path, named by role plus the task's noun/unit; minimal
sufficient additions are the smallest settling sets,
phrased as alternatives. Two `asked_quantity` parse
defects fixed as prerequisites: copulas after "how many"
are syntax, not the counted noun ("how many are marked"
→ noun "marked"); "how long" is a length when its subject
is a physical part/object ("how long is the shorter
part" → length/part) and a duration only for process or
time subjects. Placement: world elimination after belief
files and before proposition access (more specific
structure); underdetermined quantity after the tier-0
operator incumbent fails and before the full pipeline, so
both abstentions cost milliseconds.

## Verification

New tests `tests/test_world_elimination.py` and
`tests/test_underdetermined.py` cover simultaneous-round
determination (trace counts asserted), inconsistency,
epistemic underdetermination, unstated visibility, pool
constraint with sequential turns (surviving set checked
against hand enumeration; headline claims only the
agreement), line topology, implicit-assumption cap,
split/remainder/ratio/average/percent/rate-time/
rectangle/unit-price/sum/difference-anchor schemas,
solvable and design controls returning None,
anti-template differing numbers, witness relation checks,
and a latency bound. Full `test_mind` and bench200
results are reported in the round log.

## Honest limits

Parse brittleness on free-form phrasing remains: unbound
shapes return None and deliberation proceeds unchanged,
which is safe but leaves those tasks slow. The mechanism
covers binary attributes only; multi-valued attributes
and private (non-public) announcements are not modelled.
Underdetermined schemas are the ten above; a quantity
question outside them still abstains generically
downstream. This round does not by itself move the strict
grade more than a point or two (theory-of-mind/reasoning
depth, metacognitive abstention quality, latency on
decidable tasks); grounded mechanism generation and
imagination fidelity remain the core gaps.
