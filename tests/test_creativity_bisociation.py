"""Creativity/bisociation round (loop 99, round 11).

Novelty is measured semantic distance/uncommonness in the
mind's own graph blended with the field bucket (Mednick 1962;
Benedek et al. 2013 uncommon responses; Beaty et al. SemDis
semantic distance predicts creativity ratings), novelty and
feasibility are separate heads so one multiplied gate cannot
silently veto a novel candidate under uncertainty (Mueller,
Melwani & Goncalo 2012), and high-novelty low-feasibility
candidates are held as preinventive structures for incubation
(Geneplore: Finke, Ward & Smith 1992) instead of dropped.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from deep_mind import _creativity

ROOT = {"constraints": ["no money"], "constraints_inferred": False}
CTX = ["tea", "stall", "customers", "morning"]

def rel(a, r, b):
    return {"a": a, "rel": r, "b": b, "evidence": "lived"}

# Distant-field remote arrow: high measured distance.
remote = _creativity(
    {"word": "tide", "field": "nature"},
    [rel("tide", "cause", "harbor")], [], CTX, ROOT,
    task_fields=("food",))
# Distant-field hub wired straight into the task context:
# same bucket, but a common associate, so novelty must fall.
hub_rels = [rel("market", "related", c) for c in CTX] + [
    rel("market", "related", f"w{i}") for i in range(16)]
hub = _creativity(
    {"word": "market", "field": "nature"}, hub_rels, [], CTX,
    ROOT, task_fields=("food",))
print("remote", remote)
print("hub", hub)
assert remote["measured_distance"] > 0.85, remote
assert hub["direct_link_share"] > 0, hub
assert hub["novelty"] < remote["novelty"] - 0.15, (hub, remote)

# Same-field word whose arrow lands wholly outside context:
# uncommon associate, novelty rises above the old 0.15 bucket.
same = _creativity(
    {"word": "kettle", "field": "food"},
    [rel("kettle", "cause", "whistle")], [], CTX, ROOT,
    task_fields=("food",))
print("same-field uncommon", same)
assert same["novelty"] > 0.35, same

# Separate heads: feasibility is groundedness x respect and
# does not contain novelty; product remains for compatibility.
for c in (remote, hub, same):
    assert abs(c["feasibility"] - round(
        c["groundedness"] * c["constraint_respect"], 3)) < 0.002, c
    assert c["product"] > 0, c

# Forbidden endpoint: respect and feasibility collapse to 0
# while novelty stays readable on its own head.
forbidden = _creativity(
    {"word": "tide", "field": "nature"},
    [rel("tide", "cause", "harbor")], [], CTX, ROOT,
    task_fields=("food",), negated=("harbor",))
print("forbidden", forbidden)
assert forbidden["constraint_respect"] == 0, forbidden
assert forbidden["feasibility"] == 0, forbidden
assert forbidden["novelty"] > 0.8, forbidden

print("ALL OK")
