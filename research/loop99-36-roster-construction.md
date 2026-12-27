# Loop99 round 36 — roster construction with interacting walls

Date: 2026-12-28. Core-generation round (owner priority:
grounded mechanism first, state rotation in research briefs
only). Gap closed: a staff roster over days/shifts/evenings
with interacting walls (max consecutive, rest days,
per-shift minimum, named unavailability, skill coverage,
each-at-least-once) previously returned honest
`low_confidence` after seconds of association — no
construction operator existed, and the abstention reason
named no exact missing piece. Now `roster-construction`
in `deep_mind.py` constructs an exact assignment or
certifies infeasibility with the exact shortfall, at
tier-0 latency.

## Literature basis

**Nurse rostering problem (NRP).** Assigning staff to shifts
over a planning horizon under coverage, rest, skill and
preference rules; the canonical formulation is surveyed by
Burke, De Causmaecker, Vanden Berghe & Van Landeghem
(2004), "The state of the art of nurse rostering",
*Journal of Scheduling* 7(6):441–499. Rules split into
**hard constraints** — "must be satisfied at all costs" for
a feasible schedule (coverage per shift, one shift per day,
max consecutive working days, minimum rest, skill
eligibility) — and **soft constraints** — desirable but
violable at a counted cost (preferences, fairness, complete
weekends), usually combined as a weighted sum over
violations. Which row a rule sits in is a modelling
decision stated by the problem, not a property of the rule
type: the same "weekends off" can be hard (childcare) or
soft (preference). JagMind therefore types a wall by its
stated modal (`prefer / ideally / if possible` = soft;
otherwise hard), never by rule type. Sources:
http://en.wikipedia.org/wiki/Nurse_scheduling_problem and
https://people.cs.nott.ac.uk/pszrq/files/NRP.pdf
(verified 2026-12-28). Realistic NRP versions are NP-hard,
so the design is exact-but-bounded: counting-bound
certificates first, complete search with a node cap second.

**CSP backtracking + forward checking.** A constraint
satisfaction problem is variables + domains + constraints;
backtracking assigns one variable at a time and undoes on
violation, and is complete: it can *prove* no solution
exists. Forward checking prunes neighbours' domains after
each assignment and fails immediately on an empty domain;
arc consistency (Mackworth 1977, AC-3) propagates further.
For roster slots the useful propagation is mostly counting
— remaining eligible people vs remaining seats, skill
seats vs skilled people still free — which is forward
checking specialised to coverage constraints. Chronological
slot order (day, shift, seat; skill seats first) keeps
consecutive/rest state prefix-decided, so no MRV machinery
is needed at these sizes. Sources:
https://www.perslis.com/constraint-satisfaction-sat-smt and
https://cse.unl.edu/~lksoh/Classes/CSCE475_875_Fall11/sup01.htm
(verified 2026-12-28).

**Min-conflicts and its incompleteness.** Minton, Johnston,
Philips & Laird (1992) repair a complete assignment by
repeatedly minimising outstanding violations; fast on loose
large problems, but incomplete — failure proves nothing.
That asymmetry is load-bearing for honesty here: a
node-capped backtracking search that runs out likewise
proves nothing, so it yields **no candidate** (the honest
abstention path), never an infeasibility claim. Only a
counting bound or a completed exhaustive search may certify
infeasibility.

## Mechanism implemented

Role binding by local syntax only (capacity-rotation
discipline): people count + role noun, horizon in
days/evenings/nights/mornings, shifts per period (counted
or named day/night/morning… in stated order), per-shift
minimum or exact number, and at least one interacting wall
— max consecutive (including "no guard works more than N
consecutive" and "nobody works consecutive evenings" = 1),
rest days, each-at-least-N, named/anonymous unavailability
by day number or weekday, skill pool with per-shift skill
minimum ("only 2 are key-holders, at least 1 key-holder
each evening"), night→morning succession ban, soft
weekend-off/fairness preferences. All core roles must bind
or there is no candidate; choice/cost asks and
how-many-people asks are left to their own operators.
Caps: people ≤ 30, periods ≤ 31, shifts ≤ 4, minimum ≤ 10,
slots ≤ 248, search node cap 12,000, deterministic (no
random, no clock), so tier-0 and full-pipeline runs agree.

Counting bounds before search, each an exact certificate:
per-period available people vs seats; total demand vs the
sum of each person's exact DP maximum workable periods
(run-length state honouring unavailability, consecutive cap
and rest rule); skill-seat demand vs skilled supply;
each-at-least seats vs an exact per-shift number. A failed
bound headlines demand, supply, shortfall, the binding
wall and the exact change that would close it — presenting
the required change is honest; presenting a roster that
assumes it would be wall-relaxation.

Construction: chronological backtracking with counting
forward-checks (seats left today vs people still eligible
today, skill seats vs skilled still free, each-at-least
deficits vs remaining eligible periods), least-loaded
value ordering, skilled people preserved for skill seats.
Exhaustive failure with all bounds passing is certified by
the completed search plus a binding-wall diagnosis:
re-running with one wall dropped at a time (diagnostic
only; the relaxed roster is never shown).

Wording composes from this task's parsed roles, the
assignment actually found and the walls actually stated:
verdict with demand vs supply, the roster itself
(day-by-day, or per-person lists above 42 slots), one
verification clause per stated wall with its observed
extremum (longest run vs cap, fewest rest days, unavailable
names absent on their days, skill minimum observed, load
range), and soft violations counted and named (weekend
counting assumption stated when no start day was given).
Unnamed people are labelled, and the labelling is said
once; skilled people are the first K labels, also stated.
`derived` gains `roster` (grid), `binding_wall`,
`max_run_observed`, `min_rest_observed`,
`soft_violations` — API fields only added.

Two gate repairs the round exposed, both general:
(1) "no guard works more than 3 consecutive days" is a rule
about the subject, not a ban on guards — `_negated_terms`
no longer bans a roster role noun followed by a work verb,
which had blocked the very roster obeying the rule;
(2) "demand against at most 30 of supply" is arithmetic,
not a borrowed contrast pairing — the headline-specificity
pair check no longer reads demand/supply-vs-bound as a
generic mechanism.

## Verification

`tests/test_roster_construction.py`: feasible interacting
walls, evenings variant (exact + no-consecutive +
each-at-least-once + skill pool), infeasible by
count×consecutive (20 vs 16, shortfall 4), by rest (14 vs
12, shortfall 2), named unavailability feasible and
infeasible-that-day (shortfall 1), skill infeasible
(shortfall 2) and feasible, soft weekend violations named,
non-roster controls (capacity shape, verb-shift, missing
minimum) abstain, latency < 0.5 s and determinism on a
14-person/14-day shape, tier-0 acceptance. No LLM inside,
no new ML component, no template frames, existing files
only (25 root `.py` cap held).
