"""Benchmark: 6 metrics over N ticks + first100 vs last100."""
import os, sys, tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
def run(ticks=500,db=None):
    from store import Store
    from mind import Mind
    path=db or tempfile.mktemp(suffix=".db")
    mind=Mind(Store(path))
    samples=["rain helps crops grow because water reaches fields",
             "students learn by asking questions like curious children",
             "trust grows when people keep promises so friends feel safe",
             "sleep helps memory consolidate because rest repairs the mind",
             "markets move when supply changes but demand stays steady",
             "music calms people after work like rest for the body",
             "friends talk and care for people instead of staying alone",
             "curiosity makes questions grow therefore learning deepens",
             "customers like warm tea in a small shop near home",
             "farmers save water because careful irrigation helps crops"]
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
      **_meaning_metrics(mind),
      "phase_sample":mind.phase_log[-1] if mind.phase_log else None}
    return out
def _meaning_metrics(mind):
    from task_engine import think_task_fast
    from meaning import is_junk, is_name_only, is_concept
    mind.store.rebuild_embeddings()
    pairs=[("rain","water"),("students","questions"),("trust","people"),
           ("sleep","memory"),("music","calms"),("curiosity","questions"),
           ("customers","tea"),("farmers","water")]
    hits=0
    for a,expected in pairs:
        top=[n["name"] for n in mind.store.semantic_neighbours(a,5)]
        if expected in top: hits+=1
    tasks=["how can a small tea shop get more customers",
           "how to stop water waste in farming",
           "empty shop earning with little effort budget 500 no rent",
           "student is scared of exams, how to help"]
    junk=0; total=0; examples={}; assoc_counts=[]; substance=[]
    for t in tasks:
        r=think_task_fast(mind,"bench",t)
        inner=r["inner_state"]
        examples[t]=[a["word"] for a in inner["associations"]]
        assoc_counts.append(len(inner["associations"]))
        for s in inner["idea_skeletons"]:
            substance.append(1 if all(s.get(k) for k in
                ("mechanism","why_it_works","first_step","risk",
                 "core_concept","who_it_serves")) else 0)
        for a in inner["associations"]:
            total+=1
            if is_junk(a["word"],a["field"]) \
                    or is_name_only(a["word"]) \
                    or not is_concept(a["word"]) or a["word"] in (
                    "ukraine","christmas","travel","european"):
                junk+=1
    eps=max(1,mind.store.episode_count())
    return {"semantic_recall_at_5":round(hits/len(pairs),3),
      "relation_coverage":round(min(1.0,mind.store.relation_count()/eps),3),
      "relations":mind.store.relation_count(),
      "junk_associate_rate":round(junk/max(1,total),3),
      "skeleton_substance":round(sum(substance)/max(1,len(substance)),3),
      "association_count_mean":round(sum(assoc_counts)/max(1,len(assoc_counts)),2),
      "example_associates":examples}
if __name__=="__main__":
    import json; print(json.dumps(run(int(sys.argv[1]) if len(sys.argv)>1 else 500),indent=2))
