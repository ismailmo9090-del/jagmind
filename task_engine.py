"""Agent task: mind sends inner state; body LLM is language sense.
Activation = graph spreading x field prior + PPMI semantic similarity.
Candidates are generate-evaluate scored, grounded, relation-citing,
with provenance stored so feedback can adjust the exact links used."""
import threading
from predict import words_of
from meaning import field_weight, is_junk

def _timed(fn, seconds, default=None):
    box={}
    def run():
        try: box["v"]=fn()
        except Exception: box["v"]=default
    th=threading.Thread(target=run,daemon=True); th.start(); th.join(seconds)
    return box.get("v",default)

def think_task_fast(mind, agent, task, gateway=None):
    words=[w for w in words_of(task) if len(w)>2]
    store=mind.store
    # lazy embedding build if empty (cheap, episodes bounded)
    try:
        if not store.embedding(words[0]) if words else True:
            if store.episode_count()>0:
                _timed(store.rebuild_embeddings,4,None)
    except Exception:
        pass
    graph=_timed(lambda: store.graph(300),5,{"nodes":[]}) or {"nodes":[]}
    field_of={n["name"]:n.get("field","general") for n in graph["nodes"]}
    # 1) graph spreading, field-weighted, junk suppressed
    act={w:1.0 for w in words}
    try:
        for hop in range(2):
            nxt=dict(act)
            for w,a in list(act.items()):
                if a<0.12: continue
                for nb in store.neighbours(w)[:14]:
                    name=nb["name"]; wt=nb.get("weight",0.5)
                    f=field_of.get(name,nb.get("field","general"))
                    if is_junk(name,f): continue
                    nxt[name]=nxt.get(name,0)+a*min(wt,2)*0.35*field_weight(f)
            act=nxt
    except Exception:
        pass
    # 2) semantic similarity from task words (PPMI cosine)
    sem={}
    for w in words:
        for nb in _timed(lambda w=w: store.semantic_neighbours(w,8),3,[]) or []:
            sem[nb["name"]]=max(sem.get(nb["name"],0),nb["similarity"])
    for name,sim in sem.items():
        f=field_of.get(name,"general")
        if is_junk(name,f): continue
        act[name]=act.get(name,0)+sim*0.9*field_weight(f)
    lit=sorted(((round(a,3),w) for w,a in act.items()
                if w not in words and w.isalpha() and len(w)>3
                and not is_junk(w,field_of.get(w,"general"))),reverse=True)
    # diverse remote associates: one per field, max one world
    remote,seen=[],[]
    from collections import Counter
    field_count=Counter()
    for a,w in lit:
        f=field_of.get(w,"general")
        if field_count[f]>=2: continue
        field_count[f]+=1; seen.append(f); remote.append((f,w,a))
        if len(remote)>=6: break
    if len(remote)<4:  # cold/diverse fill from grounded fields
        for n in graph["nodes"]:
            f=n.get("field","general")
            if f in seen or f in ("world","name"): continue
            if n["name"] not in words and n["name"].isalpha() and len(n["name"])>3:
                seen.append(f); remote.append((f,n["name"],0.0))
            if len(remote)>=5: break
    rels=_timed(lambda: store.relations_for(words+[w for f,w,a in remote],10),3,[]) or []
    rel_by_word={}
    for r in rels:
        rel_by_word.setdefault(r["a"],[]).append(r)
        rel_by_word.setdefault(r["b"],[]).append(r)
    # 3) generate candidates, then evaluate structurally
    cand_objs=[]
    max_act=max([a for f,w,a in remote]+[1.0])
    for f,w,a in remote[:5]:
        mem=_timed(lambda w=w: mind.recall(w),3,None)
        grounded=bool(isinstance(mem,dict) and mem.get("remembered"))
        my_rels=rel_by_word.get(w,[])
        rel_txt=""
        if my_rels:
            r=my_rels[0]
            rel_txt=f" Relation: {r['a']} --{r['rel']}--> {r['b']}."
        if grounded:
            text=(f"Memory lit up by '{w}' ({f}): "
                  f"{str(mem['remembered'])[:200]} — what structure "
                  f"from this fits '{task}'?{rel_txt}")
        else:
            text=(f"'{w}' ({f}) is semantically close to your task "
                  f"words in memory. How could '{w}' change "
                  f"'{task}'?{rel_txt}")
        coherence=round(min(1.0,a/max_act),3) if a else 0.25
        groundedness=0.9 if grounded else (0.55 if my_rels else 0.3)
        novelty=round(min(1.0,0.35+0.12*len(seen)
                          +(0.25 if f not in ("general","world") else 0)),3)
        value=round(min(1.0,0.4+0.3*coherence+0.2*groundedness),3)
        score=round(.35*coherence+.25*groundedness+.2*novelty+.2*value,3)
        links=[[tw,w] for tw in words[:3]]
        cand_objs.append({"text":text,"word":w,"field":f,
            "coherence":coherence,"groundedness":groundedness,
            "novelty":novelty,"value":value,"score":score,
            "relations":[{k:r[k] for k in ("a","rel","b")} for r in my_rels[:3]],
            "provenance_words":words+[w],"provenance_links":links})
    cand_objs.append({"text":f"Invert: what would guarantee failure at "
        f"'{task}'? Do the opposite of each cause.","word":"invert",
        "field":"mind","coherence":0.5,"groundedness":0.4,"novelty":0.7,
        "value":0.6,"score":0.54,"relations":[],
        "provenance_words":words,"provenance_links":[]})
    cand_objs.sort(key=lambda c:-c["score"])
    candidates=[c["text"] for c in cand_objs]
    feelings=""
    try: feelings=mind.feelings.express()
    except Exception: pass
    best=cand_objs[0] if cand_objs else None
    provenance_id=None
    if best:
        try:
            provenance_id=store.save_provenance(
                agent,task,best["text"],best["provenance_words"],
                best["provenance_links"],best["relations"])
        except Exception:
            pass
    result={
        "agent":agent,"task":task,"status":"done",
        "activated":[w for a,w in lit[:10]],
        "remote_associates":[f"{f}: {w}" for f,w,a in remote],
        "relations":[{k:r[k] for k in ("a","rel","b","weight")} for r in rels[:6]],
        "new_idea":candidates[0] if candidates else task,
        "candidates":candidates,
        "candidate_scores":[{k:c[k] for k in
            ("word","field","coherence","groundedness","novelty",
             "value","score","relations")} for c in cand_objs],
        "provenance_id":provenance_id,
        "feelings":feelings,
        "inner_state":{
            "activated_memory":[w for a,w in lit[:10]],
            "remote_associates":[f"{f}: {w}" for f,w,a in remote],
            "relations":[{k:r[k] for k in ("a","rel","b")} for r in rels[:6]],
            "feelings":feelings,
            "grounded_candidates":candidates,
            "candidate_scores":[{k:c[k] for k in
                ("word","coherence","groundedness","novelty","value","score")}
                for c in cand_objs],
        },
        "language_sense_task":(
            "This mind thinks in English only. You (the agent/body) are its language sense: translate the user's task to English before sending it here, and translate your final answer back to the user's language. "
            "The mind gives you its inner state above: lit memories, "
            "distant associates, relations, feelings. Do NOT ignore it and do "
            "NOT answer from your habits alone. Generate 10 ideas "
            "that genuinely use at least one remote associate or "
            "grounded memory, then evaluate each for novelty and "
            "usefulness, pick the best, and build the final answer "
            "on it. Report back with provenance_id so the mind's links "
            "learn."),
        "plan":["Start from the lit memory, not the obvious route.",
                "Act in small steps.",
                "Report result to /agent/report with provenance_id so "
                "the exact links that worked grow stronger."],
    }
    if gateway:
        gateway.log(agent,"task-done","mind->agent",question=task,
                    answer=result["new_idea"],
                    meta={"remote":result["remote_associates"],
                          "feelings":feelings,
                          "provenance_id":provenance_id})
    return result
