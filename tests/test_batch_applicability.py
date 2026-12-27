# Loop99-40: operator applicability guard. A choice tradeoff
# (alternatives + percent/duration criteria + decision ask)
# must never headline batch/checkpoint/deadline operators;
# genuine movable-stock batch controls must still fire.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from deep_mind import operator_candidates, asked_quantity

def ops(t):
    return operator_candidates(t, {"constraints": []}, [], [])

# choice shape: no quantity operator headlines
for t in (
 "A courier must deliver medicine within 50 minutes. The "
 "fast route takes 12 minutes but uses 30 percent more "
 "fuel. The slow route takes 40 minutes. Which route "
 "should he choose?",
 "A print shop can use the fast press, which finishes in "
 "50 minutes but wastes 12 percent more paper, or the slow "
 "press, which takes 90 minutes. Which press should they "
 "choose?",
 "One pump fills the tank in 20 minutes using 15 percent "
 "more electricity, the other takes 45 minutes. Should "
 "the farmer choose the faster pump?",
):
    names = [c["operator"] for c in ops(t)]
    for bad in ("batch-by-capacity", "checkpoint-feedback",
                "deadline-sequencing"):
        assert bad not in names, (t, names)
    assert asked_quantity(t)["kind"] == "choice", t
print("choice-shape suppression OK")

# duration/money totals never batch even without choice ask
for t in (
 "The job takes 40 minutes and the window is 50 minutes; "
 "the van holds the tools.",
 "He has 900 rupees and the cart holds 300 rupees of goods.",
):
    assert not any(c["operator"] == "batch-by-capacity"
                   for c in ops(t)), t
print("non-batchable kinds OK")

# paired controls: movable stock + container still batches,
# including a stray duration (trip time is a window, not load)
for t, trips in (
 ("96 parcels must move and the van holds 24 parcels. "
  "How many trips?", 4),
 ("190 clay pots must reach the market and the trolley "
  "holds 45 pots, each round trip takes 7 minutes.", 5),
 ("A hall seats 80 people and 240 people are coming. "
  "How many sittings?", 3),
 ("2000 litres must be moved and the tank holds 500 "
  "litres.", 4),
):
    b = [c for c in ops(t)
         if c["operator"] == "batch-by-capacity"]
    assert b and b[0]["derived"]["trips"] == trips, (t, b)
print("batch controls OK")
print("ALL OK")
