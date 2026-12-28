"""Loop99-43: wave gates (monitored stopping), pace
restatement suppression, deriv-stem cache invariance."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d
from task_engine import _Deadline

# unit: failure count beats clock; yield resets empties
dl = _Deadline(2.5)
dl.wave_end("spread", 0)
assert dl.should_stop() is None
dl.wave_end("semantic-companions", 3)
assert dl.empty_waves == 0 and dl.yield_total == 3
dl.wave_end("a", 0); dl.wave_end("b", 0)
assert dl.should_stop() == "empty-waves"
print("wave bookkeeping OK")

# afford honours reserve
dl2 = _Deadline(0.5)
assert dl2.afford("x", 0.3, 0.9) is False  # 0.3+0.35 > 0.5
dl3 = _Deadline(2.5)
assert dl3.afford("x", 0.15, 0.35) is True
print("afford reserve OK")

# mechanism-ask: required-rate pace restatement suppressed
mech = ("Four potters must get 60 unfired pots across a "
        "ford in 2 hours. They have boards, mats, rope and "
        "baskets, the ford is slippery, and no vehicle can "
        "reach it. How should they get the pots across "
        "without breakage?")
words = ["potter", "pot", "ford"]
ops = d.operator_candidates(
    mech, d.problem_root(mech, words, []), words, [])
assert not any(o["operator"] == "rate-schedule"
               for o in ops), ops
print("pace restatement suppressed OK")

# paired control: genuine pace/schedule ask keeps it
pace = ("A bakery must finish 60 loaves in 2 hours with "
        "one oven. What pace and checkpoint schedule "
        "should they follow per hour?")
words2 = ["bakery", "loaf", "oven"]
ops2 = d.operator_candidates(
    pace, d.problem_root(pace, words2, []), words2, [])
assert any(o["operator"] == "rate-schedule"
           for o in ops2), ops2
print("pace control kept OK")

# deriv stem cache: same stems, repeated calls stable
for w, stem in [("revision", "revis"), ("revise", "revis"),
                ("customers", "custom"), ("exam", "exam")]:
    assert d._deriv_stem(w) == stem, (w, d._deriv_stem(w))
    assert d._deriv_stem(w) == stem
print("deriv stem cache OK")
print("ALL OK")
