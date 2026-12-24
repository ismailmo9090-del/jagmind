"""Episodic scenes + constructive simulation (round 7).

Remembering and imagining the future are one system (Tulving;
Schacter & Addis): the hippocampus constructs a spatially/contextually
coherent scene and binds fragments into it (Hassabis & Maguire).
Details are stored extractable precisely so they can recombine into
events that never happened. JagMind: fragments come only from lived
episodes, one anchor context enforces coherence, members recombine
across episodes, provenance is kept and is_real=0 forever -- a
simulation can grow plausible, never become a memory.
"""
import json, sqlite3, threading, time

class SceneBuilder:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS scenes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, cue TEXT,
              anchor_episode INTEGER, members TEXT, coherence REAL,
              vividness REAL, plausibility REAL, affect_forecast REAL,
              temporal_distance REAL, is_real INTEGER DEFAULT 0,
              rehearsals INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _fragments(self, store):
        eps = store.recent_episodes(120)
        frags = []
        for e in eps:
            words = json.loads(e["words"]) if isinstance(e["words"], str) else (e["words"] or [])
            if words:
                frags.append({"episode_id": e["id"], "source": e["source"],
                              "person": e["person"], "text": e["text"],
                              "words": words, "ts": e["ts"]})
        return frags

    def construct(self, store, predictor, cue_words, valence=0.0,
                  temporal_distance=0.3, bind=True):
        frags = self._fragments(store)
        if not frags:
            return {"kind": "scene", "scene": None,
                    "thought": "No lived episodes yet, so no scene can form. "
                               "A mind with no past honestly imagines sparsely."}
        cue = set(cue_words)
        def relevance(f):
            return len(cue & set(f["words"])) / max(1, len(cue))
        # anchor: one context scaffold, highest cue fit
        anchor = max(frags, key=lambda f: relevance(f) + 0.01 * len(f["words"]))
        members = [anchor]
        used_eps = {anchor["episode_id"]}
        candidates = [f for f in frags if f["episode_id"] not in used_eps]
        def score(f):
            rel = relevance(f)
            shared = len(set(f["words"]) & set(anchor["words"])) / max(1, len(f["words"]))
            novelty = 0.25  # different episode: recombination bonus
            conflict = 0.0
            if bind:
                if f["person"] and anchor["person"] and f["person"] != anchor["person"]:
                    conflict += 0.15
                if f["source"] != anchor["source"]:
                    conflict += 0.05
            return rel + shared * 0.6 + novelty - conflict
        for f in sorted(candidates, key=score, reverse=True):
            if len(members) >= 4:  # working-memory limit
                break
            if bind and score(f) < 0.18:
                continue
            members.append(f); used_eps.add(f["episode_id"])
        # coherence: pairwise word/context compatibility
        pairs, tot = 0, 0.0
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                tot += len(set(a["words"]) & set(b["words"])) / max(1, min(len(a["words"]), len(b["words"])))
                tot += 0.3 if a["source"] == b["source"] else 0.0
                tot += 0.3 if a["person"] and a["person"] == b["person"] else 0.0
                pairs += 1
        coherence = round(min(1.0, tot / pairs), 3) if pairs else 0.5
        detail = len(set(w for m in members for w in m["words"]))
        vividness = round(min(1.0, detail / 24.0) * (1 - 0.55 * temporal_distance), 3)
        joined = " ".join(m["text"] for m in members)
        try:
            plausibility = round(1 - predictor.surprise(joined)[0], 3)
        except Exception:
            plausibility = 0.5
        affect = round(valence * (1 - 0.4 * temporal_distance), 3)
        member_view = [{"episode_id": m["episode_id"], "source": m["source"],
                        "person": m["person"], "span": m["text"][:140],
                        "role": "anchor" if m is anchor else "recombined"}
                       for m in members]
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO scenes(ts,cue,anchor_episode,members,coherence,"
                "vividness,plausibility,affect_forecast,temporal_distance) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (time.time(), " ".join(cue_words), anchor["episode_id"],
                 json.dumps(member_view), coherence, vividness, plausibility,
                 affect, temporal_distance))
            scene_id = cur.lastrowid
        thought = ("Imagined scene (not a memory): anchored in "
                   f"'{anchor['text'][:80]}', recombining "
                   f"{len(members)} fragments from {len(used_eps)} lived "
                   f"episodes; coherence {coherence}, vividness {vividness}.")
        return {"kind": "scene", "thought": thought, "scene_id": scene_id,
                "is_real": 0, "anchor_episode": anchor["episode_id"],
                "members": member_view, "episodes_used": sorted(used_eps),
                "coherence": coherence, "vividness": vividness,
                "plausibility": plausibility, "affect_forecast": affect}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM scenes").fetchone()[0]
            r = db.execute("SELECT AVG(coherence),AVG(vividness) FROM scenes").fetchone()
        return {"scenes_imagined": n,
                "avg_coherence": round(r[0] or 0, 3),
                "avg_vividness": round(r[1] or 0, 3)}
