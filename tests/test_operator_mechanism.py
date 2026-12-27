"""Core generation: operator mechanisms from task structure.
Asserts structure/derived numbers, not seeded solutions."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+"/..")
from store import Store
from mind import Mind
from task_engine import think_task_fast
from deep_mind import operator_candidates, problem_root

def run(task):
    m=Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline=True
    return think_task_fast(m,"agent",task)

# batch arithmetic derived, not recited
t="A farmer has 340 kg tomatoes, cart holds 60 kg, ripening in 36 hours. Give one concrete mechanism to avoid loss."
ops=operator_candidates(t,problem_root(t,t.lower().split(),[]),t.lower().split(),[])
assert ops[0]["operator"]=="batch-by-capacity", ops
assert ops[0]["derived"]["trips"]==6 and ops[0]["derived"]["final_load"]==40
r=run(t); assert r["status"]=="done" and "6 loads" in r["new_idea"], r["new_idea"]
# externalise memory respects forbidden app
r=run("Imagine a new way for a small tea stall owner to remember regular customers orders without a phone app. Give one concrete mechanism.")
assert r["status"]=="done" and "customer" in r["new_idea"], r
assert "use an app" not in r["new_idea"].lower()
# imagination seed fidelity
r=run("Imagine what a library would be like if books could whisper to each other at night. Describe one concrete scene.")
assert r["status"]=="done" and "books whisper" in r["new_idea"] and "library" in r["new_idea"], r["new_idea"]
# split by category remainder derived
r=run("A clinic sees 90 patients a day, 15 emergency patients, 30 refill patients, one doctor. Reduce waiting with one concrete mechanism.")
assert r["status"]=="done" and "remaining 45" in r["new_idea"], r["new_idea"]
# nonsense abstains, no operator invented
r=run("florp zindle quax norp wuzzle")
assert r["status"]=="low_confidence" and not r["new_idea"]
print("operator mechanism OK")

# scaffold prefix gone, anchors woven as nouns
r=run(t); assert "in this task:" not in r["new_idea"], r["new_idea"]
assert "cart" in r["new_idea"], r["new_idea"]
# triage operator
r=run("Patients arrive all morning at a small clinic, some urgent and some stable, and everyone waits in one line. Give one concrete mechanism to reduce harm from waiting.")
assert r["status"]=="done" and "urgent" in r["new_idea"], r["new_idea"]
# hedge buffer sized from rate
r=run("A milk seller uses 40 litres a day but supply is unpredictable and sometimes runs out. Give one concrete mechanism.")
assert r["status"]=="done" and "buffer" in r["new_idea"] and "40" in r["new_idea"], r["new_idea"]
# pre-commit sized from price
r=run("A barber takes bookings at 500 rupees but no-show customers leave chairs empty and he loses income. Give one concrete mechanism.")
assert r["status"]=="done" and "100" in r["new_idea"], r["new_idea"]
print("operator depth OK")

# shared rotation arithmetic
r=run("Twelve farmers share one diesel pump that can irrigate about 2 acres per hour. Each farmer has 3 acres of wheat that needs water within the same 5-day window, and the pump can run at most 10 hours a day. No farmer will accept being last every time. Design a rotation and cost-sharing rule.")
assert r["status"]=="done" and "36 acres" in r["new_idea"] and "18" in r["new_idea"], r["new_idea"]
# storage vs rate, no reorder against no-supply wall
r=run("A hostel houses 180 students. Water arrives only in the morning into two tanks of 5000 litres each, and the hostel uses about 14000 litres a day. There is no second supply and no money for a third tank. How should use be scheduled so taps do not run dry in the evening?")
assert r["status"]=="done" and "10000" in r["new_idea"] and "reorder" not in r["new_idea"].lower(), r["new_idea"]
# gazetteer definition never headlines
from task_engine import _definitional_gazetteer
assert _definitional_gazetteer("Stoke Park, Buckinghamshire: Stoke Park is a private sporting and leisure estate in Stoke Poges, Buckinghamshire.","farmers share a pump")
print("rotation/storage/gazetteer OK")

r=run("move 100 people per minute through a narrow gate")
assert r["status"]=="done" and "100" in r["new_idea"], r["new_idea"]
print("flow-rate OK")

# Round 20: per-recipient demand is not container capacity.
_t2=("A water tanker carries 6000 litres. 45 houses each "
     "need 100 litres before noon and only two refills are "
     "possible. How should deliveries be planned?")
_ops2=operator_candidates(_t2,{"constraints":[]},[],[])
assert not any(o["operator"]=="batch-by-capacity"
               and o["derived"].get("capacity")==100
               for o in _ops2), _ops2
print("demand-not-capacity OK", [o["operator"] for o in _ops2])

# Round 20b: counted-noun grouping (no _UNITS unit stated).
_ops3=operator_candidates(
    "A studio must move 170 glass jars to a fair. Its cart "
    "holds 40 jars and there is only one cart. How should "
    "the moving be sequenced?",{"constraints":[]},[],[])
assert any(o["operator"]=="batch-by-capacity"
           and o["derived"]["trips"]==5 for o in _ops3), _ops3
print("counted-noun batch OK")

# Round 20c: operator failing only goal-naming still
# headlines over skeleton reciting goal words.
_r=run("A caretaker must move 210 stacked chairs from the "
       "entrance hall to the assembly room. His trolley "
       "holds 45 chairs, each round trip takes 7 minutes, "
       "and there is only one trolley. How should he "
       "sequence the trips?")
assert _r["status"]=="done" and "5 loads" in _r["new_idea"], _r["new_idea"]
print("operator-over-skeleton OK")

_r2=run("A museum assistant must carry 175 framed prints "
        "from the storage corridor to the gallery wall. "
        "Her cart holds 35 prints, each round trip takes "
        "8 minutes, and there is only one cart. How should "
        "she sequence the trips before the evening opening?")
assert _r2["status"]=="done" and "5 loads" in _r2["new_idea"], _r2
print("operator fallback goal OK")

# Round 21: demand-vs-supply ration (tanker shape that
# previously abstained / false-done as 60 loads).
_ops4=operator_candidates(
    "A water tanker carries 6000 litres to a lane of 80 "
    "houses. Each house needs 100 litres a day and there "
    "is no second tanker. How should the water be shared?",
    {"constraints":[]},[],[])
_d=[o for o in _ops4 if o["operator"]=="demand-vs-supply"]
assert _d and _d[0]["derived"]["need_total"]==8000 \
    and _d[0]["derived"]["shortfall"]==2000 \
    and _d[0]["derived"]["share_each"]==75.0, _ops4
assert not any(o["operator"]=="batch-by-capacity"
               for o in _ops4), _ops4
print("demand-vs-supply OK", _d[0]["text"][:80])
# supply covers demand: no ration invented
_ops5=operator_candidates(
    "A tanker carries 9000 litres to 80 houses. Each house "
    "needs 100 litres a day. How should it be shared?",
    {"constraints":[]},[],[])
assert not any(o["operator"]=="demand-vs-supply"
               for o in _ops5), _ops5
print("demand covered, no ration OK")

# Round 21b: tailor shape -- each item takes X, stock short.
_ops6=operator_candidates(
    "A tailor has 7 metres of cloth. Each bag takes 0.8 "
    "metres and 12 bags are promised for tomorrow. The "
    "shops are closed and he cannot buy more cloth. What "
    "should he do?",{"constraints":[]},[],[])
_d6=[o for o in _ops6 if o["operator"]=="demand-vs-supply"]
assert _d6 and abs(_d6[0]["derived"]["need_total"]-9.6)<0.01 \
    and abs(_d6[0]["derived"]["shortfall"]-2.6)<0.01, _ops6
assert "8 full bags" in _d6[0]["text"], _d6[0]["text"]
print("tailor demand-vs-supply OK")

# Round 21c: ies-plural recipients (families/family).
_ops7=operator_candidates(
    "A relief kitchen has 900 kilograms of rice. Each "
    "family needs 15 kilograms and there are 80 families, "
    "with no more rice coming. How should it be shared?",
    {"constraints":[]},[],[])
assert any(o["operator"]=="demand-vs-supply"
           and o["derived"]["share_each"]==11.25
           for o in _ops7), _ops7
print("families demand-vs-supply OK")

# Round 23: aggregate claims -- periods multiplied, new
# surface forms, counted-noun supply, sales-vocab gate.
_ops8=operator_candidates(
    "A relief camp has one 850 litre tanker for 320 "
    "families. The families need 4 litres each a day and "
    "the next tanker comes in 2 days. There is no other "
    "water source and nothing can be bought. How should "
    "the water be shared?",{"constraints":[]},[],[])
_d8=[o for o in _ops8 if o["operator"]=="demand-vs-supply"]
assert _d8 and _ops8[0]["operator"]=="demand-vs-supply" \
    and _d8[0]["derived"]["need_total"]==2560 \
    and _d8[0]["derived"]["shortfall"]==1710 \
    and _d8[0]["derived"]["share_each"]==1.33 \
    and _d8[0]["derived"]["allocation_sum"]==850.0, _ops8
assert "cut price" not in _ops8[0]["text"] \
    and "every familie " not in _ops8[0]["text"], _ops8[0]["text"]
print("aggregate claims periods OK")
_ops9=operator_candidates(
    "A hostel kitchen has 700 eggs. Each student is "
    "promised 2 eggs every morning for 5 mornings, and "
    "there are 96 students. No more eggs can be bought "
    "this week. What should the kitchen do?",
    {"constraints":[]},[],[])
_d9=[o for o in _ops9 if o["operator"]=="demand-vs-supply"]
assert _d9 and _d9[0]["derived"]["need_total"]==960 \
    and _d9[0]["derived"]["shortfall"]==260, _ops9
print("promised-every-morning claims OK")
_ops10=operator_candidates(
    "A depot must clear 300 crates inside 5 hours before "
    "the road closes. How should the clearing be "
    "sequenced?",{"constraints":[]},[],[])
_dl=[o for o in _ops10
     if o["operator"]=="deadline-sequencing"]
assert _dl and "price" not in _dl[0]["text"] \
    and "buyers" not in _dl[0]["text"], _ops10
print("deadline sales-vocab gate OK")
_ops11=operator_candidates(
    "A school kitchen has 900 bananas. Each child is "
    "promised 1 banana every morning for 4 mornings, and "
    "there are 280 children. No more bananas are coming. "
    "What should the kitchen do?",{"constraints":[]},[],[])
assert any(o["operator"]=="demand-vs-supply"
           and o["derived"]["need_total"]==1120
           for o in _ops11), _ops11
print("child/children claims OK")

# Round 24: aperture-fit. Dimension vs opening is operator
# territory (Warren & Whang 1987 ratio; silhouette rule):
# impossible geometry named exactly, orientation-dependent
# fit presents the narrow face, no operator without both
# an object dimension and an opening dimension.
_ops12=operator_candidates(
    "Move a 180 kg upright freezer, 72 cm deep, to the "
    "basement storeroom. The stair turn is 68 cm, there "
    "is no lift, it cannot be tipped onto its side, and "
    "the landlord forbids removing the railing. Give a "
    "plan or name the impossible limit.",
    {"constraints":[]},[],[])
_ap=[o for o in _ops12 if o["operator"]=="aperture-fit"]
assert _ap and _ap[0]["derived"]["verdict"]== \
    "impossible-as-stated" \
    and _ap[0]["derived"]["deficit_cm"]==4.0 \
    and "72 cm" in _ap[0]["text"] \
    and "68 cm" in _ap[0]["text"], _ops12
print("aperture impossible named OK")
_ops13=operator_candidates(
    "Move a glass aquarium 210 cm long, 95 cm wide and "
    "60 cm deep through a doorway 82 cm wide and 205 cm "
    "high into the hall. The glass must not twist. How?",
    {"constraints":[]},[],[])
_ap13=[o for o in _ops13 if o["operator"]=="aperture-fit"]
assert _ap13 and _ap13[0]["derived"]["verdict"]== \
    "orientation-dependent" \
    and _ap13[0]["derived"]["presented_cm"]==60.0 \
    and _ap13[0]["derived"]["aperture_cm"]==82.0, _ops13
print("aperture orientation OK")
_ops14=operator_candidates(
    "Plan a birthday party for 20 children with a cake "
    "and balloons.",{"constraints":[]},[],[])
assert not [o for o in _ops14
            if o["operator"]=="aperture-fit"], _ops14
print("aperture abstains without dimensions OK")

# Round 24b: multi-group claims with stated priority.
_ops15=operator_candidates(
    "A relief camp has 900 litres of water. 40 infants "
    "need 3 litres a day and must be served first, 120 "
    "adults need 2 litres a day, for 4 days until the "
    "next tanker. No more water can be bought. How "
    "should it be shared?",{"constraints":[]},[],[])
_mg=[o for o in _ops15
     if o["operator"]=="multi-group-claims"]
assert _mg and _mg[0]["derived"]["need_total"]==1440 \
    and _mg[0]["derived"]["allocation_sum"]==900 \
    and _mg[0]["derived"]["groups"][0][
        "allocated_each"]==3.0 \
    and _mg[0]["derived"]["groups"][1][
        "allocated_each"]==0.875, _ops15
print("multi-group priority claims OK")
_ops16=operator_candidates(
    "A village kitchen has 1200 kg of rice. 50 elderly "
    "residents need 1 kg a day and must be served first, "
    "200 workers need 2 kg a day, for 5 days until the "
    "next truck. No more rice can be bought. How should "
    "it be shared?",{"constraints":[]},[],[])
_mg16=[o for o in _ops16
       if o["operator"]=="multi-group-claims"]
assert _mg16 and _mg16[0]["derived"]["priority"]== \
    "residents" and _mg16[0]["derived"]["groups"][0][
        "allocated_each"]==1.0 \
    and "elderlies" not in _mg16[0]["text"], _ops16
print("multi-group priority binds to served group OK")

# round 25 live miss: "each of 140 families needs 3 kg per
# week for 4 weeks, no more flour will arrive" -- claims
# parse (of-the optional, recipient in adj slot) and
# rate-reorder suppressed on no-resupply wall
_t25=("A relief kitchen has 1050 kg of flour. Each of 140 "
      "families needs 3 kg per week for 4 weeks, and no "
      "more flour will arrive. How should the flour be "
      "shared so every family gets the same each week?")
_ops25=operator_candidates(_t25,{"constraints":[]},[],[])
assert _ops25 and _ops25[0]["operator"]=="demand-vs-supply", _ops25
assert _ops25[0]["derived"]["need_total"]==1680
assert _ops25[0]["derived"]["share_each"]==1.88
assert all(o["operator"]!="rate-and-reorder" for o in _ops25)
print("claims each-of-N + no-resupply reorder ban OK")

# round 26 values-tradeoff: decided only by stated facts.
# Dominance / lexicographic / stated weights / threshold
# sole-survivor / protected value / all-walls conflict;
# conflicting criteria with no stated priority or weights
# must NOT invent a winner (equal-weight win counting is
# an invented weight).
def _trade(t):
    return [o for o in operator_candidates(
        t, {"constraints": []}, [], [])
        if o["operator"] == "values-tradeoff"]
_t = _trade("Choose a pump. Option A costs 400, speed 90, "
            "noise 60. Option B costs 550, speed 70, "
            "noise 75. Which should we buy?")
assert _t and _t[0]["derived"]["rule"] == "dominance" \
    and _t[0]["derived"]["winner"] == "a" \
    and _t[0]["derived"]["sacrifice"] == [], _t
_t = _trade("Option A costs 300 and reliability 80. "
            "Option B costs 520 and reliability 95. "
            "Reliability matters most, then cost. Which?")
assert _t and _t[0]["derived"]["rule"] == "lexicographic" \
    and _t[0]["derived"]["winner"] == "b" \
    and any("cost 300" in s
            for s in _t[0]["derived"]["sacrifice"]), _t
_t = _trade("Option A costs 200, quality 60, speed 50. "
            "Option B costs 400, quality 90, speed 80. "
            "Cost counts 40%, quality 35%, speed 25%. "
            "Choose.")
assert _t and _t[0]["derived"]["rule"] == "weighted-stated" \
    and _t[0]["derived"]["winner"] == "b" \
    and _t[0]["derived"]["scores"] == {"a": 0.4, "b": 0.6}, _t
_t = _trade("Budget cap 500. Option A costs 650, quality 95. "
            "Option B costs 450, quality 70. Which?")
assert _t and _t[0]["derived"]["rule"] == "sole-survivor" \
    and _t[0]["derived"]["winner"] == "b", _t
_t = _trade("Never trade crew safety for schedule. "
            "Option A safety 60, duration 3. "
            "Option B safety 90, duration 6. Choose.")
assert _t and _t[0]["derived"]["rule"] == "protected-value" \
    and _t[0]["derived"]["winner"] == "b", _t
_t = _trade("Option A is cheaper but slower than option B. "
            "Option B is pricier but faster. Which?")
assert _t == [], _t
_t = _trade("Budget cap 300. Option A costs 450, quality 80. "
            "Option B costs 520, quality 90. Choose one.")
assert _t and _t[0]["derived"]["rule"] == \
    "all-walls-violated" and "which" in _t[0]["text"], _t
_t = _trade("Option A is lighter but weaker. Option B is "
            "heavier but stronger. Strength matters most. "
            "Which?")
assert _t and _t[0]["derived"]["winner"] == "b" \
    and "no magnitude" in _t[0]["text"], _t
print("values-tradeoff rules OK")
