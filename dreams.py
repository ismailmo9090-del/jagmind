"""Dreams (round 30).

Continuity: dreams enact enduring concerns (Domhoff). REM may
separate memory content from emotional charge (Walker overnight
therapy). NEXTUP: sleep explores weak associations. Anchor chosen
by charge/concern, not recency; charge depotentiates while memory
strength grows; dream stored is_real=0, never an episode.
"""
import json, math, sqlite3, threading, time

class Dreamer:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS episode_affect(
              episode_id INTEGER PRIMARY KEY, charge REAL DEFAULT 0,
              memory_strength REAL DEFAULT 0.5, rehearsals INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dream_scenes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              anchor_episode INTEGER, members TEXT, charge_before REAL,
              charge_after REAL, is_real INTEGER DEFAULT 0);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def tag_episode(self, episode_id, valence, arousal, surprise=0.0):
        charge = round(min(1.0, abs(valence) * 0.6 + arousal * 0.4
                           + surprise * 0.2), 3)
        with self.lock, self._db() as db:
            db.execute("INSERT INTO episode_affect(episode_id,charge) VALUES(?,?) "
                       "ON CONFLICT(episode_id) DO UPDATE SET charge=excluded.charge",
                       (episode_id, charge))
        return charge

    def dream(self, store, scenes, predictor, reserve=0.8):
        eps = store.recent_episodes(80)
        if not eps:
            return {"kind": "dream", "summary": "No episodes to dream from yet."}
        with self._db() as db:
            charges = {r["episode_id"]: r for r in
                       db.execute("SELECT * FROM episode_affect")}
        def score(e):
            c = charges.get(e["id"])
            charge = c["charge"] if c else 0.2
            rehearsals = c["rehearsals"] if c else 0
            age_days = max(0.0, (time.time() - e["ts"]) / 86400)
            return 2 * charge + 0.5 * math.exp(-age_days / 7) - 0.3 * rehearsals
        anchor = max(eps, key=score)
        words = anchor["words"] if isinstance(anchor["words"], list) else []
        scene = scenes.construct(store, predictor, words[:3] or ["world"],
                                 temporal_distance=0.5)
        c = charges.get(anchor["id"])
        charge_before = c["charge"] if c else 0.2
        coherence = scene.get("coherence", 0.3)
        # depotentiation: charge falls, memory strength rises
        charge_after = round(charge_before * math.exp(
            -0.8 * max(0.25, coherence) * reserve), 3)
        with self.lock, self._db() as db:
            db.execute("INSERT INTO episode_affect(episode_id,charge,"
                       "memory_strength,rehearsals) VALUES(?,?,0.7,1) "
                       "ON CONFLICT(episode_id) DO UPDATE SET charge=?, "
                       "memory_strength=MIN(1,memory_strength+0.15), "
                       "rehearsals=rehearsals+1",
                       (anchor["id"], charge_after, charge_after))
            db.execute("INSERT INTO dream_scenes(ts,anchor_episode,members,"
                       "charge_before,charge_after) VALUES(?,?,?,?,?)",
                       (time.time(), anchor["id"],
                        json.dumps(scene.get("members", [])),
                        charge_before, charge_after))
        return {"kind": "dream", "anchor_episode": anchor["id"],
                "anchor_text": anchor["text"][:100],
                "charge_before": charge_before, "charge_after": charge_after,
                "scene": scene, "is_real": 0,
                "summary": f"Dreamt around a charged memory; emotional charge "
                           f"{charge_before} -> {charge_after}, content kept."}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM dream_scenes").fetchone()[0]
        return {"dreams": n}
