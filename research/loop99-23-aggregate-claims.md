# Loop 99 Round 23 — Aggregate Claims, Stock vs Flow, Sales-Vocabulary Gate

Date: 2026-12-27. Core-generation round (owner priority override 16:59 IST):
grounded mechanism first, state rotation in research briefs only.

## Verified live defects driving this round

- Relief-camp shape (defect hunt 19:50, live ea59c9c): 850 litres, 320
  families at 4 litres a day, next tanker in 2 days. Aggregate demand
  (320 x 4 x 2 = 2,560) was never computed; a deadline-sequencing frame
  headlined "cut price or change channel" in a no-buy camp, done at
  fok 0.75.
- Hostel-eggs shape (defect hunt 20:20, live 8671bdf): 700 eggs, each of
  96 students promised 2 eggs every morning for 5 mornings (960 claim,
  260 short). The demand operator missed the surface form entirely and
  a garbled skeleton headlined done at fok 0.9375.
- Hedge-buffer pre-emption (found by test this round, pre-existing on
  HEAD): hedge-buffer derived carried no number, so the Tier 0 numeric
  gate skipped it and rate-and-reorder headlined an unpredictable-supply
  task the buffer operator had already solved better.

## Mechanisms with evidence

### Claims problem (O'Neill 1982; Thomson survey)

When aggregate claims exceed the estate, allocation is the formal
claims/bankruptcy problem: estate E, claims c_i, allocation x_i with
sum x_i = E and 0 <= x_i <= c_i. Proportional (equal fill rate),
constrained equal awards (equal amounts, favouring small claimants) and
constrained equal losses (equal shortfall, favouring large claimants)
are different fairness semantics; the mechanism must name its rule
instead of hiding it inside first-come serving, which is itself an
implicit ration privileging arrival. For homogeneous claims the three
rules coincide at the equal share, so the operator now states "equal
fill rate for every claim" and publishes rule + allocation_sum
invariant (share x recipients x periods = supply) in derived.

Sources verified this round: bankruptcy/claims problem definitions and
rule formulas (PROP, CEA, CEL, Talmud, adjusted proportional with
minimal rights); O'Neill (1982) as origin, Thomson (2019) survey.

### Stock vs flow (Booth Sweeney & Sterman 2000; Cronin, Gonzalez & Sterman 2009)

Educated adults systematically fail stock-flow tasks via the correlation
heuristic: expecting the stock to look like the flow. A per-period
claim is a flow; the tanker/kitchen stock must be compared against
flow x periods, never against one period. The old operator compared
supply against per-recipient x recipients only, so a 2-day window
halved the true claim. Fix: parse claim, period word and stated window
separately; multiply only when both a per-period marker near the claim
and a matching window count are stated (no window stated = one period,
unchanged behaviour for the round-21 shapes).

### Surface forms of a claim

Claims arrive as "each X needs N", "Xs need N each", "N per X",
"each X is promised/given N every morning". The parser now covers
these, rejects time words as recipients ("2 acres per hour" is a rate,
not a claim — caught by the shared-rotation test), and accepts
counted-noun supply ("700 eggs", unit carried by the noun, not only
_UNITS words).

### Context-gated vocabulary

Deadline sequencing used sales vocabulary unconditionally. Mechanism
wording must compose from the task's own situation: price/buyers/
channel language only when a selling context is stated (sell, price,
market, shop, stall, customer...); otherwise plain rate sequencing
against window boundaries. Counted-noun loads ("300 crates inside
5 hours") now also reach the deadline operator, with people nouns
excluded so recipients are never read as the load.

## Implementation

- deep_mind.operator_candidates: claims parser generalised (verbs
  promised/given/receives/drinks/eats, each-of-the-N, Xs-need-N-each,
  N-per-X), period+window multiplication, equal-share rule named,
  allocation_sum invariant, ies-singular fix ("family", not "familie"),
  _fmt keeps two decimals when the share needs them (1.33, not 1.3).
- deadline-sequencing: selling-context gate; counted-noun loads.
- hedge-buffer: derived now carries buffer_size/unit/per when a rate
  is stated, so Tier 0 ranking sees the sized buffer.

## Tests

tests/test_operator_mechanism.py: aggregate periods (2560 need, 1710
short, 1.33 share, allocation_sum 850, no sales vocabulary),
promised-every-morning (960/260), deadline sales gate; hedge-buffer
headline restored. Full test_mind + bench200 in the round log.

## Honest limits

Homogeneous claims only: heterogeneous claim sizes, priority tiers,
essential floors stated as numbers, and sequential arrivals (projected
proportional allocation, Manshadi et al.) are briefed, not built.
Imagine still emits on drift with cross-probe fragments (defect hunt
20:20) — next core round. Grade unchanged ~60-63/100 strict.
