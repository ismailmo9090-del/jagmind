"""Mahnoor re-audit blockers (2026-12-29): payload cap
guaranteed under grown state, desired/conditional mood
mints no typed relations. Fresh wordings throughout."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from meaning import extract_relations
from mind import Mind
from store import Store
from task_engine import (think_task_fast,
                         _enforce_payload_cap,
                         agent_power_contract)

# --- blocker 2: desired/conditional mint nothing, whatever
# concrete object they name (not only way/system/tool) ---
for text in (
        "The bakers wish for a cellar that prevents mould "
        "growing on cheese.",
        "Sailors hope to build a beacon that holds a lamp "
        "above the reef.",
        "Unless the sluice prevents flooding, the "
        "millpond drains away.",
        "Coopers want a hoop that holds barrel staves "
        "together.",
        "The guild desires a ledger that holds grain "
        "records.",
        "Provided that the gate holds back runoff, the "
        "pond stays full.",
        "Provided the gate holds back runoff, the pond "
        "stays full.",
        "We need a channel that carries water to dry "
        "plots.",
        "Millers plan to build a storehouse that "
        "prevents spoilage.",
        "She dreams of a beacon that holds a lamp.",
        "The guild seeks a storehouse that prevents "
        "spoilage.",
        "The desired storehouse prevents spoilage in "
        "summer.",
        "In case the gate prevents flooding, keep the "
        "boards ready.",
        "The tank holds water if the gate closes at "
        "night.",
        "Hopefully the new gate prevents flooding this "
        "winter.",
        "Their wish is a cellar that prevents mould on "
        "cheese.",
        "Bakers are hoping for a cellar that prevents "
        "mould.",
        "Farmers long for a channel that carries water.",
        "The pond stays full as long as the gate holds "
        "runoff."):
    assert extract_relations(text) == [], \
        (text, extract_relations(text))

# desired relations are not retained as lived structure
m0 = Mind(Store(tempfile.mktemp(suffix=".db")))
m0.offline = True
m0.observe("The bakers wish for a cellar that prevents "
           "mould on cheese.", source="test")
m0.observe("Unless the sluice prevents flooding, the "
           "millpond drains away.", source="test")
typed = m0.store.typed_relations(
    ["cellar", "mould", "sluice", "flooding"])
assert not any(t["a"] in ("cellar", "sluice")
               for t in typed), typed

# --- soft factual assertions survive the mood guard ---
def _rels(t):
    return {(a, r, b) for a, r, b, _ in
            extract_relations(t)}

assert ("hope", "cause", "patients") in _rels(
    "Hope helps patients recover during long treatment.")
assert ("tank", "has", "rainwater") in _rels(
    "The council provided a tank that holds rainwater "
    "for households.")
assert ("rooms", "feeds", "fermentation") in _rels(
    "Bakers wish for a cellar that prevents mould "
    "because cold rooms feed slow fermentation.")
assert ("smoke", "cause", "bees") in _rels(
    "Beekeepers want calm bees, and smoke calms bees "
    "during harvest.")
assert ("rain", "feeds", "wheat") in _rels(
    "Farmers need rain because rain feeds the wheat.")
assert ("bridge", "requires", "repair") in _rels(
    "The bridge needs repair because rust weakens "
    "steel.")
assert ("smoke", "cause", "bees") in _rels(
    "Smoke calms bees, though beekeepers want a hive "
    "that prevents stings.")
assert ("pumps", "feeds", "canal") in _rels(
    "Unless the sluice prevents flooding, the pond "
    "drains because pumps feed the canal.")
assert ("tank", "has", "water") in _rels(
    "The tank holds water for the village.")
assert ("pump", "requires", "electricity") in _rels(
    "The pump requires electricity and the tank holds "
    "water.")
assert ("rooms", "feeds", "fermentation") in _rels(
    "Bakers wish for a cellar that prevents mould. "
    "Cold rooms feed slow fermentation.")
assert ("rain", "cause", "crops") in _rels(
    "When rain falls, crops grow in wet fields.")

# --- blocker 1: grown state (30 observes + 100 ticks)
# deep-task payload always under the real cap ---
topics = [
    "The mill wheel turns the grindstone and the "
    "grindstone crushes wheat into flour for bakers.",
    "A cold cellar slows spoilage because low "
    "temperature retards mould on stored cheese.",
    "The lighthouse lamp guides fishing boats because "
    "its beam marks the reef at night.",
    "Beekeepers smoke the hive because smoke calms "
    "bees during honey harvest.",
    "A sluice gate controls the millpond because "
    "boards hold back spring runoff.",
    "Tanners soak hides in bark liquor because tannin "
    "preserves leather against rot.",
    "The cooper bands barrels with iron because hoops "
    "prevent staves from spreading.",
    "Sailmakers wax thread because wax seals seams "
    "against spray on long voyages.",
    "A windbreak of poplars shields orchards because "
    "branches slow winter gales.",
    "Potters wedge clay because kneading removes air "
    "pockets that crack pots in firing.",
]
m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
for i in range(30):
    m.observe(topics[i % len(topics)]
              + f" Season {i} notes mention granary "
                f"ledger entry {i} and harbour crew {i}.",
              source="test")
for _ in range(100):
    m.tick()
sizes = []
for task in (
        "Design a way for bakery owners to prevent "
        "flour shortage during winter without "
        "electricity, using stored grain, mill "
        "scheduling and delivery carts.",
        "Invent a mechanism for harbour keepers to "
        "prevent lantern oil shortage when storms "
        "block supply boats for weeks."):
    res = think_task_fast(m, "agent", task)
    size = len(json.dumps(res))
    sizes.append(size)
    assert size <= 15500, size
    assert res["status"] in (
        "done", "derived", "low_confidence"), res["status"]
    assert res.get("new_idea") or \
        res.get("low_confidence_reason"), res.keys()
    assert res["agent_power"]["server_llm"] is False
    assert isinstance(res.get("inner_state"), dict)
    assert isinstance(res.get("hypotheses", []), list)

# synthetic arbitrarily-grown payload: final bounding
# stage guarantees the cap, preserving headline, honesty
# warning, agent_power keys/flags, hypothesis labels
big = {
    "status": "derived", "confidence": 0.5,
    "new_idea": "Analogy hypothesis: "
                + "headline words " * 20,
    "mind_says": "x " * 300,
    "low_confidence_reason":
        "analogy hypothesis, not evidenced",
    "agent_power": {
        **agent_power_contract(),
        "dispatches": [{"kind": "research",
                        "detail": "d " * 500}
                       for _ in range(20)]},
    "hypotheses": [{"cause": "c " * 200,
                    "simulated": True, "status": "open",
                    "confidence": 0.4}
                   for _ in range(50)],
    "inner_state": {
        "warnings": ["hypothesis only, not a lived "
                     "fact: " + "w " * 200,
                     "sceptic note"],
        "associations": [{"word": f"w{i}",
                          "why": "y " * 200,
                          "memory_ids": [i]}
                         for i in range(200)],
        "idea_skeletons": [{"mechanism": "m " * 300,
                            "first_step": "f " * 300}
                           for _ in range(30)],
        "perspectives": [{"role": "sceptic",
                          "objection": "o " * 200,
                          "evidence_words": ["w1"]}]},
    "language_sense_task": "L " * 2000,
    "candidates": ["cand " * 100]}
before = len(json.dumps(big))
out = _enforce_payload_cap(big)
after = len(json.dumps(out))
assert before > 15500 and after <= 15500, (before, after)
assert out["status"] == "derived"
assert out["new_idea"].startswith("Analogy hypothesis:")
assert any("not a lived fact" in w
           for w in out["inner_state"]["warnings"]), \
    out["inner_state"]
assert set(agent_power_contract()) <= \
    set(out["agent_power"]), out["agent_power"].keys()
assert out["agent_power"]["server_llm"] is False
assert out["hypotheses"] and \
    out["hypotheses"][0]["simulated"] is True

# extreme: headline itself oversized still bounds
huge = {"status": "done", "confidence": 0.9,
        "new_idea": "H" * 100000,
        "mind_says": "H" * 100000,
        "inner_state": {"warnings": [
            "not a lived fact, hypothesis"]},
        "agent_power": agent_power_contract(),
        "hypotheses": []}
out = _enforce_payload_cap(huge)
assert len(json.dumps(out)) <= 15500, len(json.dumps(out))
assert out["status"] == "done" and out["new_idea"]
assert any("not a lived fact" in w for w in
           out["inner_state"]["warnings"])

print("mahnoor reaudit blockers OK", sizes,
      "synthetic", before, "->", after)
