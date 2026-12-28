"""Loop99-42: determined-quantity composition chains.

Paired controls: each pair flips verdict when only the
discriminating operand changes -- composition over typed
nodes, not keyword routing. Fresh nouns/numbers throughout.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from deep_mind import asked_quantity, stated_quantity_ledger

# capacity: (11-3) x 5 = 40 ceiling < 44 demand
r = stated_quantity_ledger(
    "A clinic has 11 helpers. 3 are unavailable. Each "
    "helper can take at most 5 home visits. 44 home visits "
    "must be covered. Can the team cover 44 home visits?")
assert r and r["status"] == "done", r
assert r["quantity_verdict"] == "infeasible", r["text"]
assert r["quantity_ledger"]["derived"][
    "supply_ceiling"] == 40, r["quantity_ledger"]
assert "40" in r["text"] and "44" in r["text"]
# control: nobody unavailable -> 55 ceiling, feasible flip
r = stated_quantity_ledger(
    "A clinic has 11 helpers. Each helper can take at "
    "most 5 home visits. 44 home visits must be covered. "
    "Can the team cover 44 home visits?")
assert r["quantity_verdict"] == "feasible", r["text"]
# control: demand exactly at ceiling -> feasible, zero slack
r = stated_quantity_ledger(
    "A clinic has 11 helpers. 3 are unavailable. Each "
    "helper can take at most 5 home visits. 40 home visits "
    "must be covered. Can the team cover 40 home visits?")
assert r["quantity_verdict"] == "feasible", r["text"]
# control: per-day limit blocks fungible feasibility
r = stated_quantity_ledger(
    "A clinic has 11 helpers. 3 are unavailable. Each "
    "helper can take at most 5 home visits and at most 2 "
    "per day. 40 home visits must be covered. Can the "
    "team cover 40 home visits?")
assert r["status"] == "low_confidence", r
assert "per-day" in r["reason"], r["reason"]
print("capacity chain OK")

# reserve-then-split: 45+75+120=240, third reserved -> 160,
# split among 8 stalls -> 20 each
r = stated_quantity_ledger(
    "A market store holds 45 baskets in one room, 75 "
    "baskets in another and 120 baskets in a third. A "
    "third is set aside. The rest is split equally among "
    "8 stalls. How many baskets does each stall get?")
assert r and r["status"] == "done", r
assert r["quantity_ledger"]["derived"][
    "part_total"] == 240, r["quantity_ledger"]
assert r["quantity_ledger"]["derived"][
    "per_group"] == 20, r["quantity_ledger"]
assert "20" in r["text"]
# control: percent reserve, same chain shape
r = stated_quantity_ledger(
    "A market store holds 45 baskets in one room, 75 "
    "baskets in another and 120 baskets in a third. 25% "
    "is held in reserve. The rest is split equally among "
    "9 stalls. How many baskets does each stall get?")
assert r["status"] == "done", r
assert r["quantity_ledger"]["derived"][
    "per_group"] == 20, r["quantity_ledger"]
# control: non-divisible -> remainder named, no fractions
r = stated_quantity_ledger(
    "A market store holds 45 baskets in one room, 75 "
    "baskets in another and 120 baskets in a third. A "
    "third is set aside. The rest is split equally among "
    "7 stalls. How many baskets does each stall get?")
assert r["status"] == "low_confidence", r
assert "remainder" in r["reason"], r["reason"]
# control: split count deleted -> partial composition named
r = stated_quantity_ledger(
    "A market store holds 45 baskets in one room, 75 "
    "baskets in another and 120 baskets in a third. A "
    "third is set aside. How many baskets does each "
    "stall get?")
assert r["status"] == "low_confidence", r
assert "240" in r["reason"] and "160" in r["reason"], \
    r["reason"]
print("reserve-split chain OK")

# feasible interval: [15000, 18000], incumbent 19500 above
r = stated_quantity_ledger(
    "A hall owner will accept at least 15000 rupees. A "
    "school can pay at most 18000 rupees. The asking "
    "price is 19500 rupees. What range of price works, "
    "and who has to move by how much?")
assert r and r["status"] == "done", r
assert r["quantity_ledger"]["derived"][
    "feasible_interval"] == [15000, 18000], \
    r["quantity_ledger"]
assert r["quantity_ledger"]["derived"][
    "incumbent_distance"] == 1500, r["quantity_ledger"]
assert "1500" in r["text"]
# control: incumbent inside -> no move
r = stated_quantity_ledger(
    "A hall owner will accept at least 15000 rupees. A "
    "school can pay at most 18000 rupees. The asking "
    "price is 17000 rupees. What range of price works?")
assert r["quantity_verdict"] == "feasible", r["text"]
assert "nobody has to move" in r["text"], r["text"]
# control: lower above upper -> empty interval with gap
r = stated_quantity_ledger(
    "A hall owner will accept at least 19000 rupees. A "
    "school can pay at most 18000 rupees. What range of "
    "price works?")
assert r["quantity_verdict"] == "infeasible", r["text"]
assert "1000" in r["text"], r["text"]
# control: bounds only, no incumbent -> interval alone
r = stated_quantity_ledger(
    "A hall owner will accept at least 15000 rupees. A "
    "school can pay at most 18000 rupees. What range of "
    "price works?")
assert r["status"] == "done", r
assert "15000" in r["text"] and "18000" in r["text"]
print("interval chain OK")

# sequential yield: 1200 x 0.85 x 0.9 = 918, not 1200x0.75
r = stated_quantity_ledger(
    "A press prints 1200 posters. 15% are rejected at "
    "trimming. Then 10% of the rest are damaged in "
    "packing. How many good posters remain?")
assert r and r["status"] == "done", r
assert r["quantity_ledger"]["derived"][
    "survivors"] == 918, r["quantity_ledger"]
assert "900" not in r["text"].split("remain")[0], r["text"]
# control: second stage of the original -> different number
r = stated_quantity_ledger(
    "A press prints 1200 posters. 15% are rejected at "
    "trimming. Then 10% of the original are damaged in "
    "packing. How many good posters remain?")
assert r["quantity_ledger"]["derived"][
    "survivors"] == 900, r["quantity_ledger"]
# control: survival phrasing, same factors
r = stated_quantity_ledger(
    "A kiln starts with 600 tiles. 85% survive firing, "
    "then 90% of those pass glazing. How many tiles "
    "remain?")
assert r["quantity_ledger"]["derived"][
    "survivors"] == 459, r["quantity_ledger"]
# control: no base count -> named missing piece
r = stated_quantity_ledger(
    "15% are rejected at trimming. Then 10% of the rest "
    "are damaged in packing. How many good posters "
    "remain?")
assert r["status"] == "low_confidence", r
assert "starting count" in r["reason"], r["reason"]
print("yield chain OK")

# coverage honesty: extra unexplained numeral blocks done
r = stated_quantity_ledger(
    "A clinic has 11 helpers. 3 are unavailable. Each "
    "helper can take at most 5 home visits. 44 home "
    "visits must be covered over 6 weekends. Can the "
    "team cover 44 home visits?")
assert r["status"] == "low_confidence", r
assert "6" in r["reason"], r["reason"]
# choice shape never enters the ledger
assert stated_quantity_ledger(
    "Should she choose the press where 15% are rejected "
    "then 10% of the rest are damaged, or the slower "
    "press? Which press should she choose?") is None
# asked forms
assert asked_quantity(
    "Can the team cover 44 home visits?")["form"] == "cover"
assert asked_quantity(
    "What range of price works?")["form"] == "interval"
print("coverage + choice guard OK")
print("ALL OK")

# regression: cover ask must not be stolen by can-make cap
# clause; two-word demand noun (modifier + event head)
r = stated_quantity_ledger(
    "A depot has 12 couriers. 3 are away. Each courier can "
    "make at most 5 parcel runs. 50 parcel runs must be "
    "covered. Can the team cover 50 parcel runs?")
assert r["status"] == "done", r
assert r["quantity_ledger"]["derived"][
    "supply_ceiling"] == 45, r["quantity_ledger"]
print("cover-ask precedence OK")
