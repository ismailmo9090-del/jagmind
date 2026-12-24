"""Mindfulness / decentering / metacognitive awareness analogue.
felt_experience=False always; no clinical or sentience claim.

Decentering is three separable processes, reported as a vector, never
summed: meta-awareness (thought as process/event, not content),
disidentification, reduced reactivity. The core object is a per-thought
event tag: the same recurring thought at the same intensity couples
less to belief/action because it has been repeatedly noticed and seen
as an event. Tag learning is keyed to mechanism, not mode name: only
lived believability drop builds the tag, amplified by meta-awareness
and label precision; a mode that never drops believability (e.g.
suppression in lived data) never builds it. Acknowledged intensity is
invariant — decentering changes relation to content, never denies it.
Mode channel signatures (d_intensity, d_believability, d_expression,
d_meaning, rebound, spill) are zero-start learned EMAs: decenter /
suppress / distract / reappraise dissociate in data, not preset.
Focused attention vs open monitoring as continuous anchor_focus
training stability vs breadth/non-reactivity; detection latency skill
credited only to self-caught noticing. State decays toward trait, not
zero; trait conversion slow. Dose overload at high arousal accumulates
an adverse channel (meditation adverse effects are real); graded
practice decays it. Mode labels are caller-chosen operators; thought
content is never inspected.
"""
import json, math, sqlite3, threading, time

MODES = ("decenter", "suppress", "distract", "reappraise", "engage")
FEATS = ("bias", "intensity", "self_ref", "fusion", "arousal",
         "label_precision", "state_fast")
CHANNELS = ("d_intensity", "d_believability", "d_expression",
            "d_meaning", "rebound", "spill")

def _c(x):
    return max(0.0, min(1.0, float(x)))

def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))

class DecenteringMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS dec_state(id INT PRIMARY KEY
              CHECK(id=1), trait REAL DEFAULT 0, state_fast REAL DEFAULT 0,
              stability REAL DEFAULT 0, breadth REAL DEFAULT 0,
              meta_skill REAL DEFAULT 0, nonreact REAL DEFAULT 0,
              capacity REAL DEFAULT 0, adverse REAL DEFAULT 0,
              latency_ema REAL DEFAULT 0, latency_n INT DEFAULT 0,
              total_dose REAL DEFAULT 0, n_ep INT DEFAULT 0);
            INSERT OR IGNORE INTO dec_state(id) VALUES(1);
            CREATE TABLE IF NOT EXISTS dec_weights(mode TEXT, feat TEXT,
              w REAL DEFAULT 0, n INT DEFAULT 0, PRIMARY KEY(mode,feat));
            CREATE TABLE IF NOT EXISTS dec_channels(mode TEXT, channel TEXT,
              ema REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(mode,channel));
            CREATE TABLE IF NOT EXISTS dec_thoughts(thought_id TEXT
              PRIMARY KEY, tag REAL DEFAULT 0, seen INT DEFAULT 0,
              spill_ema REAL DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS dec_episodes(id INTEGER PRIMARY KEY
              AUTOINCREMENT, thought_id TEXT, mode TEXT, feats TEXT,
              intensity REAL, self_ref REAL, fusion REAL, meta REAL,
              label_precision REAL, latency REAL, self_caught INT,
              spill REAL, utility REAL);
            """)
            for m in MODES:
                for f in FEATS:
                    db.execute("INSERT OR IGNORE INTO dec_weights(mode,feat) "
                               "VALUES(?,?)", (m, f))
                for ch in CHANNELS:
                    db.execute("INSERT OR IGNORE INTO dec_channels(mode,"
                               "channel) VALUES(?,?)", (m, ch))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _state(self, db):
        return dict(db.execute("SELECT * FROM dec_state WHERE id=1").fetchone())

    def _save(self, db, s):
        cols = [k for k in s if k != "id"]
        db.execute("UPDATE dec_state SET " + ",".join(k + "=?" for k in cols)
                   + " WHERE id=1", [s[k] for k in cols])

    def observe(self, thought_id, intensity, self_ref, fusion,
                meta_awareness, label_precision=0.0, latency=None,
                self_caught=1, arousal=0.0):
        intensity, self_ref, fusion = _c(intensity), _c(self_ref), _c(fusion)
        meta = _c(meta_awareness)
        with self.lock, self._db() as db:
            s = self._state(db)
            db.execute("INSERT OR IGNORE INTO dec_thoughts(thought_id) "
                       "VALUES(?)", (str(thought_id),))
            t = db.execute("SELECT * FROM dec_thoughts WHERE thought_id=?",
                           (str(thought_id),)).fetchone()
            tag = t["tag"]
            disident = 1 - fusion * (1 - tag)
            believability = intensity * fusion * (1 - tag)
            spill = believability * self_ref * (1 - s["nonreact"])
            if latency is not None:
                n = s["latency_n"]
                s["latency_ema"] = s["latency_ema"] \
                    + (latency - s["latency_ema"]) / (n + 1)
                s["latency_n"] = n + 1
            if self_caught:
                s["meta_skill"] += (1 - s["meta_skill"]) * 0.05 \
                    * meta * _c(self_caught)
            s["state_fast"] += 0.2 * (meta - s["state_fast"])
            s["n_ep"] += 1
            feats = dict(bias=1.0, intensity=intensity, self_ref=self_ref,
                         fusion=fusion, arousal=_c(arousal),
                         label_precision=_c(label_precision),
                         state_fast=s["state_fast"])
            cur = db.execute(
                "INSERT INTO dec_episodes(thought_id,feats,intensity,"
                "self_ref,fusion,meta,label_precision,latency,self_caught,"
                "spill) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (str(thought_id), json.dumps(feats), intensity, self_ref,
                 fusion, meta, _c(label_precision), latency,
                 int(bool(self_caught)), spill))
            db.execute("UPDATE dec_thoughts SET seen=seen+1,spill_ema=?,"
                       "last_ts=? WHERE thought_id=?",
                       (t["spill_ema"] + 0.2 * (spill - t["spill_ema"]),
                        time.time(), str(thought_id)))
            self._save(db, s)
            return {"episode_id": cur.lastrowid,
                    "meta_awareness": round(meta, 4),
                    "disidentification": round(disident, 4),
                    "nonreactivity": round(s["nonreact"], 4),
                    "acknowledged": round(intensity, 4),
                    "believability": round(believability, 4),
                    "spill": round(spill, 4), "tag": round(tag, 4),
                    "predicted_latency": round(
                        s["latency_ema"] * math.exp(-s["meta_skill"]), 4)}

    def respond(self, intensity=0.5, self_ref=0.5, fusion=0.5, arousal=0.0,
                label_precision=0.0):
        with self._db() as db:
            s = self._state(db)
            x = dict(bias=1.0, intensity=_c(intensity),
                     self_ref=_c(self_ref), fusion=_c(fusion),
                     arousal=_c(arousal),
                     label_precision=_c(label_precision),
                     state_fast=s["state_fast"])
            scores, trained = {}, False
            for m in MODES:
                rows = db.execute("SELECT feat,w,n FROM dec_weights "
                                  "WHERE mode=?", (m,)).fetchall()
                scores[m] = sum(r["w"] * x[r["feat"]] for r in rows)
                if any(r["n"] > 0 for r in rows):
                    trained = True
            if not trained:
                return {"mode": None, "explore": True,
                        "scores": {k: round(v, 4) for k, v in scores.items()}}
            best = max(scores, key=scores.get)
            return {"mode": best, "explore": False,
                    "scores": {k: round(v, 4) for k, v in scores.items()}}

    def outcome(self, episode_id, mode, utility, d_intensity=0.0,
                d_believability=0.0, d_expression=0.0, d_meaning=0.0,
                rebound=0.0, spill_after=None):
        assert mode in MODES
        with self.lock, self._db() as db:
            ep = db.execute("SELECT * FROM dec_episodes WHERE id=?",
                            (episode_id,)).fetchone()
            if ep is None:
                return None
            x = json.loads(ep["feats"])
            deltas = dict(d_intensity=d_intensity,
                          d_believability=d_believability,
                          d_expression=d_expression, d_meaning=d_meaning,
                          rebound=rebound,
                          spill=(spill_after - ep["spill"])
                          if spill_after is not None else 0.0)
            for ch, d in deltas.items():
                r = db.execute("SELECT ema,n FROM dec_channels WHERE "
                               "mode=? AND channel=?", (mode, ch)).fetchone()
                db.execute("UPDATE dec_channels SET ema=?,n=n+1 WHERE "
                           "mode=? AND channel=?",
                           (r["ema"] + (d - r["ema"]) / (r["n"] + 1),
                            mode, ch))
            rows = db.execute("SELECT feat,w FROM dec_weights WHERE mode=?",
                              (mode,)).fetchall()
            score = sum(r["w"] * x[r["feat"]] for r in rows)
            err = utility - _sig(score)
            for r in rows:
                db.execute("UPDATE dec_weights SET w=w+?,n=n+1 WHERE "
                           "mode=? AND feat=?",
                           (0.2 * err * x[r["feat"]], mode, r["feat"]))
            # tag learning keyed to believability drop, not mode name
            drop = max(0.0, -d_believability)
            t = db.execute("SELECT tag FROM dec_thoughts WHERE thought_id=?",
                           (ep["thought_id"],)).fetchone()
            tag = t["tag"] + (1 - t["tag"]) * 0.3 * drop \
                * (ep["meta"] + ep["label_precision"]) / 2
            db.execute("UPDATE dec_thoughts SET tag=? WHERE thought_id=?",
                       (min(1.0, tag), ep["thought_id"]))
            s = self._state(db)
            if spill_after is not None:
                s["nonreact"] += (1 - s["nonreact"]) * 0.1 \
                    * max(0.0, ep["spill"] - spill_after) * ep["meta"]
                s["nonreact"] = min(1.0, s["nonreact"])
            self._save(db, s)
            db.execute("UPDATE dec_episodes SET mode=?,utility=? WHERE id=?",
                       (mode, utility, episode_id))
            return {"tag": round(min(1.0, tag), 4),
                    "channels": self.predict(mode)}

    def practice(self, anchor_focus, dose, arousal=0.0, tolerated=1):
        anchor_focus = _c(anchor_focus)
        with self.lock, self._db() as db:
            s = self._state(db)
            gain = dose / (1 + s["total_dose"])
            s["stability"] += (1 - s["stability"]) * gain * anchor_focus
            s["breadth"] += (1 - s["breadth"]) * gain * (1 - anchor_focus)
            s["meta_skill"] += (1 - s["meta_skill"]) * gain
            s["nonreact"] += (1 - s["nonreact"]) * gain * (1 - anchor_focus)
            s["state_fast"] += (1 - s["state_fast"]) * gain
            s["trait"] += 0.02 * (s["state_fast"] - s["trait"])
            overload = max(0.0, dose - s["capacity"])
            s["adverse"] = max(0.0, s["adverse"] * (1 - min(1.0, gain))
                               + overload * _c(arousal))
            if tolerated:
                s["capacity"] += 0.2 * (dose - s["capacity"])
            s["total_dose"] += dose
            for k in ("stability", "breadth", "meta_skill", "nonreact",
                      "state_fast", "trait"):
                s[k] = min(1.0, s[k])
            self._save(db, s)
            return {k: round(s[k], 4) for k in
                    ("trait", "state_fast", "stability", "breadth",
                     "meta_skill", "nonreact", "capacity", "adverse")}

    def rest(self, dt):
        with self.lock, self._db() as db:
            s = self._state(db)
            s["state_fast"] += (s["trait"] - s["state_fast"]) \
                * dt / (dt + 1)
            self._save(db, s)
            return {"trait": round(s["trait"], 4),
                    "state_fast": round(s["state_fast"], 4)}

    def predict(self, mode):
        with self._db() as db:
            return {r["channel"]: round(r["ema"], 4) for r in db.execute(
                "SELECT channel,ema FROM dec_channels WHERE mode=?", (mode,))}

    def stats(self):
        with self._db() as db:
            s = self._state(db)
            q = lambda sql: db.execute(sql).fetchone()[0] or 0
            return {"episodes": s["n_ep"],
                    "thoughts": q("SELECT COUNT(*) FROM dec_thoughts"),
                    "mean_tag": round(q(
                        "SELECT AVG(tag) FROM dec_thoughts"), 4),
                    "trait": round(s["trait"], 4),
                    "state_fast": round(s["state_fast"], 4),
                    "stability": round(s["stability"], 4),
                    "breadth": round(s["breadth"], 4),
                    "meta_skill": round(s["meta_skill"], 4),
                    "nonreact": round(s["nonreact"], 4),
                    "capacity": round(s["capacity"], 4),
                    "adverse": round(s["adverse"], 4),
                    "predicted_latency": round(
                        s["latency_ema"] * math.exp(-s["meta_skill"]), 4),
                    "felt_experience": False}
