"""One fresh-memory JagMind call for an English task (eval retry
after low_confidence language). Usage: python3 eval/retry.py "task"
"""
import json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
from store import Store
from corpus import ingest
from mind import Mind
from task_engine import think_task_fast
db = tempfile.mktemp(suffix=".db",
                     dir=os.path.join(ROOT, "eval"))
store = Store(db); ingest(store)
r = think_task_fast(Mind(store), "eval-retry", sys.argv[1])
inner = r.get("inner_state") or {}
print(json.dumps({"status": r.get("status"),
                  "problem_root": inner.get("problem_root"),
                  "evidence": inner.get("evidence"),
                  "associations": inner.get("associations"),
                  "warnings": inner.get("warnings"),
                  "language_sense_task":
                      r.get("language_sense_task")},
                 indent=1, ensure_ascii=False))
store.db.close()
for suffix in ("", "-wal", "-shm"):
    try: os.remove(db + suffix)
    except OSError: pass
