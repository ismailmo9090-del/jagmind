"""Benchmark: thought quality metrics over N ticks."""
import os, sys, tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
def run(ticks=200,db=None):
    from store import Store
    from mind import Mind
    path=db or tempfile.mktemp(suffix=".db")
    mind=Mind(Store(path))
    # lived experience through senses-like observation (generic text)
    samples=["rain helps crops grow in fields","students learn by asking questions",
             "trust grows when people keep promises","sleep helps memory consolidate",
             "markets move when supply changes","music calms people after work"]
    for s in samples: mind.observe(s,source="bench")
    acts={}
    for i in range(ticks):
        if i%10==0:
            mind.observe(samples[(i//10)%len(samples)]+f" variation{i}",source="bench")
        r=mind.tick(); acts[r["activity"]]=acts.get(r["activity"],0)+1
    m=mind.metrics
    def avg(k): return round(sum(x[k] for x in m)/max(1,len(m)),3)
    out={"ticks":ticks,"avg_coherence":avg("coherence"),
         "avg_groundedness":avg("groundedness"),
         "novelty_rate":avg("novelty"),
         "relational_pct":round(100*avg("relational"),1),
         "surprise_adjusted_learning":round(
             sum(x["surprise"]*(1+x["coherence"]) for x in m)/max(1,len(m)),3),
         "activities":acts,"counts":mind.store.counts()}
    return out
if __name__=="__main__":
    import json; print(json.dumps(run(int(sys.argv[1]) if len(sys.argv)>1 else 200),indent=2))
