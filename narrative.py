"""Narrative identity: the evolving life story (v2).

McAdams & McLean (2013): identity is an internalised, evolving
life story integrating the reconstructed past and imagined future,
giving unity and purpose. It is built, not recorded: from selected
self-defining scenes (high points, low points, turning points --
Singer), linked by autobiographical reasoning (Habermas & Bluck
2000) into temporal, causal-motivational and thematic coherence.
Two sequence shapes recur: redemption (a bad scene turns good
through what it taught) and contamination (a good scene is spoiled
by what followed). Agency (acting, mastering) and communion
(belonging, caring) are the motives researchers code in the story.

JagMind builds its story only from what it has lived: episodes it
actually saw, the felt tone recorded when each was lived, people
who were there, and its own thoughts. No scene, theme or link is
seeded or templated -- themes are words that recur across its own
scenes, causal links are shared material between scenes in time
order, and every rebuild is versioned so the story visibly evolves
(scenes enter, scenes drop out) instead of being rewritten silently.
"""
import json, math, sqlite3, threading, time
from collections import Counter


class NarrativeIdentity:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS episode_tone(
              episode_id INTEGER PRIMARY KEY, ts REAL,
              joy REAL, calm REAL, affection REAL, energy REAL);
            CREATE TABLE IF NOT EXISTS life_story(
              version INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              scenes TEXT, themes TEXT, links TEXT, metrics TEXT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    # ---------- felt tone, recorded as life is lived ----------
    def record_tone(self, episode_id, mood):
        if not episode_id:
            return
        with self.lock, self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO episode_tone VALUES(?,?,?,?,?,?)",
                (episode_id, time.time(), mood.get("joy", 0.5),
                 mood.get("calm", 0.5), mood.get("affection", 0.5),
                 mood.get("energy", 0.5)))

    def _tones(self):
        with self._db() as db:
            return {r["episode_id"]: dict(r) for r in
                    db.execute("SELECT * FROM episode_tone")}

    # ---------- scene selection: self-defining, not everything ----------
    def _scenes(self, store):
        episodes = list(reversed(store.recent_episodes(limit=400)))
        if not episodes:
            return []
        tones = self._tones()
        # How central is each word in the whole lived history?
        freq = Counter(w for e in episodes for w in set(e["words"]))
        thought_kinds = Counter()
        own_words = Counter()
        for t in store.recent_thoughts(400):
            thought_kinds[t["kind"]] += 1
            if t["kind"] in ("own", "wander", "imagine", "explore",
                             "dream", "incubate"):
                own_words.update(set(t["chain"]))
        scenes = []
        for e in episodes:
            words = list(dict.fromkeys(e["words"]))
            if not words:
                continue
            centrality = sum(math.log1p(freq[w]) for w in words) / len(words)
            tone = tones.get(e["id"])
            # Felt intensity: how far from neutral the moment was lived.
            intensity = (abs(tone["joy"] - 0.5) + abs(tone["calm"] - 0.5)
                         if tone else 0.0)
            social = 0.35 if e.get("person") else 0.0
            self_made = (sum(1 for w in words if own_words[w]) / len(words))
            salience = centrality + 1.6 * intensity + social + 0.5 * self_made
            scenes.append({
                "episode_id": e["id"], "ts": e["ts"], "source": e["source"],
                "person": e.get("person"), "text": e["text"][:200],
                "words": words[:12], "salience": round(salience, 3),
                "tone": (round((tone["joy"] + tone["calm"]) / 2, 3)
                         if tone else None),
                "affection_tone": (round(tone["affection"], 3)
                                   if tone else None),
                "self_made": round(self_made, 3),
            })
        # Keep the most self-defining scenes, then restore time order:
        # a life story selects, but it still runs forwards.
        keep = max(3, min(12, len(scenes) // 2 + 2))
        chosen = sorted(scenes, key=lambda s: -s["salience"])[:keep]
        chosen.sort(key=lambda s: s["ts"])
        # Nuclear-scene roles from lived tone, relative to own history.
        toned = [s["tone"] for s in chosen if s["tone"] is not None]
        if toned:
            hi, lo = max(toned), min(toned)
            for s in chosen:
                if s["tone"] is None:
                    s["role"] = "scene"
                elif s["tone"] == hi and hi - lo > 0.08:
                    s["role"] = "high_point"
                elif s["tone"] == lo and hi - lo > 0.08:
                    s["role"] = "low_point"
                else:
                    s["role"] = "scene"
        else:
            for s in chosen:
                s["role"] = "scene"
        return chosen

    # ---------- autobiographical reasoning: links + coherence ----------
    def build(self, store):
        """Rebuild the life story from lived episodes; version it."""
        with self.lock:
            scenes = self._scenes(store)
            # Thematic coherence: what recurs across scenes is who
            # this mind keeps being, whatever the episode.
            theme_count = Counter(w for s in scenes for w in set(s["words"]))
            themes = [{"word": w, "scenes": n}
                      for w, n in theme_count.most_common(8) if n >= 2]
            # Causal-motivational links between consecutive scenes:
            # shared material carried forward, and tone movement.
            links, redemption, contamination = [], 0, 0
            for a, b in zip(scenes, scenes[1:]):
                shared = sorted(set(a["words"]) & set(b["words"]))
                kind = None
                if a["tone"] is not None and b["tone"] is not None:
                    if a["tone"] < 0.45 and b["tone"] > a["tone"] + 0.12:
                        kind, redemption = "redemption", redemption + 1
                    elif a["tone"] > 0.55 and b["tone"] < a["tone"] - 0.12:
                        kind, contamination = "contamination", contamination + 1
                if shared or kind:
                    # Stability: a theme survives the turn. Change:
                    # the turn itself, with little carried over.
                    argument = ("stability" if len(shared) >= 2 else
                                "change" if kind else "continuity")
                    links.append({"from": a["episode_id"],
                                  "to": b["episode_id"],
                                  "shared": shared[:6],
                                  "sequence": kind, "argument": argument})
                    if kind:
                        b["role"] = "turning_point"
            n = max(1, len(scenes))
            metrics = {
                "scenes": len(scenes),
                "temporal_coherence": 1.0 if scenes else 0.0,
                "thematic_coherence": round(
                    sum(t["scenes"] for t in themes) /
                    max(1, sum(len(set(s["words"])) for s in scenes)), 3),
                "causal_coherence": round(len(links) / max(1, n - 1), 3)
                if n > 1 else 0.0,
                "redemption_sequences": redemption,
                "contamination_sequences": contamination,
                # Agency: scenes the mind itself generated material for.
                # Communion: scenes lived with a person, weighted by
                # the affection felt in them. Both from lived data.
                "agency": round(sum(s["self_made"] for s in scenes) / n, 3),
                "communion": round(sum(
                    (s["affection_tone"] or 0.5) for s in scenes
                    if s["person"]) / n, 3),
            }
            # Imagined future: the open questions the story is
            # currently pointed at -- purpose, not just past.
            future = store.get_state("open_questions", [])[-4:]
            prev = self._latest()
            prev_ids = ({s["episode_id"] for s in prev["scenes"]}
                        if prev else set())
            now_ids = {s["episode_id"] for s in scenes}
            evolution = {"entered": sorted(now_ids - prev_ids),
                         "dropped": sorted(prev_ids - now_ids)}
            with self._db() as db:
                cur = db.execute(
                    "INSERT INTO life_story(ts,scenes,themes,links,metrics) "
                    "VALUES(?,?,?,?,?)",
                    (time.time(), json.dumps(scenes), json.dumps(themes),
                     json.dumps(links), json.dumps(metrics)))
                version = cur.lastrowid
            return {"version": version, "scenes": scenes,
                    "themes": themes, "links": links, "metrics": metrics,
                    "imagined_future": future, "evolution": evolution}

    def _latest(self):
        with self._db() as db:
            r = db.execute("SELECT * FROM life_story ORDER BY version "
                           "DESC LIMIT 1").fetchone()
        if not r:
            return None
        return {"version": r["version"], "ts": r["ts"],
                "scenes": json.loads(r["scenes"]),
                "themes": json.loads(r["themes"]),
                "links": json.loads(r["links"]),
                "metrics": json.loads(r["metrics"])}

    def stats(self):
        latest = self._latest()
        if not latest:
            return {"version": 0, "scenes": 0,
                    "note": "no life story built yet"}
        return {"version": latest["version"],
                "themes": [t["word"] for t in latest["themes"]],
                **latest["metrics"]}
