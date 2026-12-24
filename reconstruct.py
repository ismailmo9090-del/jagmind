"""Reconstructive recall + reconsolidation (v2).

Human remembering is not playback (Bartlett 1932; Loftus;
Nader et al. 2000). What survives is gist plus fragments; recall
rebuilds the episode through the rememberer's current schema:
weak, unfamiliar detail is levelled away, schema-central detail
is sharpened, and gaps are filled by assimilation -- plausible
material that was never there. Retrieval also returns the trace
to a labile state (reconsolidation), so the rebuilt version is
what gets stored again, and confidence grows with repetition
even when fidelity does not.

JagMind keeps one deliberate deviation from the human design:
the original episode stays immutable, and every reconstruction
tags which parts are retained, dropped or inferred. The mind
drifts like a human, but it can always audit its own drift --
source honesty is a rule here, not an accident.
"""
import json, sqlite3, threading, time


class ReconstructiveMemory:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.execute("""
            CREATE TABLE IF NOT EXISTS reconstructions(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              episode_id INTEGER, ts REAL, version INTEGER,
              gist TEXT, inferred TEXT, dropped TEXT,
              fidelity REAL, confidence REAL, mood TEXT)""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def _schema_strength(self, store, word, episode_words):
        """How central is this word in the mind's current schema?

        Words the mind has since connected to much of its graph
        (and to the rest of this episode) survive reconstruction;
        isolated fragments level away. This is Bartlett's effort
        after meaning, measured on the live graph, not a preset.
        """
        node = store.node(word)
        if not node:
            return 0.0
        neighbours = store.neighbours(word)
        total = sum(n["weight"] for n in neighbours)
        inside = sum(n["weight"] for n in neighbours
                     if n["name"] in episode_words)
        familiarity = min(1.0, node["visits"] / 12.0)
        return total * 0.15 + inside * 0.6 + familiarity

    def reconstruct(self, store, predictor, episode, mood, cue=()):
        """Rebuild one episode through the current schema, then
        reconsolidate: the rebuilt gist is stored as a new version
        and its links strengthen, exactly as retrieval rewrites
        the trace it touches."""
        words = [w for w in dict.fromkeys(episode.get("words") or [])]
        if not words:
            return None
        word_set = set(words)
        cue = {c.lower() for c in cue}
        scored = sorted(
            ((self._schema_strength(store, w, word_set)
              + (2.0 if w in cue else 0.0), w) for w in words),
            reverse=True)
        # Levelling: the weakest tail drops, more of it the older
        # the episode; sharpening: the strongest fragments stay.
        age_days = max(0.0, (time.time() - episode["ts"]) / 86400.0)
        # Even fresh recall levels a little; age levels much more.
        keep_ratio = max(0.35, 0.92 - 0.12 * age_days ** 0.5)
        keep_n = max(1, int(len(words) * keep_ratio))
        gist = [w for _, w in scored[:keep_n]]
        dropped = [w for _, w in scored[keep_n:]]
        # Assimilation: what the predictor now expects around the
        # gist, that the original never contained, fills the gaps.
        inferred = []
        text_words = set((episode.get("text") or "").lower().split())
        for w in gist[:4]:
            for cand, prob in predictor.predict_next(w, 3):
                if cand not in word_set and cand not in text_words \
                        and prob >= 0.25 \
                        and cand not in inferred:
                    inferred.append(cand)
        inferred = inferred[:3]
        with self.lock, self._db() as db:
            version = db.execute(
                "SELECT COUNT(*) FROM reconstructions WHERE episode_id=?",
                (episode["id"],)).fetchone()[0] + 1
            fidelity = round(
                len(gist) / len(words) - 0.08 * len(inferred), 3)
            # Confidence tracks repetition, not accuracy: the
            # classic dissociation, kept visible instead of hidden.
            confidence = round(min(0.97, 0.45 + 0.13 * version), 3)
            db.execute(
                "INSERT INTO reconstructions(episode_id,ts,version,gist,"
                "inferred,dropped,fidelity,confidence,mood) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (episode["id"], time.time(), version, json.dumps(gist),
                 json.dumps(inferred), json.dumps(dropped),
                 max(0.0, fidelity), confidence, json.dumps(mood)))
        # Reconsolidation: retained gist co-activates and binds
        # tighter; inferred material binds weakly, so it can creep
        # into future reconstructions -- tagged here, every time.
        for x, y in zip(gist, gist[1:]):
            store.link(x, y, 0.12)
        for cand in inferred:
            if gist:
                store.link(gist[0], cand, 0.04)
        return {"episode_id": episode["id"], "version": version,
                "gist": gist, "inferred": inferred, "dropped": dropped,
                "fidelity": max(0.0, fidelity), "confidence": confidence,
                "note": "Rebuilt through the current schema, not played "
                        "back. Inferred parts were not in the original; "
                        "the original episode is unchanged and auditable."}

    def stats(self):
        with self._db() as db:
            n, avg_f, avg_c = db.execute(
                "SELECT COUNT(*), AVG(fidelity), AVG(confidence) "
                "FROM reconstructions").fetchone()
            latest = db.execute(
                "SELECT episode_id,version,gist,inferred,fidelity,"
                "confidence FROM reconstructions ORDER BY id DESC LIMIT 1"
            ).fetchone()
        out = {"reconstructions": n or 0,
               "avg_fidelity": round(avg_f, 3) if avg_f is not None else None,
               "avg_confidence": round(avg_c, 3) if avg_c is not None else None}
        if latest:
            out["latest"] = {"episode_id": latest[0], "version": latest[1],
                             "gist": json.loads(latest[2]),
                             "inferred": json.loads(latest[3]),
                             "fidelity": latest[4], "confidence": latest[5]}
        return out
