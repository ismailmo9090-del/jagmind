"""Divergent candidates + convergent structural scoring.
Thoughts are relationships: connection, why (evidence), what follows."""
import random
from commonsense import coherence, groundedness, graph_path, sanity
class Generator:
    def __init__(self,store,rng=None):
        self.store=store; self.rng=rng or random.Random()
    def _walk(self,start,steps=4):
        chain=[start]; cur=start
        for _ in range(steps-1):
            nbs=[n for n in self.store.neighbours(cur) if n["name"] not in chain]
            if not nbs: break
            nbs.sort(key=lambda n:-n.get("weight",0))
            cur=self.rng.choice(nbs[:4])["name"]; chain.append(cur)
        return chain
    def candidates(self,seed_words,goal_words=(),n=5):
        seeds=[w for w in seed_words if self.store.node(w)]
        if not seeds:
            seeds=[r["name"] for r in self.store.random_nodes(limit=6)]
        out=[]
        for i in range(n):
            start=self.rng.choice(seeds) if seeds else "curiosity"
            if i==3:  # scene-build from an episode's words
                eps=self.store.recent_episodes(10)
                chain=[]
                for e in eps:
                    ws=[w for w in (e.get("words") or []) if self.store.node(w)]
                    if len(ws)>=3: chain=ws[:5]; break
                if not chain: chain=self._walk(start,4)
                kind="scene"
            elif i==4 and getattr(self,"incubation",None):
                chain=list(self.incubation); kind="incubation"
            elif i%3==2:  # blend: distant pair via path search
                others=self.store.random_nodes(limit=8)
                other=self.rng.choice(others)["name"] if others else start
                path,s=graph_path(self.store,start,other)
                chain=path or [start,other]
                kind="blend"
            else:
                chain=self._walk(start,self.rng.randint(3,5)); kind="wander"
            out.append({"kind":kind,"chain":chain})
        return out
    def evaluate(self,cand,goal_words=(),recent_chains=(),need=None):
        chain=cand["chain"]
        coh,paths=coherence(self.store,chain)
        ground=groundedness(self.store,chain)
        fields={ (self.store.node(w) or {}).get("field","general") for w in chain}
        recent={w for c in recent_chains for w in c}
        novelty=round(min(1,.5*len(fields)/max(1,len(chain))
                          +.5*(1-len(set(chain)&recent)/max(1,len(chain)))+.1),3)
        need_words={"seek":["curiosity","question","learn"],"safety":["safety","calm"],
          "play":["play","joy","imagine"],"care":["care","people","love"],
          "calm":["calm","rest","sleep"],"rage":["question","learn"],
          "grief":["remember","care","people"]}.get(need,[])
        goals=set(goal_words)|set(need_words)
        value=round(len(set(chain)&goals)/max(1,len(goals)),3) if goals else .3
        value=round(min(1,value+.25),3)
        score=round(.4*coh+.25*ground+.2*novelty+.15*value,3)
        return {**cand,"coherence":coh,"groundedness":ground,
                "novelty":novelty,"value":value,"score":score,"paths":paths}
    def thought(self,cand):
        chain=cand["chain"]
        a,b=chain[0],chain[-1]
        path,s=graph_path(self.store,a,b)
        ev=" -> ".join(path) if path else "no grounded path yet"
        eps=self.store.recall(a,limit=1)
        ep=f' Episode: "{eps[0]["text"][:120]}" ({eps[0]["source"]}).' if eps else ""
        text=(f"{a} connects to {b} through {ev}. "
              f"That path is the evidence (strength {round(s,2)}),{ep} "
              f"If {a} changes, {b} is likely to move with it, "
              f"so watching {b} tells me about {a}.")
        return {"text":text,"connection":[a,b],"evidence":ev,
                "coherence":cand["coherence"],"groundedness":cand["groundedness"],
                "novelty":cand["novelty"],"score":cand["score"],
                "chain":chain,"relational":True,"causal":True,"consequence":f"If {a} changes, {b} is likely to move with it.",
                "sanity_flags":sanity(text)}
