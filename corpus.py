"""Book knowledge: preload a real corpus into the mind, additively.

The owner asked for knowledge up front (coding / cybersecurity /
business / people / real life) instead of learning every word from
zero. corpus_build.py builds corpus.json.gz from ConceptNet 5.7
(CC BY-SA 4.0) and Princeton WordNet 3.0 (permissive licence,
notice in the artifact). This module ingests it once per version:

  * additive only -- lived nodes keep their field, visits, novelty
    and mood/episodes are never touched;
  * corpus nodes carry source='conceptnet'/'wordnet' so book
    knowledge is never passed off as lived experience;
  * support is raised to at least 2 (two independent sources saw
    the word), which is what is_grounded() asks of idea material;
  * corpus edges are lived=0, so dream consolidation neither
    downscales nor prunes them; a lived reinforcement promotes a
    link to lived (store.link).
"""
import gzip, json, os, time

ARTIFACT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "corpus.json.gz")

def ingest(store, path=ARTIFACT):
    """Ingest if the artifact is newer than what the DB holds.
    Returns a counts dict, or None when already ingested/absent."""
    if not os.path.exists(path):
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        art = json.load(f)
    version = int(art.get("version", 0))
    try:
        have = int(store.get_state("corpus_version", 0) or 0)
    except Exception:
        have = 0
    if have >= version:
        return None
    nodes, edges, rels = art["nodes"], art["edges"], art["relations"]
    names = [n[0] for n in nodes]
    # function words are grammar, never book concepts either
    from predict import STOP
    keep = {i for i, n in enumerate(names) if n not in STOP}
    nodes = [n for i, n in enumerate(nodes) if i in keep]
    edges = [e for e in edges if e[0] in keep and e[1] in keep]
    rels = [r for r in rels if r[0] in keep and r[2] in keep]
    db = store.db
    with store.lock:
        db.execute("BEGIN")
        try:
            db.executemany(
                "INSERT INTO nodes(name,field,novelty,visits,created,"
                "support,source) VALUES(?,?,0.25,0,0,2,?) "
                "ON CONFLICT(name) DO UPDATE SET "
                "support=MAX(support,2), "
                # a corpus-guessed field yields to a newer corpus
                # version while the word is barely lived (v2
                # relabels cyber/business neighbourhoods); a
                # lived field is never overwritten
                "field=CASE WHEN excluded.field NOT IN "
                "('general','education') AND "
                "(field IN ('general','education') OR "
                "(source IN ('conceptnet','wordnet') "
                "AND lived_support<2)) "
                "THEN excluded.field ELSE field END",
                [(n[0], n[1], n[2]) for n in nodes])
            rows = []
            for a, b, w in edges:
                rows.append((names[a], names[b], w))
                rows.append((names[b], names[a], w))
            db.executemany(
                "INSERT INTO edges(a,b,weight,lived) VALUES(?,?,?,0) "
                "ON CONFLICT(a,b) DO UPDATE SET "
                "weight=MAX(weight,excluded.weight)", rows)
            db.executemany(
                "INSERT INTO relations(a,rel,b,weight,evidence) "
                "VALUES(?,?,?,?,?) ON CONFLICT(a,rel,b) DO UPDATE SET "
                "weight=MAX(weight,excluded.weight)",
                [(names[a], r, names[b], w, f"{s}:{r}")
                 for a, r, b, w, s in rels])
            db.commit()
        except Exception:
            db.rollback()
            raise
    # book relations just changed: drop the analogy pool cache
    if hasattr(store, "_analogy_cache"):
        store._analogy_cache = {}
    if hasattr(store, "_seen_norm_cache"):
        store._seen_norm_cache = {}
    # the book itself changed: ingestion-gate lexicon caches
    # rebuild on next use instead of recognising the old book
    try:
        from meaning import invalidate_lexicon_cache
        invalidate_lexicon_cache()
    except Exception:
        pass
    store.set_state("corpus_version", version)
    store.set_state("corpus_ingested_at", time.time())
    from collections import Counter
    counts = {"version": version, "nodes": len(nodes),
              "edges": len(edges), "relations": len(rels),
              "field_counts": dict(Counter(n[1] for n in nodes)),
              "sources": art.get("sources", [])}
    store.set_state("corpus_counts", json.dumps(counts))
    print(f"[corpus] book knowledge ingested: {counts['nodes']} "
          f"concepts, {counts['edges']} links, "
          f"{counts['relations']} typed relations")
    return counts
