"""Loop99-47 Q1-Q3: difference rows, property binding with
provenance, propagation + means-ends search, headline gate.
Paired controls: one stated/held fact differs, output must
differ in the named field. Fresh domains throughout."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d

# 1. property present vs absent (stated adjective removed)
q = ("How can I keep the seedlings dry overnight? "
     "I have an absorbent cloth and a deep crate. "
     "No electricity.")
r = d.compose_mechanism(q)
assert r and r["status"] == "done", r
assert "absorbent cloth" in r["text"]
assert "Check after the first step" in r["text"]
assert r["composition"]["open"] == []
print("done mechanism OK:", r["text"][:90])

q_bare = ("How can I keep the seedlings dry overnight? "
          "I have a cloth and a crate. No electricity.")
rb = d.compose_mechanism(q_bare)
assert rb and rb["status"] == "low_confidence", rb
assert "moisture" in rb["missing"], rb["missing"]
assert "impossible" not in rb["reason"]
print("bare partial OK:", rb["missing"][:80])

# 2. prohibition wall prunes the only discharging means;
# removing the wall restores done. Banned means never in steps.
q_pro = ("How can I keep the seedlings dry overnight? "
         "I have an absorbent cloth. No absorb.")
rp = d.compose_mechanism(q_pro)
assert rp and rp["status"] == "low_confidence", rp
assert all(s["operator"] != "absorb"
           for s in rp["composition"]["steps"])
print("prohibition prune OK")

# 3. precondition chain: protection difference open ->
# pad step precedes carry; remove it -> carry alone.
q_chain = ("How can I keep the glass jars safe and move "
           "them across the yard? I have a thick blanket "
           "and a wheeled cart. No vehicle.")
rc = d.compose_mechanism(q_chain)
assert rc and rc["status"] == "done", rc
ops = [s["operator"] for s in rc["composition"]["steps"]]
assert ops.index("pad") < ops.index("carry"), ops
q_noprotect = ("How can I move the glass jars across the "
               "yard? I have a wheeled cart. No vehicle.")
rn = d.compose_mechanism(q_noprotect)
assert rn and rn["status"] == "done", rn
assert [s["operator"] for s in
        rn["composition"]["steps"]] == ["carry"]
print("precondition chain OK", ops)

# 4. threat pair: seal (del airflow) + ventilate cannot
# co-headline; moisture closed by one route only.
q_threat = ("How can I keep the herbs dry and cool? "
            "I have a sealed jar and a sunny ledge. No ice.")
rt = d.compose_mechanism(q_threat)
assert rt, rt
tops = {s["operator"] for s in rt["composition"]["steps"]}
assert not ({"seal", "cover"} & tops and
            "ventilate" in tops), tops
print("threat check OK", rt["status"], tops)

# 5. anti-template: same skeleton, different stated
# property -> different operator binding and different text.
q_a = ("How can I keep the seedlings dry? "
       "I have an absorbent cloth. No electricity.")
q_b = ("How can I keep the seedlings dry? "
       "I have a sunny ledge. No electricity.")
ra, rbb = d.compose_mechanism(q_a), d.compose_mechanism(q_b)
assert ra["status"] == rbb["status"] == "done", (ra, rbb)
assert ra["composition"]["steps"][0]["operator"] != \
    rbb["composition"]["steps"][0]["operator"]
assert ra["text"] != rbb["text"]
print("anti-template OK")

# 6. noun-swap invariance: structure identical, spans change.
q_swap = ("How can I keep the saplings dry overnight? "
          "I have an absorbent towel and a deep basket. "
          "No electricity.")
rs = d.compose_mechanism(q_swap)
assert rs and rs["status"] == "done", rs
assert [s["operator"] for s in rs["composition"]["steps"]] \
    == [s["operator"] for s in r["composition"]["steps"]]
assert "towel" in rs["text"] and "cloth" not in rs["text"]
print("noun swap OK")

# 7. held vs book property provenance (fake store arrows):
# book-only caps confidence and names the assumption.
class FakeStore:
    def __init__(self, ev):
        self.ev = ev
    def typed_relations(self, words, limit=None):
        return [{"a": "cloth", "b": "absorbent",
                 "rel": "has", "evidence": self.ev}]
q_held = ("How can I keep the seedlings dry? "
          "I have a cloth. No electricity.")
rh = d.compose_mechanism(q_held, store=FakeStore("lived:1"))
rk = d.compose_mechanism(
    q_held, store=FakeStore("conceptnet:/c/en/cloth"))
assert rh["status"] == rk["status"] == "done", (rh, rk)
assert rk["confidence"] < rh["confidence"]
assert "assumption to verify" in rk["text"]
assert "assumption" not in rh["text"]
print("provenance OK", rh["confidence"], rk["confidence"])

# 8. designed function alone binds nothing (used-for arrow
# suppressed): function-only resource stays partial.
class FuncStore:
    def typed_relations(self, words, limit=None):
        return [{"a": "cloth", "b": "absorbent",
                 "rel": "used-for", "evidence": "lived:1"}]
rf = d.compose_mechanism(q_held, store=FuncStore())
assert rf and rf["status"] == "low_confidence", rf
print("functional-fixedness guard OK")

# 9. empty domain must not veto closable differences, and
# a place noun ("store room") is not a containment goal.
q_room = ("How can I keep the wool blankets dry in the "
          "store room? I have a sealed trunk and a rope. "
          "No cupboard.")
rr = d.compose_mechanism(q_room)
assert rr and rr["status"] == "done", rr
q_mix = ("How can I keep the blankets dry and apart? "
         "I have a sealed trunk. No cupboard.")
rm = d.compose_mechanism(q_mix)
assert rm and rm["status"] == "low_confidence", rm
assert rm["composition"]["closed"] == ["moisture"], rm
assert rm["composition"]["open"] == ["separation"], rm
print("empty-domain partial OK")

# 10. non-mechanism controls never fire.
assert d.compose_mechanism("What is a school used for?") \
    is None
assert d.compose_mechanism(
    "How many trips are needed for 95 pupils?") is None
print("non-mechanism control OK")

# 11. direction-aware arrows (round 49): a whole's property
# never binds its part, and a reversed has arrow binds
# nothing; the same arrow in the right direction composes.
class DirStore:
    def __init__(self, a, rel, b):
        self.row = {"a": a, "b": b, "rel": rel,
                    "evidence": "lived:1"}
    def typed_relations(self, words, limit=None):
        return [self.row]
q_fringe = ("How can I keep the seedlings dry? "
            "I have a fringe. No electricity.")
r_leak = d.compose_mechanism(
    q_fringe, store=DirStore("absorbent", "has-part",
                             "fringe"))
assert r_leak and r_leak["status"] == "low_confidence", \
    r_leak
assert "moisture" in r_leak["missing"], r_leak["missing"]
r_rev = d.compose_mechanism(
    q_held, store=DirStore("absorbent", "has", "cloth"))
assert r_rev and r_rev["status"] == "low_confidence", r_rev
r_fwd = d.compose_mechanism(
    q_fringe, store=DirStore("fringe", "has", "absorbent"))
assert r_fwd and r_fwd["status"] == "done", r_fwd
print("direction-aware arrow pair OK")
print("ALL OK")
