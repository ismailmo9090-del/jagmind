"""Semantic memory round (loop 99, round 5).

Categories are graded, not flat: a member is typical to the
degree its held features are shared with other members and
not shared outside the category (family resemblance / cue
validity). Semantic control amplifies a weak context-fitting
feature instead of letting the dominant association win.
An item with no held features has unknown typicality, and a
comparison ask that reaches only one side must abstain
instead of headlining a category fact as done.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind


def fresh():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    return Store(path)


def bird_rels():
    rels = []
    members = ["sparrow", "finch", "crow", "duck", "eagle",
               "owl"]
    for m in members:
        rels.append((m, "isa", "bird", "lived: fixture"))
    for m in members[:5]:
        rels += [(m, "capable", "fly", "lived: fixture"),
                 (m, "has", "feather", "lived: fixture")]
    for m in members[:3]:
        rels.append((m, "location", "nest", "lived: fixture"))
    rels += [("penguin", "isa", "bird", "lived: fixture"),
             ("penguin", "capable", "swim", "lived: fixture"),
             ("penguin", "has", "feather", "lived: fixture"),
             ("penguin", "location", "ice", "lived: fixture"),
             # fly is also held outside the category, so its
             # cue validity for bird must fall below feather's
             ("bat", "capable", "fly", "lived: fixture"),
             ("airplane", "capable", "fly", "lived: fixture")]
    return rels


def bird_store():
    s = fresh()
    s.add_relations(bird_rels())
    return s


# 1. Family resemblance: the member sharing the category's
#    features grades more typical than the member carrying
#    distinctive ones, and the shared features are named.
s = bird_store()
cmp_ = s.compare_typicality("bird", ["sparrow", "penguin"])
assert cmp_["verdict"] == "sparrow", cmp_
rows = {r["item"]: r for r in cmp_["items"]}
assert rows["sparrow"]["typicality"] > \
    rows["penguin"]["typicality"], rows
shared = {e["feature"]: e
          for e in rows["sparrow"]["shared_features"]}
assert shared["feather"]["shared_with"] >= 4, shared
# cue validity: fly leaks outside the category, feather does not
assert shared["fly"]["cue_validity"] < \
    shared["feather"]["cue_validity"], shared
dist = {e["feature"]
        for e in rows["penguin"]["distinctive_features"]}
assert {"swim", "ice"} <= dist, dist
print("typicality OK", rows["sparrow"]["typicality"],
      rows["penguin"]["typicality"], "margin", cmp_["margin"])

# 2. Thin record abstains: no held features / no membership
#    link is unknown typicality, never a verdict for the
#    better-documented side.
cmp2 = s.compare_typicality("bird", ["sparrow", "robin"])
assert cmp2["verdict"] is None, cmp2
assert any("robin" in r for r in cmp2["abstain_reasons"]), cmp2
print("thin-record abstention OK", cmp2["abstain_reasons"])

# 3. Semantic control: context amplifies a weak fitting
#    feature, raising that item's graded typicality and
#    reporting the amplification instead of hiding it.
base = s.typicality("sparrow", "bird")
ctx = s.typicality("sparrow", "bird", context=["nest"])
assert ctx["typicality"] > base["typicality"], (base, ctx)
assert "nest" in ctx["context_amplified"], ctx
print("semantic control OK", base["typicality"],
      ctx["typicality"])

# 4. Ask surface: a typicality comparison with held features
#    answers done naming the shared features; one with a
#    thin side abstains and never headlines a category fact.
m = Mind(fresh())
m.store.add_relations(bird_rels())
r = m.ask_question(
    "Which is a more typical bird, a sparrow or a penguin, "
    "and why?")
assert r["status"] == "done", r
assert "sparrow" in r["mind_says"], r["mind_says"]
assert r["typicality"]["verdict"] == "sparrow", r
r2 = m.ask_question(
    "Which is a more typical bird, a sparrow or a robin, "
    "and why?")
assert r2["status"] == "low_confidence", r2
assert "robin" in r2["mind_says"], r2["mind_says"]
assert r2["confidence"] <= 0.1, r2
print("ask typicality OK", r["status"], r2["status"])

# 5. General comparison gate: a non-typicality comparison
#    whose chain reaches only one side cannot headline done.
m2 = Mind(fresh())
m2.store.add_relations(bird_rels())
r3 = m2.ask_question(
    "Which flies better, a sparrow or a penguin?")
assert r3["status"] == "low_confidence" or (
    "sparrow" in str(r3.get("chain"))
    and "penguin" in str(r3.get("chain"))), r3
print("comparison gate OK", r3["status"], r3["mind_says"][:90])

print("ALL OK")
