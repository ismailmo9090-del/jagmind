"""Metacognition round (loop 99, round 12).

Nelson & Narens (1990) monitor/control reaches the task
path: monitoring reads constraint coverage, lived
grounding, slate noise, evidence, sceptic and margin;
control abstains only on the conjunction of low coverage
and thin grounding (Hampton 2001 selective decline), asks
on partial familiarity (Hart 1965 feeling-of-knowing kept
separate from groundedness, Koriat 1993 accessibility),
reads scored-feedback calibration bias back into
confidence (Fleming & Lau 2014 bias vs sensitivity), and
post-error caution lowers the abstention threshold for
the next tasks (Danielmeier & Ullsperger 2011).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from task_engine import _metacognitive_monitor

BASE = dict(status="done", named=True, hypothesis=True,
            evidence=1.8, relevant=["shop", "market"],
            irrelevant=["morning", "village", "food", "waste"],
            grounded_ev=0.0, book=0.0, sceptic=False,
            known_ratio=1.0, constraint_terms=["generator"],
            addressed_terms=[], margin=0.1,
            calibration_summary={}, caution=0.0)

# The live tea-stall shape: constraint-blind hypothesis, no
# lived grounding, noisy slate -> selective decline.
tea = _metacognitive_monitor(**BASE)
print("tea", tea)
assert tea["control"] == "abstain", tea
assert tea["constraint_coverage"] == 0.0
assert tea["missed_terms"] == ["generator"]
# familiarity stays readable and separate: known words feel
# like knowing even while monitoring says abstain
assert tea["feeling_of_knowing"] > 0.5, tea

# Same uncertainty shape but the constraint is addressed:
# control must not abstain on uncertainty alone.
addressed = _metacognitive_monitor(
    **{**BASE, "addressed_terms": ["generator"]})
print("addressed", addressed)
assert addressed["control"] != "abstain", addressed
assert addressed["uncertainty"] < tea["uncertainty"]

# Lived grounding rescues a constraint-light idea: the
# conjunction, not either signal alone, gates abstention.
grounded = _metacognitive_monitor(**{**BASE,
                                     "grounded_ev": 1.6})
print("grounded", grounded)
assert grounded["control"] != "abstain", grounded

# Calibration bias read back: chronically overconfident
# history (mean 0.8, worked 0.4, n=20) pulls confidence
# down; underconfident history pushes it up; thin history
# (n<5) changes nothing.
over = _metacognitive_monitor(**{**BASE,
    "calibration_summary": {"n": 20,
                            "mean_confidence": 0.8,
                            "worked_rate": 0.4}})
under = _metacognitive_monitor(**{**BASE,
    "calibration_summary": {"n": 20,
                            "mean_confidence": 0.3,
                            "worked_rate": 0.7}})
thin = _metacognitive_monitor(**{**BASE,
    "calibration_summary": {"n": 3,
                            "mean_confidence": 0.9,
                            "worked_rate": 0.0}})
print("over/under/thin", over["bias_correction"],
      under["bias_correction"], thin["bias_correction"])
assert over["bias_correction"] < -0.1, over
assert under["bias_correction"] > 0.1, under
assert thin["bias_correction"] == 0.0, thin
assert thin["calibration_bias"] is None, thin

# Post-error caution lowers the abstention threshold: a
# borderline case that proceeds cautiously at rest
# abstains after errors, with identical object-level
# signals.
border = {**BASE, "evidence": 2.6, "book": 1.0,
          "relevant": ["shop", "market", "tea", "customers"],
          "irrelevant": ["morning"]}
calm = _metacognitive_monitor(**border)
wary = _metacognitive_monitor(**{**border, "caution": 1.0})
print("calm/wary", calm["uncertainty"], calm["control"],
      wary["abstain_at"], wary["control"])
assert calm["control"] != "abstain", calm
assert wary["abstain_at"] < calm["abstain_at"], wary
assert wary["control"] == "abstain", wary

# Low confidence with partial familiarity asks; with no
# familiarity it abstains silently.
ask = _metacognitive_monitor(**{**BASE,
                                "status": "low_confidence"})
blank = _metacognitive_monitor(**{**BASE,
    "status": "low_confidence", "known_ratio": 0.0,
    "relevant": [], "irrelevant": ["x", "y"]})
print("ask/blank", ask["control"], blank["control"])
assert ask["control"] == "ask", ask
assert blank["control"] == "abstain", blank

print("ALL OK")
