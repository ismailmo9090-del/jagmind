# Loop99 round 45 — batch remainder interpretation + resource/wall ledger (M3 slice 1)

Date: 2026-12-28. Core generation first (owner priority
2026-12-27): grounded mechanism and determined quantity
before new states. No LLM inside JagMind, no new ML
component (owner revocation 2026-12-27 17:13 IST),
template-based generation banned.

## Defect found live (build bef143b)

Fresh probe: a shuttle carrying 28 riders per trip, 150
riders to move, empty seats on the last trip asked —
returned low_confidence after seconds, although the task
is fully determined (6 trips, final load 10, 18 places
unfilled). Root cause in code: the batch-by-capacity
applicability guard rejected every quantity followed by
"per" as a demand rate before reaching its own per-trip
capacity check, so "28 riders per trip" was discarded as
demand. A second shape, pack-of capacity ("tablets come
in strips of 15"), never grouped at all because the
capacity quantity carries no counted noun. Track C's
parallel hunt on the same build found the same family:
determined trips/pack/rate asks false-done or abstaining
with graph-shaped reasons, grounded-walls asks abstaining
honestly but naming a graph link instead of the open wall
and ignoring every stated resource.

## Research

- **Remainder interpretation is context, not rounding.**
  For total N and group size d, N = q*d + r with
  0 <= r < d. Which of ceiling(N/d), floor(N/d), r, or
  the spare capacity ceiling(N/d)*d - N answers the task
  depends on the asked difference: transporting everyone
  forces the ceiling, full groups only forces the floor,
  "left over" asks for r, "empty seats" asks for spare
  capacity. Nearest-integer rounding is wrong in all
  four readings when r is small but non-zero. This is
  the asked-sort discipline (Kintsch & Greeno 1985
  situation model; Newell & Simon means-ends difference)
  applied to the remainder: the operator must derive and
  name the quantity the task actually asked for, not
  only the trip count. Verified this round via web
  search on division-with-remainder interpretation in
  resource problems (ceiling for transport/packs, floor
  for full groups, remainder/spare as the asked unknown).
- **Functional fixedness (Duncker 1945; Frank & Ramscar
  2003).** Solvers fail when an object is represented
  only by its designed function; fuller representation
  of the object's properties raises solve rate (23% to
  55% in the written candle problem when object phrases
  were made salient). JagMind's analogue: stated
  resources sit unused because nothing represents their
  properties. The fix begins with property-level
  representation sourced only from stated adjectives,
  held graph edges, or book facts, each provenance
  tagged; absent property = open wall named, never an
  invented property. Verified this round via web search
  (Frank & Ramscar 2003, CogSci proceedings; Duncker
  candle problem summaries).
- **Constraint propagation (Mackworth 1977).** Walls
  prune candidate assignments before search; an emptied
  domain is named, not relaxed. The ledger types walls
  (protection, prohibition, exclusivity, deadline,
  capacity) so later search steps can check discharge
  per wall instead of textually.

## Mechanism implemented

1. Batch applicability: per-event capacity syntax
   ("N riders per trip/load/journey/round/pack/box/
   strip/carton/crate/sack/bag") is recognised as
   container capacity before the generic per-demand
   rejection; per-recipient demand ("each house needs
   100 litres") and rates ("9 litres a day") stay
   rejected (paired controls in tests).
2. Remainder/spare derivation: batch candidates carry
   `spare_capacity = trips*capacity - total` additively
   in derived, and the text names unfilled places on
   the final load, or exact fullness when spare is
   zero. Wording follows the stated numbers and flips
   with direction (exact vs spare), noun-swap tested.
3. Pack-of capacity: "X come in strips/boxes/packs of
   N" binds when the counted noun is named in the same
   clause as the container phrase; the container noun
   is the asked unit, packs = ceiling(total/N), spare
   named. Clause-mismatch control abstains.
4. Resource/wall/difference ledger
   (`deep_mind.resource_wall_ledger`, M3 slice 1):
   parses stated resources with stated-adjective
   properties (provenance "stated" or "none"), typed
   walls from problem_root constraints or no/without
   clauses, and difference kinds from wall kinds. The
   wave-0 abstention incumbent now names category
   `resource-wall-open` with the exact wall and the
   resource whose discharging property is not held,
   instead of a graph link. No property is invented;
   qualitative search over the ledger (M3 slices 2-3)
   remains next, with held/book property binding.

## Honest limits

Grounded qualitative mechanism composition is still not
built: the ledger improves abstention diagnosis, it does
not yet compose a plan discharging every wall. Imagine
bound coverage, epistemic access, tradeoff extraction,
and abstention latency remain open. Strict grade stays
~60-63/100, human-like ~40%, until live evidence moves
it. Not 99; loop continues.
