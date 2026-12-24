"""Structural common sense: coherence from real graph paths and
episode support. No hardcoded cause/impossible dictionaries.
sanity() remains an output red-flag filter only."""
import re
RED=[r"\botp\b.{0,20}\b(share|bata|send)",r"guaranteed.{0,15}(earning|income|profit)",
     r"free money",r"password.{0,15}(share|send|bata)"]
def sanity(text):
    t=(text or "").lower()
    return [p for p in RED if re.search(p,t)]
def graph_path(store,a,b,max_depth=3):
    """Weighted BFS path a->...->b; returns (path, strength)."""
    if a==b: return [a],1.0
    frontier={a:([a],1.0)}; seen={a}
    for _ in range(max_depth):
        nxt={}
        for node,(path,strength) in frontier.items():
            for nb in store.neighbours(node):
                name=nb["name"]; w=min(nb.get("weight",.5),2)/2
                cand=(path+[name],strength*w)
                if name==b: return cand
                if name not in seen and (name not in nxt or cand[1]>nxt[name][1]):
                    nxt[name]=cand
        seen|=set(nxt); frontier=nxt
        if not frontier: break
    return None,0.0
def coherence(store,chain):
    if len(chain)<2: return 0.0,[]
    scores,paths=[],[]
    for a,b in zip(chain,chain[1:]):
        p,s=graph_path(store,a,b)
        scores.append(s); paths.append(p)
    return round(sum(scores)/len(scores),3),paths
def groundedness(store,words):
    hits=0
    for w in words:
        if store.recall(w,limit=1): hits+=1
    return round(hits/max(1,len(words)),3)
def feasibility(store,words):
    """Pieces co-occur in grounded episodes -> feasible."""
    g=groundedness(store,words)
    label="buildable" if g>=.5 else "possible but careful" if g>0 else "dream only"
    return {"label":label,"groundedness":g}
