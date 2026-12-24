"""Acceptance: loop, relational thought, homeostasis steering, bench."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import Store
from mind import Mind
mind = Mind(Store(tempfile.mktemp(suffix=".db")))
mind.observe("rain helps crops grow in fields", source="test")
mind.observe("people talk and trust grows with care", source="test")
r = mind.own_thought()
print(r)
assert r["chain"] and r["evidence"] and r["coherence"] >= 0
assert "connects to" in r["thought"]
acts = {}
for _ in range(100):
    mind.homeo.adjust(connection=-.45)
    a = mind.tick()["activity"]; acts[a] = acts.get(a, 0) + 1
print("connection-deficit activities:", acts)
assert acts.get("social", 0) >= 20
from bench import run
b = run(200)
print(b)
assert all(b[k] > 0 for k in ["mean_coherence","mean_groundedness",
    "novelty_rate","pct_thoughts_with_causal_content","need_diversity",
    "learning_rate"])
from task_engine import think_task_fast
import json as _json
r = think_task_fast(mind, "test", "student is scared of exams, how to help")
inner = r["inner_state"]
assert inner["problem_root"]["real_need_underneath"]
assert 8 <= len(inner["associations"]) <= 12
assert 3 <= len(inner["idea_skeletons"]) <= 5
assert all(s["mechanism"] and s["why_it_works"] and s["first_step"]
           for s in inner["idea_skeletons"])
assert inner["feelings_deep"]["needs"] and inner["warnings"]
assert len(_json.dumps(r)) < 9000
# meaning regression: direct associates recalled, meta words never
# neighbours, different tasks draw different associates (no fixed fill)
assert b["semantic_recall_at_5"] >= 0.75, b["semantic_recall_at_5"]
assert b["junk_associate_rate"] == 0.0
_sets=[set(v) for v in b["example_associates"].values()]
_over=[len(_sets[i]&_sets[j]) for i in range(len(_sets))
       for j in range(i+1,len(_sets))]
assert sum(_over)/len(_over) <= 4.0, _over
from meaning import extract_relations
assert any(r[1]=="cause" for r in extract_relations(
    "trust grows when people keep promises so friends feel safe"))
print("meaning OK recall",b["semantic_recall_at_5"],
      "assoc overlap",round(sum(_over)/len(_over),2))
# polluted-memory regression: one-off sensed words + chunk artefacts
# must never become associates or idea material; recurring words may
mind.observe("Crete debut album ending studio musician released songs",
             source="knowledge")
mind.store.add_node("finally+letting", field="chunk", novelty=0.95)
mind.store.link("finally+letting", "curiosity", 2.0)
for _ in range(3):
    mind.observe("customers return when tea tastes warm and welcome",
                 source="agent")
r2 = think_task_fast(mind, "test",
                     "improve a small tea shop with low budget")
_words2 = [a["word"] for a in r2["inner_state"]["associations"]]
assert not ({"crete", "debut", "ending", "finally+letting"} & set(_words2)), _words2
assert all("crete" not in c and "finally" not in c
           for c in r2["candidates"]), r2["candidates"]
print("groundedness OK", _words2)
print("deep inner_state OK", len(_json.dumps(r)), "bytes")
# task->memory learning loop: distinct related tasks ground domain
# words; an exact retry teaches nothing new; an unrelated cold task
# is not filled with the last domain learned; seed fields apply.
_m2 = Mind(Store(tempfile.mktemp(suffix=".db")))
assert _m2.store.node("world")["field"] == "world"
_a = think_task_fast(_m2, "test",
                     "how can a small tea shop get more customers")
assert _a["learned"]["from_task"] and "tea" in _a["learned"]["new_words"]
think_task_fast(_m2, "test",
                "tea shop customers return when welcome feels warm")
_b = think_task_fast(_m2, "test",
                     "warm welcome brings regular customers to a tea shop")
_bw = [a["word"] for a in _b["inner_state"]["associations"]]
assert {"tea", "shop", "customers"} & set(_bw), _bw
assert _b["inner_state"]["activated_memories"], _b["inner_state"]
_eps = _m2.store.episode_count()
_retry = think_task_fast(_m2, "test",
                         "how can a small tea shop get more customers")
assert not _retry["learned"]["from_task"]
assert _m2.store.episode_count() == _eps
assert _m2.store.node("tea")["support"] == 3
_c = think_task_fast(_m2, "test", "student is scared of exams, how to help")
_cw = [a["word"] for a in _c["inner_state"]["associations"]]
assert not ({"shop", "welcome", "warm"} & set(_cw)), _cw
# support backfill migration: drop the column, reopen, counts return
_path = _m2.store.db_path
_m2.store.db.execute("ALTER TABLE nodes DROP COLUMN support")
_m2.store.db.commit()
assert Store(_path).node("tea")["support"] == 3
print("task learning OK", _bw, "| unrelated:", _cw)
print("ALL OK")
