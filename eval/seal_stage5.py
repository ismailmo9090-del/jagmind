"""Verify the stage5 seal: task file hash, count, overlap.

Usage: python3 eval/seal_stage5.py
Exits non-zero and says why when the seal is broken. This
script never runs the mind and never prints task text, so
checking the seal does not unseal the tasks.
"""
import hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def verify():
    manifest = json.load(open(os.path.join(
        ROOT, "eval/stage5-manifest.json")))
    raw = open(os.path.join(ROOT, manifest["tasks_file"]),
               "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    problems = []
    if digest != manifest["tasks_sha256"]:
        problems.append(
            f"hash mismatch: {digest} != "
            f"{manifest['tasks_sha256']}")
    tasks = json.loads(raw)
    if len(tasks) != manifest["task_count"]:
        problems.append(
            f"count {len(tasks)} != {manifest['task_count']}")
    if len({t["id"] for t in tasks}) != len(tasks):
        problems.append("duplicate ids")
    old = {t["task"] for t in json.load(open(os.path.join(
        ROOT, "eval/tasks.json")))}
    overlap = old & {t["task"] for t in tasks}
    if overlap:
        problems.append(f"{len(overlap)} tasks overlap stages 1-4")
    domains = {}
    for t in tasks:
        domains[t["domain"]] = domains.get(t["domain"], 0) + 1
    if domains != manifest["domains"]:
        problems.append(f"domains {domains} != manifest")
    return problems, digest, domains


if __name__ == "__main__":
    problems, digest, domains = verify()
    if problems:
        print("stage5 seal BROKEN:", "; ".join(problems))
        sys.exit(1)
    print(f"stage5 seal OK sha256={digest} "
          f"tasks={sum(domains.values())} domains={domains}")
