"""Desire, wanting vs liking, incentive salience (round 70).

Functional analogue only: approach bids, cue reactivity, satiety
gating. No felt desire/pleasure claimed. Wanting and liking are
two state variables with different update rules/timescales:
liking fast symmetric, wanting built by liked outcomes but barely
unbuilt by disliked ones (persistence after liking fades).
Sensitization slowest, spacing- and surprise-gated (rpe consumed
from reward module, never computed here). Cue wanting computed
live at encounter (association x current discrepancy/arousal x
satiety factor), never a stored desire level; sensitized wanting
partially satiety-resistant, extinguishes slower, context-keyed.
Per-target satiety, desired level learned from hedonic flip,
alliesthesia predicted-liking sign flip past desired. Tonic
gap-driven desire separate from phasic cue pulse; cognitive
desire stays outside for self-control arbitration.
"""
import math, sqlite3, threading, time


class DesireMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS desire_targets(
              target_id TEXT PRIMARY KEY, liking_ema REAL DEFAULT 0,
              wanting_trace REAL DEFAULT 0, sensitization REAL DEFAULT 0,
              satiety REAL DEFAULT 0, desired_level REAL,
              consumptions INT DEFAULT 0, last_ts REAL);
            CREATE TABLE IF NOT EXISTS desire_cues(
              cue_id TEXT, target_id TEXT, context_id TEXT,
              assoc REAL DEFAULT 0, exposures INT DEFAULT 0,
              PRIMARY KEY(cue_id,target_id,context_id));
            CREATE TABLE IF NOT EXISTS desire_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
              target_id TEXT, cue_id TEXT, wanting REAL, liking REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _target(self, db, tid):
        db.execute("INSERT OR IGNORE INTO desire_targets(target_id) "
                   "VALUES(?)", (str(tid),))
        return dict(db.execute("SELECT * FROM desire_targets "
                               "WHERE target_id=?", (str(tid),)).fetchone())

    def _save(self, db, t):
        db.execute("UPDATE desire_targets SET liking_ema=?,wanting_trace=?,"
                   "sensitization=?,satiety=?,desired_level=?,"
                   "consumptions=?,last_ts=? WHERE target_id=?",
                   (t["liking_ema"], t["wanting_trace"], t["sensitization"],
                    t["satiety"], t["desired_level"], t["consumptions"],
                    t["last_ts"], t["target_id"]))

    def observe_outcome(self, target_id, liking, amount, current_level,
                        cue_id=None, context_id="", rpe=0.0, now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            t = self._target(db, target_id)
            dt = (now - t["last_ts"]) if t["last_ts"] is not None else 1e9
            t["liking_ema"] += 0.35 * (liking - t["liking_ema"])
            rate = 0.30 if liking > 0 else 0.03
            t["wanting_trace"] += rate * (liking - t["wanting_trace"])
            if liking > 0:
                t["sensitization"] += (0.15 * liking
                                       * (1 + max(0.0, rpe))
                                       * dt / (dt + 3600.0))
            else:
                t["sensitization"] *= 0.99
            if t["desired_level"] is None:
                t["desired_level"] = current_level + amount
            elif liking > 0:
                t["desired_level"] += 0.2 * ((current_level + amount)
                                             - t["desired_level"])
            else:
                t["desired_level"] += 0.2 * (current_level
                                             - t["desired_level"])
            sat = t["satiety"] * math.exp(-dt / 86400.0)
            t["satiety"] = sat + amount / (1 + sat)
            t["consumptions"] += 1
            t["last_ts"] = now
            self._save(db, t)
            if cue_id is not None:
                db.execute("INSERT OR IGNORE INTO desire_cues VALUES"
                           "(?,?,?,0,0)",
                           (str(cue_id), str(target_id), context_id))
                r = db.execute("SELECT assoc FROM desire_cues WHERE "
                               "cue_id=? AND target_id=? AND context_id=?",
                               (str(cue_id), str(target_id),
                                context_id)).fetchone()
                assoc = r["assoc"]
                if liking > 0:
                    assoc += 0.30 * (1 - assoc) * liking
                else:
                    assoc *= (1 - 0.02 / (1 + t["sensitization"]))
                db.execute("UPDATE desire_cues SET assoc=?,"
                           "exposures=exposures+1 WHERE cue_id=? AND "
                           "target_id=? AND context_id=?",
                           (assoc, str(cue_id), str(target_id), context_id))
            db.execute("INSERT INTO desire_events(ts,kind,target_id,"
                       "cue_id,wanting,liking) VALUES(?,?,?,?,?,?)",
                       (now, "outcome", str(target_id),
                        str(cue_id) if cue_id is not None else None,
                        t["wanting_trace"], liking))
            return dict(t)

    def _satiety_now(self, t, now):
        if t["last_ts"] is None:
            return t["satiety"]
        return t["satiety"] * math.exp(-max(0.0, now - t["last_ts"])
                                       / 86400.0)

    def cue_wanting(self, cue_id, target_id, discrepancy=0.0, arousal=0.0,
                    context_id="", now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            t = self._target(db, target_id)
            r = db.execute("SELECT assoc FROM desire_cues WHERE cue_id=? "
                           "AND target_id=? AND context_id=?",
                           (str(cue_id), str(target_id),
                            context_id)).fetchone()
            assoc = r["assoc"] if r else 0.0
        sat = self._satiety_now(t, now)
        sens = t["sensitization"]
        s = sens / (1 + sens)
        sat_factor = (1 - s) / (1 + sat) + s / (1 + 0.15 * sat)
        return (max(0.0, t["wanting_trace"]) * assoc * (1 + sens)
                * (1 + discrepancy + 0.5 * max(0.0, arousal)) * sat_factor)

    def cue_without_outcome(self, cue_id, target_id, context_id=""):
        with self.lock, self._db() as db:
            t = self._target(db, target_id)
            r = db.execute("SELECT assoc FROM desire_cues WHERE cue_id=? "
                           "AND target_id=? AND context_id=?",
                           (str(cue_id), str(target_id),
                            context_id)).fetchone()
            if r:
                assoc = r["assoc"] * (1 - 0.02 / (1 + t["sensitization"]))
                db.execute("UPDATE desire_cues SET assoc=?,"
                           "exposures=exposures+1 WHERE cue_id=? AND "
                           "target_id=? AND context_id=?",
                           (assoc, str(cue_id), str(target_id), context_id))

    def desire(self, target_id, current_level, cues=(), arousal=0.0,
               now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            t = self._target(db, target_id)
        desired = t["desired_level"] or 0.0
        gap = max(0.0, desired - current_level)
        tonic = (gap / (gap + desired) * max(t["wanting_trace"], 0.0)
                 if desired > 0 else 0.0)
        pulse = sum(self.cue_wanting(c, target_id, discrepancy=gap,
                                     arousal=arousal, now=now)
                    for c in cues)
        predicted = t["liking_ema"] * math.tanh(
            (desired - current_level) / max(desired, 1e-9))
        return dict(tonic=tonic, cue_pulse=pulse,
                    predicted_liking=predicted,
                    wanting_trace=t["wanting_trace"],
                    liking=t["liking_ema"],
                    dissociation=t["wanting_trace"] - t["liking_ema"],
                    sensitization=t["sensitization"],
                    desired_level=desired, felt_desire=False)

    def approach_bid(self, target_id, current_level, expectancy, cost=0.0,
                     cues=(), arousal=0.0, now=None):
        d = self.desire(target_id, current_level, cues, arousal, now)
        return (d["tonic"] + d["cue_pulse"]) * expectancy / (1 + cost)

    def stats(self):
        with self._db() as db:
            q = lambda s: db.execute(s).fetchone()[0] or 0
            return dict(
                targets=q("SELECT COUNT(*) FROM desire_targets"),
                cues=q("SELECT COUNT(*) FROM desire_cues"),
                events=q("SELECT COUNT(*) FROM desire_events"),
                mean_wanting=round(q(
                    "SELECT COALESCE(AVG(wanting_trace),0) "
                    "FROM desire_targets"), 3),
                mean_liking=round(q(
                    "SELECT COALESCE(AVG(liking_ema),0) "
                    "FROM desire_targets"), 3),
                mean_dissociation=round(q(
                    "SELECT COALESCE(AVG(wanting_trace-liking_ema),0) "
                    "FROM desire_targets"), 3),
                mean_sensitization=round(q(
                    "SELECT COALESCE(AVG(sensitization),0) "
                    "FROM desire_targets"), 3),
                felt_desire=False)
