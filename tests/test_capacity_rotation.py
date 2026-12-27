"""Loop99-34: capacity-rotation operator + role vetoes.

Shapes are invented here; the operator must compose from the
task's own four roles (resources, demand, window, turn) --
slot bound vs energy bound (Graham 1966; Martello & Toth
1990), never a seeded example.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import deep_mind as d
import task_engine as te


def ops(task):
    return d.operator_candidates(task, d.problem_root(task, [], []),
                                 [], [])


def cap(task):
    got = [o for o in ops(task)
           if o["operator"] == "capacity-rotation"]
    assert len(got) == 1, (task, [o["operator"] for o in ops(task)])
    return got[0]


# feasible: 3 wheels x 3 whole slots = 9 >= 7, 3 rounds
o = cap("A pottery studio has 3 wheels that cannot be shared. "
        "The evening session lasts 90 minutes. 7 trainees each "
        "need one uninterrupted 30-minute turn at a wheel. "
        "Can every trainee get a turn?")
assert o["derived"]["feasible"] == 1
assert o["derived"]["capacity_turns"] == 9
assert o["derived"]["rounds"] == 3
assert "9 turns against 7 trainees" in o["text"]
assert "1 trainee" in o["text"] and "1 trainees" not in o["text"]

# infeasible by indivisibility: energy fits (180<=200),
# whole slots do not (2x1=2 < 3) -- the gap is the answer
o = cap("A weaving shed has 2 looms. The morning session "
        "lasts 100 minutes. 3 weavers each need one "
        "uninterrupted 60-minute turn on a loom. "
        "Can each weaver get a full turn?")
assert o["derived"]["feasible"] == 0
assert o["derived"]["energy_ok"] == 1
assert o["derived"]["capacity_turns"] == 2
assert "indivisibility" in o["text"] and "1 short" in o["text"]

# split allowed: energy bound decides, feasible
o = cap("A music school has 2 practice rooms. The block "
        "lasts 100 minutes. 3 students each need 60 minutes "
        "in a room, and the time can be split into parts. "
        "Can every student get their time?")
assert o["derived"]["feasible"] == 1
assert o["derived"]["indivisible"] == 0
assert o["derived"]["resource_noun"] == "rooms"

# single turn longer than window
o = cap("A kiln room has 4 benches. The workshop lasts 45 "
        "minutes. 5 makers each need one uninterrupted "
        "60-minute turn at a bench. Can every maker finish?")
assert o["derived"]["feasible"] == 0
assert o["derived"]["resource_noun"] == "benches"
assert o["derived"]["demand_noun"] == "makers"

# hours window + two-word resource head noun
o = cap("A clinic has 5 examination beds. The morning runs "
        "for 3 hours. 14 patients each need one uninterrupted "
        "40-minute turn on a bed. Can every patient be seen?")
assert o["derived"]["window_min"] == 180
assert o["derived"]["capacity_turns"] == 20
assert o["derived"]["feasible"] == 1

# missing resource role: no candidate, honest abstention path
got = [o for o in ops("7 trainees each need a 30-minute turn "
                      "and the session lasts 90 minutes. "
                      "Can every trainee get a turn?")
       if o["operator"] == "capacity-rotation"]
assert got == []

# role veto: capacity binding suppresses deadline/checkpoint
# rate reformulation of the same numbers
names = [o["operator"] for o in ops(
    "A studio has 3 wheels. The session lasts 90 minutes. "
    "30 trainees each need one uninterrupted 30-minute turn "
    "at a wheel. Can every trainee get a turn?")]
assert "capacity-rotation" in names
assert "deadline-sequencing" not in names
assert "checkpoint-feedback" not in names

# duration is never a workload for deadline-sequencing
names = [o["operator"] for o in ops(
    "The session lasts 90 minutes and 30 trainees are "
    "waiting outside the studio door.")]
assert "deadline-sequencing" not in names

# asked quantity: can-every feasibility parse
aq = d.asked_quantity("Can every trainee get a turn?")
assert aq and aq["kind"] == "feasibility"
aq = d.asked_quantity("Is there room for 12 students?")
assert aq and aq["kind"] == "feasibility" and aq["target"] == 12

# definitional appositive filler blocked (live false-done)
assert te._definitional_gazetteer(
    "Saimbeyli: Saimbeyli, historically known as Hadjin, is "
    "a town and district of Adana Province in present-day "
    "Turkey.", "14 nurses rotation at a clinic")
assert not te._definitional_gazetteer(
    "Rotate in 3 rounds: 3 trainees, then 3, then 1 trainee.",
    "trainees wheels session")

# wall naming under "cannot" is not proposing the walled thing
assert not te._positive_mention(
    "rotate inside cannot be shared", ["shared"])
assert te._positive_mention("share the terminals", ["share"])

# window phrase before the people head is not a trait:
# tier0 must accept the solved rotation
_t = ("A computer lab has 4 terminals that cannot be shared. "
      "The afternoon block lasts 2 hours. 11 students each "
      "need one uninterrupted 40-minute turn at a terminal. "
      "Can every student get a turn?")
_words = [w[:-1] if w.endswith("s") and len(w) > 4 else w
          for w in te.words_of(_t) if len(w) > 2]
_op, _root, _ops = te._tier0_operator(
    _t, _words, te._negated_terms(_t))
assert _op and _op["operator"] == "capacity-rotation", _op

print("test_capacity_rotation ALL OK")
