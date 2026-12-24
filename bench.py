"""Benchmark: 6 metrics over N ticks + first100 vs last100."""
import os, sys, tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
def run(ticks=500,db=None):
    from store import Store
    from mind import Mind
    path=db or tempfile.mktemp(suffix=".db")
    mind=Mind(Store(path))
    samples=["rain helps crops grow in fields","students learn by asking questions",
             "trust grows when people keep promises","sleep helps memory consolidate",
             "markets move when supply changes","music calms people after work",
             "friends talk and care for people","curiosity makes questions grow"]
    for s in samples: mind.observe(s,source="bench")
    acts={}; dreams=0
    for i in range(ticks):
        if i%10==0:
            mind.observe(samples[(i//10)%len(samples)]+f" variation{i}",source="bench")
        r=mind.tick(); acts[r["activity"]]=acts.get(r["activity"],0)+1
        if r.get("dream"): dreams+=1
    m=[x for x in mind.metrics if x["activity"]!="feedback"]
    def avg(rows,k): return round(sum(x.get(k,0) for x in rows)/max(1,len(rows)),3)
    needs={}
    for x in m: needs[x.get("need")]=needs.get(x.get("need"),0)+1
    out={"ticks":ticks,
      "mean_coherence":avg(m,"coherence"),
      "mean_groundedness":avg(m,"groundedness"),
      "novelty_rate":avg(m,"novelty"),
      "pct_thoughts_with_causal_content":round(100*avg(m,"causal"),1),
      "need_diversity":round(len([k for k in needs if k])/7,3),
      "needs_served":needs,
      "learning_rate":round(sum(x["surprise"]*(1+x["coherence"]) for x in m)/max(1,len(m)),3),
      "first100":{"coherence":avg(m[:100],"coherence"),"groundedness":avg(m[:100],"groundedness"),"novelty":avg(m[:100],"novelty")},
      "last100":{"coherence":avg(m[-100:],"coherence"),"groundedness":avg(m[-100:],"groundedness"),"novelty":avg(m[-100:],"novelty")},
      "activities":acts,"dreams":dreams,"counts":mind.store.counts(),
      "phase_sample":mind.phase_log[-1] if mind.phase_log else None}
    return out
if __name__=="__main__":
    import json; print(json.dumps(run(int(sys.argv[1]) if len(sys.argv)>1 else 500),indent=2))
