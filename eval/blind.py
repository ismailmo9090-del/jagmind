"""Make blind X/Y pairs for a stage from alone + mind answers.

Alone answers are reused across stages (same LLM, same tasks);
mind answers are regenerated per stage. Usage:
  python3 eval/blind.py <label> <mind-answers-file>...
Stage5: JAGMIND_EVAL_TASKS=eval/tasks-stage5.json and alone
answers in eval/answers-stage5-alone-*.json (fresh, not the
reused baseline files); see eval/stage5-protocol.md.
"""
import json, os, random, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(label, mind_files):
    tasks_file = os.environ.get("JAGMIND_EVAL_TASKS",
                                "eval/tasks.json")
    tasks = {t["id"]: t for t in json.load(
        open(os.path.join(ROOT, tasks_file)))}
    alone = {}
    alone_files = sorted(
        f for f in os.listdir(os.path.join(ROOT, "eval"))
        if f.startswith(f"answers-{label}-alone-")
        and f.endswith(".json"))
    if not alone_files:  # stages 1-4 reused baseline answers
        alone_files = ["answers-baseline-1.json",
                       "answers-baseline-2.json",
                       "answers-baseline-3.json"]
    for f in alone_files:
        for a in json.load(open(os.path.join(ROOT, "eval", f))):
            alone[a["id"]] = a["alone"]
    mind = {}
    for f in mind_files:
        for a in json.load(open(os.path.join(ROOT, "eval", f))):
            mind[a["id"]] = a["mind"]
    rng = random.Random(hash(label) & 0xffff)
    pairs, key = [], {}
    for tid in sorted(tasks):
        x_mind = rng.random() < 0.5
        pairs.append({"id": tid, "task": tasks[tid]["task"],
                      "X": mind[tid] if x_mind else alone[tid],
                      "Y": alone[tid] if x_mind else mind[tid]})
        key[str(tid)] = {"X": "mind" if x_mind else "alone",
                         "Y": "alone" if x_mind else "mind"}
    json.dump(pairs, open(os.path.join(
        ROOT, f"eval/pairs-{label}.json"), "w"),
        indent=1, ensure_ascii=False)
    json.dump(key, open(os.path.join(
        ROOT, f"eval/key-{label}.json"), "w"), indent=1)
    print(label, len(pairs))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
