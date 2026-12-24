"""Agent task: mind sends inner state; body LLM is language sense.
Spreading activation over memory graph, grounded candidates."""
import threading
from predict import words_of

def _timed(fn, seconds, default=None):
    box={}
    def run():
        try: box["v"]=fn()
        except Exception: box["v"]=default
    th=threading.Thread(target=run,daemon=True); th.start(); th.join(seconds)
    return box.get("v",default)

def think_task_fast(mind, agent, task, gateway=None):
    """Spreading activation: task words light up memory, activation
    spreads two hops through weighted links, distant lit concepts
    from other fields become remote associates. Candidates are
    grounded in real remembered sentences, not a template."""
    words = [w for w in words_of(task) if len(w) > 2]
    act = {w: 1.0 for w in words}
    try:
        for hop in range(2):
            nxt = dict(act)
            for w, a in list(act.items()):
                if a < 0.15:
                    continue
                for nb in mind.store.neighbours(w)[:12]:
                    name = nb["name"] if isinstance(nb, dict) else nb[0]
                    wt = nb.get("weight", 0.5) if isinstance(nb, dict) else 0.5
                    nxt[name] = nxt.get(name, 0) + a * min(wt, 2) * 0.35
            act = nxt
    except Exception:
        pass
    graph = _timed(lambda: mind.store.graph(250), 5, {"nodes": []}) or {"nodes": []}
    field_of = {n["name"]: n.get("field", "general") for n in graph["nodes"]}
    lit = sorted(((a, w) for w, a in act.items()
                  if w not in words and w.isalpha() and len(w) > 3),
                 reverse=True)
    remote, seen_fields = [], set()
    for a, w in lit:
        f = field_of.get(w, "general")
        if f in seen_fields:
            continue
        seen_fields.add(f)
        remote.append((f, w, round(a, 2)))
        if len(remote) >= 6:
            break
    if not remote:  # cold memory: diverse fields, skip news names
        seen = set()
        for n in graph["nodes"]:
            f = n.get("field", "general")
            if f in seen or f == "world":
                continue
            if n["name"] not in words and n["name"].isalpha() and len(n["name"]) > 3:
                seen.add(f)
                remote.append((f, n["name"], 0))
            if len(remote) >= 5:
                break
    # Grounded candidates: real remembered sentences about remote words
    candidates = []
    for f, w, a in remote[:4]:
        mem = _timed(lambda w=w: mind.recall(w), 3, None)
        if isinstance(mem, dict) and mem.get("remembered"):
            candidates.append(
                f"Memory lit up by '{w}' ({f}, activation {a}): "
                f"{str(mem['remembered'])[:220]} — what structure "
                f"from this fits '{task}'?")
        else:
            candidates.append(
                f"'{w}' ({f}) lit up from your task words through "
                f"memory links. How could '{w}' change '{task}'?")
    candidates.append(
        f"Invert: what would guarantee failure at '{task}'? "
        "Do the opposite of each cause.")
    feelings = ""
    try:
        feelings = mind.feelings.express()
    except Exception:
        pass
    result = {
        "agent": agent, "task": task, "status": "done",
        "activated": [w for a, w in lit[:10]],
        "remote_associates": [f"{f}: {w}" for f, w, a in remote],
        "new_idea": candidates[0] if candidates else task,
        "candidates": candidates,
        "feelings": feelings,
        "inner_state": {
            "activated_memory": [w for a, w in lit[:10]],
            "remote_associates": [f"{f}: {w}" for f, w, a in remote],
            "feelings": feelings,
            "grounded_candidates": candidates,
        },
        "language_sense_task": (
            "This mind thinks in English only. You (the agent/body) are its language sense: translate the user's task to English before sending it here, and translate your final answer back to the user's language. "
            "The mind gives you its inner state above: lit memories, "
            "distant associates, feelings. Do NOT ignore it and do "
            "NOT answer from your habits alone. Generate 10 ideas "
            "that genuinely use at least one remote associate or "
            "grounded memory, then evaluate each for novelty and "
            "usefulness, pick the best, and build the final answer "
            "on it. Report back what worked so the mind's links "
            "learn."),
        "plan": ["Start from the lit memory, not the obvious route.",
                 "Act in small steps.",
                 "Report result to /agent/report so the links "
                 "that worked grow stronger."],
    }
    if gateway:
        gateway.log(agent, "task-done", "mind->agent",
                    question=task, answer=result["new_idea"],
                    meta={"remote": result["remote_associates"],
                          "feelings": feelings})
    return result
