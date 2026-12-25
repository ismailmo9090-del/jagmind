"""Eval harness: run JagMind on eval/tasks.json with FRESH memory.

A fresh base DB (seed + book corpus, zero lived episodes) is built
once and copied per task, so no task contaminates the next and the
reported fresh-memory problems are what gets measured.

Usage: python3 eval/run_mind.py <label> [tasks-file]
Writes eval/mind-<label>.json: per task, the full task response
trimmed to what a calling LLM would build on. The tasks file
defaults to eval/tasks.json (stages 1-4); stage5 passes
eval/tasks-stage5.json -- only at unsealing time, per
eval/stage5-protocol.md.
"""
import json, os, shutil, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)


def fresh_base(path):
    from store import Store
    from corpus import ingest
    if os.path.exists(path):
        os.remove(path)
    store = Store(path)
    ingest(store)
    store.db.close()


def main(label, tasks_file="eval/tasks.json"):
    from store import Store
    from mind import Mind
    from task_engine import think_task_fast
    tasks = json.load(open(os.path.join(ROOT, tasks_file)))
    tmp = tempfile.mkdtemp(prefix="jagmind-eval-",
                           dir=os.path.join(ROOT, "eval"))
    base = os.path.join(tmp, "base.db")
    fresh_base(base)
    out = []
    for t in tasks:
        db = os.path.join(tmp, "task.db")
        shutil.copy(base, db)
        store = Store(db)
        mind = Mind(store)
        t0 = time.time()
        try:
            r = think_task_fast(mind, "eval", t["task"])
        except Exception as e:  # record, never hide
            r = {"status": "error", "error": str(e)}
        inner = r.get("inner_state") or {}
        out.append({
            "id": t["id"], "domain": t["domain"], "task": t["task"],
            "seconds": round(time.time() - t0, 2),
            "status": r.get("status"),
            "confidence": r.get("confidence"),
            "low_confidence_reason": r.get("low_confidence_reason"),
            "activated": r.get("activated"),
            "relations": r.get("relations"),
            "new_idea": r.get("new_idea"),
            "candidates": r.get("candidates"),
            "problem_root": inner.get("problem_root"),
            "associations": inner.get("associations"),
            "activated_memories": inner.get("activated_memories"),
            "evidence": inner.get("evidence") or r.get("evidence"),
            "idea_skeletons": inner.get("idea_skeletons"),
            "feelings_deep": inner.get("feelings_deep"),
            "warnings": inner.get("warnings"),
            "perspectives": inner.get("perspectives"),
            "counter_evidence": inner.get("counter_evidence"),
            "bias_flags": inner.get("bias_flags"),
            "counterfactuals": inner.get("counterfactuals"),
            "new_idea_provenance": r.get("new_idea_provenance"),
            "provenance_id": r.get("provenance_id"),
            "language_sense_task": r.get("language_sense_task"),
        })
        store.db.close()
        os.remove(db)
    shutil.rmtree(tmp, ignore_errors=True)
    path = os.path.join(ROOT, f"eval/mind-{label}.json")
    json.dump(out, open(path, "w"), indent=1, ensure_ascii=False)
    needs = [((o.get("problem_root") or {}).get("real_need_underneath"))
             for o in out]
    print(f"{label}: {len(out)} tasks -> {path}")
    print("statuses:", {s: sum(1 for o in out if o['status'] == s)
                         for s in {o['status'] for o in out}})
    print("real_need counts:",
          {n: needs.count(n) for n in set(needs)})
    print("assoc counts:", [len(o.get('activated') or []) for o in out])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "baseline",
         sys.argv[2] if len(sys.argv) > 2 else "eval/tasks.json")
