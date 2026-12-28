"""Epistemic ledger E1 (loop99-48).

Event-sourced belief fold: believed content is written only
by acted/perceived/told access (Birch & Bloom 2007
quarantine as code invariant); ignorance != false belief
(Hogrefe, Wimmer & Perner 1986); presence != seeing;
access binds by sentence/event locality, never character
distance (the old window answered the same facts
differently with longer clauses). Paired controls differ
in exactly one stated fact.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from task_engine import (_belief_files, _belief_headline,
                         ask_question)

def focal(task):
    r = _belief_files(task)
    assert r and r["mental_state_question"], r
    return r["focal"]

def file_of(task, agent):
    r = _belief_files(task)
    assert r, task
    return next(f for f in r["files"] if f["agent"] == agent)

# 1 absent vs watching, same prior access: believed flips
base = ("The baker put the recipe card in the wooden box "
        "while Priya watched. Then the baker moved the "
        "recipe card from the wooden box to the steel tin "
        "{}. Where will Priya look first?")
f = focal(base.format("while Priya was out"))
assert f["believed_location"] == "wooden box", f
assert f["access"] == "absent" and f["false_belief"], f
assert f["state"] == "false_belief" and f["complete"], f
g = focal(base.format("while Priya watched"))
assert g["believed_location"] == "steel tin", g
assert g["access"] == "saw" and g["state"] == "knows", g
assert f["world_location"] == g["world_location"], (f, g)
print("OK pair1 absent/watching flips believed only")

# 2 distance invariance: long filler, identical file
long = ("The baker put the recipe card in the wooden box "
        "while Priya watched. The morning rush filled the "
        "shop with school children, office workers and a "
        "long queue at the counter, and the ovens ran "
        "without a pause through the whole busy hour. "
        "Priya left for the market. Then the baker moved "
        "the recipe card from the wooden box to the steel "
        "tin. Where will Priya look first?")
h = focal(long)
assert h["believed_location"] == "wooden box", h
assert h["access"] == "absent" and h["complete"], h
print("OK pair2 distance invariance + leave interval")

# 3 actor file vs absent bystander
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. Then the baker moved the recipe "
     "card from the wooden box to the steel tin while "
     "Priya was out. Where will the baker look first?")
f = focal(t)
assert f["agent"] == "baker" and f["access"] == "acted", f
assert f["believed_location"] == "steel tin", f
assert f["state"] == "knows" and f["complete"], f
print("OK pair3 mover knows by own action")

# 4 return after move does not update; return+watch does
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. Priya left. The baker moved the "
     "recipe card from the wooden box to the steel tin. "
     "Priya returned. Where will Priya look first?")
f = focal(t)
assert f["believed_location"] == "wooden box", f
assert f["access"] == "absent" and f["false_belief"], f
t2 = ("The baker put the recipe card in the wooden box "
      "while Priya watched. Priya left. Priya returned. "
      "The baker moved the recipe card from the wooden box "
      "to the steel tin while Priya watched. "
      "Where will Priya look first?")
g = focal(t2)
assert g["believed_location"] == "steel tin", g
print("OK pair4 return alone grants no access")

# 5 two moves: first watched, second after leaving
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. The baker moved the recipe card "
     "from the wooden box to the steel tin while Priya "
     "watched. Priya left. The baker moved the recipe card "
     "from the steel tin to the glass jar. "
     "Where will Priya look first?")
f = focal(t)
assert f["believed_location"] == "steel tin", f
assert f["world_location"] == "glass jar", f
assert f["false_belief"] and f["complete"], f
print("OK pair5 intermediate belief stands")

# 6 ignorant vs false believer vs knower in one task
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. The baker moved the recipe card "
     "from the wooden box to the steel tin while Priya was "
     "out and Kabir watched. Where will Priya look first?")
priya = file_of(t, "Priya")
kabir = file_of(t, "Kabir")
baker = file_of(t, "baker")
assert priya["state"] == "false_belief", priya
assert kabir["state"] == "knows", kabir
assert baker["state"] == "knows", baker
t = ("The baker moved the recipe card from the wooden box "
     "to the steel tin while Priya was out. "
     "Where will Priya look first?")
f = focal(t)
assert f["state"] == "ignorant", f
assert f["predicted_first_search"] == "", f
assert not f["complete"] and "ever accessed" in f["missing"], f
print("OK pair6 three states distinct, ignorant predicts none")

# 7 narrator state never writes a file
t = ("The recipe card is in the wooden box. The baker "
     "moved the recipe card from the wooden box to the "
     "steel tin while Priya was out. "
     "Where will Priya look first?")
f = focal(t)
assert f["believed_location"] == "", f
assert f["state"] == "ignorant", f
print("OK pair7 narrator-state leak closed")

# 8 present-not-perceiving vs watching
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. The baker moved the recipe card "
     "from the wooden box to the steel tin while Priya "
     "was reading. Where will Priya look first?")
f = focal(t)
assert f["access"] == "present-not-perceiving", f
assert f["believed_location"] == "wooden box", f
assert f["false_belief"] and f["complete"], f
print("OK pair8 presence is not seeing")

# 9 told-then-moved vs moved-then-told (order swap)
t = ("Mira told Jonas the spare key is in the blue tin. "
     "Later Mira moved the spare key from the blue tin to "
     "the red tin unseen by Jonas. "
     "Where will Jonas look first?")
f = focal(t)
assert f["believed_location"] == "blue tin", f
assert f["channel"] == "told" and f["false_belief"], f
t = ("Mira moved the spare key from the blue tin to the "
     "red tin while Jonas was away. Then Mira told Jonas "
     "the spare key is in the red tin. "
     "Where will Jonas look first?")
g = focal(t)
assert g["believed_location"] == "red tin", g
assert g["access"] == "told" and g["state"] == "knows", g
print("OK pair9 testimony order flips believed")

# 10 unstated access: underdetermined, exact missing
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. The baker moved the recipe "
     "card from the wooden box to the steel tin. "
     "Where will Priya look first?")
f = focal(t)
assert f["outcome"] == "underdetermined", f
assert not f["complete"] and f["predicted_first_search"] == "", f
assert "steel tin" in f["missing"] and "Priya" in f["missing"], f
assert f["alternatives"] == ["wooden box", "steel tin"], f
print("OK pair10 unstated names exact event + alternatives")

# 11 conflict: watched and absent on same event
t = ("The baker put the recipe card in the wooden box "
     "while Priya watched. The baker moved the recipe "
     "card from the wooden box to the steel tin while "
     "Priya watched and Priya was out. "
     "Where will Priya look first?")
f = focal(t)
assert f["outcome"] == "inconsistent", f
assert not f["complete"] and "both" in f["missing"], f
print("OK pair11 conflict named, no side picked")

# 12 anti-template: headline structures differ by channel;
# noun-swap invariance of outcome/state/access
heads = set()
for task in (
    base.format("while Priya was out"),
    base.format("while Priya watched"),
    "The baker put the recipe card in the wooden box "
    "while Priya watched. The baker moved the recipe card "
    "from the wooden box to the steel tin while Priya was "
    "reading. Where will Priya look first?",
    "Mira moved the spare key from the blue tin to the red "
    "tin while Jonas was away. Then Mira told Jonas the "
    "spare key is in the red tin. Where will Jonas look "
    "first?",
    "The baker moved the recipe card from the wooden box "
    "to the steel tin while Priya was out. "
    "Where will the baker look first?"):
    f = focal(task)
    assert f["complete"], f
    import re as _re
    skel = _belief_headline(f)
    for span in (f["agent"], f["object"],
                 f["believed_location"], f["world_location"]):
        if span:
            skel = skel.replace(span, "X")
    heads.add(skel)
assert len(heads) == 5, heads
swap = ("The tailor put the brass button in the cedar "
        "drawer while Meena watched. Then the tailor moved "
        "the brass button from the cedar drawer to the "
        "iron box while Meena was out. "
        "Where will Meena look first?")
f, g = focal(base.format("while Priya was out")), focal(swap)
assert (f["state"], f["access"], f["outcome"]) == \
       (g["state"], g["access"], g["outcome"]), (f, g)
assert "Meena" in _belief_headline(g)
assert "Priya" not in _belief_headline(g)
print("OK pair12 headline variation + noun-swap invariance")

# 13 witness-of-actor binding: Ravi saw Sana move -> Sana
# actor, Ravi saw (not actor)
t = ("Ravi saw Sana move the brass key from the oak "
     "drawer to the iron box. Where will Ravi look first?")
f = focal(t)
assert f["access"] == "saw", f
assert f["believed_location"] == "iron box", f
sana = file_of(t, "Sana")
assert sana["access"] == "acted", sana
print("OK pair13 perceiver is witness, not actor")

# 14 payload compatibility: pre-E1 keys present
f = focal(base.format("while Priya was out"))
for k in ("agent", "object", "believed_location",
          "world_location", "access", "belief_source",
          "false_belief", "privileged_fact",
          "predicted_first_search", "complete"):
    assert k in f, k
print("OK pair14 payload keys preserved, new keys additive")
# 15 ask path headlines the fold, not a graph chain
r = ask_question(None, base.format("while Priya was out"))
assert r["status"] == "done" and r["confidence"] == 0.74, r
assert "wooden box" in r["mind_says"], r
assert r["theory_of_mind"]["state"] == "false_belief", r
r = ask_question(None, "The baker moved the recipe card "
                 "from the wooden box to the steel tin while "
                 "Priya was out. Where will Priya look first?")
assert r["status"] == "low_confidence", r
assert "ever accessed" in r["low_confidence_reason"], r
assert r["theory_of_mind"]["state"] == "ignorant", r
print("OK pair15 ask path fold headline + honest abstain")
print("ALL OK")
