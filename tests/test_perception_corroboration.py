"""Perception round (2026-12-27): reliability-weighted cue
integration. One channel alone caps precision; independent
corroboration raises it; repetition by the same channel and
requests never do; corroborated sources earn a higher cap."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind

def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m

txt = "rain fills reservoir water supply village farmers"
m = fresh()
m.observe(txt, source="news")
rep = m.observe(txt, source="news")
ind = m.observe(txt, source="science")
assert rep["corroboration"]["independent"] == 0
assert rep["precision"] <= 0.85
assert ind["corroboration"]["sources"] == ["news"]
assert ind["precision"] > rep["precision"]
after = m.observe("people talk trust care friends village",
                  source="news")
assert after["corroboration"]["source_ceiling"] > 0.85
m2 = fresh()
m2.observe(txt, source="agent-task")
d = m2.observe(txt, source="science")
assert d["corroboration"]["independent"] == 0
print("perception corroboration OK", rep["precision"],
      ind["precision"], after["corroboration"])
