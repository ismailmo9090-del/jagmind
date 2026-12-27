"""Loop99-36: roster construction with interacting walls.

Shapes are invented here; the operator must construct an
exact assignment (CSP backtracking + counting forward
checks) or certify infeasibility with exact shortfall --
never a relaxed wall, never search failure as proof.
Research: research/loop99-36-roster-construction.md.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import deep_mind as d
import task_engine as te


def ops(task):
    return d.operator_candidates(task, d.problem_root(task, [], []),
                                 [], [])


def roster(task):
    got = [o for o in ops(task)
           if o["operator"] == "roster-construction"]
    assert len(got) == 1, (task, [o["operator"] for o in ops(task)])
    return got[0]


def no_roster(task):
    got = [o for o in ops(task)
           if o["operator"] == "roster-construction"]
    assert got == [], (task, got)


# feasible, interacting walls: consecutive cap + rest rule
o = roster("A depot has 6 guards for 7 days with 2 shifts a day, "
           "day shift and night shift. At least 1 guard on each "
           "shift. No guard works more than 3 consecutive days "
           "and each guard gets at least 2 rest days. "
           "Make the roster.")
assert o["derived"]["feasible"] == 1
assert o["derived"]["demand_shifts"] == 14
assert o["derived"]["max_run_observed"] <= 3
assert o["derived"]["min_rest_observed"] >= 2
assert "day 7" in o["text"] and "consecutive" in o["text"]
assert "rest days" in o["text"]
grid = o["derived"]["roster"]
assert len(grid) == 7 and all(len(day) == 2 for day in grid)
assert all(len(shift) >= 1 for day in grid for shift in day)

# evenings variant: exactly per period, no consecutive,
# each at least once, skill coverage from a small pool
o = roster("A hall has 9 volunteers over 4 evenings. Exactly 3 "
           "volunteers each evening, nobody works consecutive "
           "evenings, each volunteer works at least once, and "
           "only 2 are key-holders with at least 1 key-holder "
           "each evening. Give a roster or name the rule that "
           "makes it impossible.")
assert o["derived"]["feasible"] == 1
assert o["derived"]["max_run_observed"] == 1
flat = [name for day in o["derived"]["roster"]
        for shift in day for name in shift]
assert len(flat) == 12 and len(set(flat)) == 9

# infeasible by count x consecutive: demand 20, supply 16
o = roster("A ward has 4 attendants for 5 days with 2 shifts "
           "a day. At least 2 attendants on each shift and no "
           "more than 3 consecutive days for anyone. "
           "Can the shifts be covered?")
assert o["derived"]["feasible"] == 0
assert o["derived"]["demand_shifts"] == 20
assert o["derived"]["supply_max"] == 16
assert o["derived"]["shortfall"] == 4
assert "4 short" in o["text"] and "consecutive" in o["text"]
assert "Roster:" not in o["text"]

# infeasible by rest: demand 14, supply 12, shortfall 2
o = roster("A clinic has 3 operators for 7 days with 1 shift "
           "a day. At least 2 operators on each shift and at "
           "least 3 rest days each. Can the shifts be covered?")
assert o["derived"]["feasible"] == 0
assert o["derived"]["shortfall"] == 2
assert "rest" in o["derived"]["binding_wall"]

# named unavailability, feasible: absent on stated days
o = roster("A ward has 5 nurses named Asha, Bina, Cara, Diya "
           "and Esha for 4 days with 1 shift a day. At least 2 "
           "nurses on each shift, Bina is unavailable on days "
           "2 and 3, and no more than 2 consecutive days for "
           "anyone. Make the roster.")
assert o["derived"]["feasible"] == 1
grid = o["derived"]["roster"]
assert "Bina" not in grid[1][0] and "Bina" not in grid[2][0]
assert "unavailable" in o["text"] and "Bina" in o["text"]

# unavailability infeasible that day: supply 1 < 2 on day 3
o = roster("A ward has 3 nurses named Asha, Bina and Cara for "
           "3 days with 1 shift a day. At least 2 nurses on "
           "each shift, Asha is unavailable on day 3 and Bina "
           "is unavailable on day 3. Can the shifts be covered?")
assert o["derived"]["feasible"] == 0
assert o["derived"]["shortfall"] == 1
assert "day 3" in o["text"] and "unavailable" in o["text"]

# skill coverage infeasible: senior demand 10, supply 8
o = roster("A depot has 6 staff for 5 days with 2 shifts a "
           "day. At least 1 staff on each shift, 2 of them "
           "are senior, at least 1 senior on each shift, and "
           "no more than 3 consecutive days. "
           "Can the shifts be covered?")
assert o["derived"]["feasible"] == 0
assert o["derived"]["shortfall"] == 2
assert "senior" in o["derived"]["binding_wall"]

# skill coverage feasible with one more senior
o = roster("A depot has 6 staff for 5 days with 2 shifts a "
           "day. At least 1 staff on each shift, 3 of them "
           "are senior, at least 1 senior on each shift, and "
           "no more than 3 consecutive days. Make the roster.")
assert o["derived"]["feasible"] == 1
assert "senior" in o["text"]

# soft wall violated and named, hard walls still verified
o = roster("A depot has 6 guards for 7 days with 2 shifts a "
           "day. At least 1 guard on each shift, no more than "
           "3 consecutive days, at least 2 rest days each, "
           "and prefer weekends off if possible. "
           "Make the roster.")
assert o["derived"]["feasible"] == 1
assert o["derived"]["soft_violations"] >= 1
assert "weekend" in o["text"] and "violated" in o["text"]

# non-roster controls must not bind
no_roster("A pottery studio has 3 wheels that cannot be "
          "shared. The evening session lasts 90 minutes. "
          "7 trainees each need one uninterrupted 30-minute "
          "turn at a wheel. Can every trainee get a turn?")
no_roster("6 nurses prefer morning shifts, how to keep them "
          "happy over the next 7 days?")
no_roster("Shift the 40 boxes over 5 days with 6 workers "
          "helping.")
# missing minimum/wall: honest abstention path preserved
no_roster("A depot has 6 guards for 7 days with 2 shifts a "
          "day. Make the roster.")

# latency + determinism on a larger invented shape
_t = ("A hospital has 14 nurses for 14 days with 3 shifts a "
      "day. At least 2 nurses on each shift, no more than 4 "
      "consecutive days, and one nurse is unavailable on "
      "day 5. Make the roster.")
_st = time.time()
_o1 = roster(_t)
_el = time.time() - _st
assert _el < 0.5, _el
assert roster(_t)["text"] == _o1["text"]

# tier-0 end-to-end acceptance
_t = ("A depot has 6 guards for 7 days with 2 shifts a day, "
      "day shift and night shift. At least 1 guard on each "
      "shift. No guard works more than 3 consecutive days "
      "and each guard gets at least 2 rest days. "
      "Make the roster.")
_words = [w[:-1] if w.endswith("s") and len(w) > 4 else w
          for w in te.words_of(_t) if len(w) > 2]
_op, _root, _ops = te._tier0_operator(
    _t, _words, te._negated_terms(_t))
assert _op and _op["operator"] == "roster-construction", _op

print("test_roster_construction ALL OK")
