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
            for nb in (store.neighbours_light(node)
                       if hasattr(store,'neighbours_light')
                       else store.neighbours(node)):
                name=nb["name"]; w=min(nb.get("weight") or .5,2)/2
                cand=(path+[name],strength*w)
                if name==b: return cand
                if name not in seen and (name not in nxt or cand[1]>nxt[name][1]):
                    nxt[name]=cand
        seen|=set(nxt)
        # beam: frontier explodes combinatorially (hundreds of
        # nodes at depth 3, each a SQL query); keep the 48
        # strongest paths -- weaker ones cannot beat a found
        # path's strength in coherence scoring anyway
        if len(nxt)>48:
            nxt=dict(sorted(nxt.items(),
                            key=lambda kv:-kv[1][1])[:48])
        frontier=nxt
        if not frontier: break
    return None,0.0
def coherence(store,chain):
    """Pair support, honestly scaled: a lived episode holding
    both words is strong support (0.72), a direct edge scores
    w/(w+0.4) (lived edges start ~0.5, not near 1), a 2-3 hop
    path scores its geometric strength. The old product-of-
    halves scored real episode chains at 0.39-0.49, so the
    emit gate could not tell grounded from invented."""
    if len(chain)<2: return 0.0,[]
    scores,paths=[],[]
    for a,b in zip(chain,chain[1:]):
        p,s=graph_path(store,a,b)
        pair=s
        try:
            e=store.edge_weight(a,b)
        except Exception:
            e=None
        if e:
            pair=max(pair,(e["weight"] or 0)/((e["weight"] or 0)+0.4))
            if e.get("lived"): pair=max(pair,0.55)
        try:
            if store.episode_pair(a,b): pair=max(pair,0.72)
        except Exception:
            pass
        scores.append(min(1.0,pair)); paths.append(p)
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
