"""Nostalgia (round 54).

Sentimental longing for a personally meaningful past: warmth and
ache co-activate (never netted into one valence); warmth from
reactivated positive/social content, ache from irretrievability
learned from actual return rates of people/places in the lived
log. Triggered homeostatically by present deficits in
connectedness/meaning relative to the mind's own baseline, and by
sensory cue overlap. Benefit is moderated by self-continuity
(overlap of episode people/roles/values with the active self,
weighted by narrative links): discontinuity flips recall toward
compare-and-stay. Activation (comes to mind) is separate from
dwell value (worth staying): repeated recalls that left the mind
worse build loop load that inhibits dwelling while activation
persists -- the rumination fork learned from outcomes. Benefit
weights start at zero, learned online from post-recall deltas.
Anticipated nostalgia savours a valued present expected to end;
anticipatory ache is missing it already, worse under low
continuity. Functional analogue only.
"""
import json, math, sqlite3, statistics, threading, time

FEATURES = ("cue", "warmth", "ache", "social", "continuity",
            "irretriev", "meaning_then", "self_rel",
            "deficit_social", "deficit_meaning")


def _med(xs, d=0.0):
    return statistics.median(xs) if xs else d


def _mad(xs):
    m = _med(xs)
    return _med([abs(x - m) for x in xs]) or 1.0


def _z(x, xs):
    return (x - _med(xs)) / _mad(xs)


def _sig(x):
    return 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, x))))


def _cos(a, b):
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class NostalgiaMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS nostalgia_events(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              episode_id TEXT, features TEXT, activation REAL,
              outcome REAL);
            CREATE TABLE IF NOT EXISTS nostalgia_weights(
              feature TEXT PRIMARY KEY, w REAL, n INTEGER);
            """)
        self.w = {f: 0.0 for f in FEATURES}
        self.n = 0
        with self._db() as db:
            for f, w, n in db.execute(
                    "SELECT feature,w,n FROM nostalgia_weights"):
                if f in self.w:
                    self.w[f] = w
                    self.n = max(self.n, n)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def irretrievability(self, sightings, now):
        if len(sightings) < 2:
            if not sightings:
                return 1.0
            return _sig(math.log1p(max(now - sightings[-1], 0) / 86400.0))
        gaps = [b - a for a, b in zip(sightings, sightings[1:])]
        typical, absent = _med(gaps, 1.0), now - sightings[-1]
        return _sig(math.log((absent + 1.0) / (typical + 1.0)))

    def continuity(self, ep, active, links):
        keys = (set(ep.get("people", [])) | set(ep.get("roles", []))
                | set(ep.get("values", [])))
        if not keys:
            return 0.0
        return sum(links.get(k, 0.0) for k in keys if k in active) / len(keys)

    def deficit(self, now_state, history):
        return {k: math.log1p(max(0.0, -_z(now_state[k], history[k])))
                for k in ("connectedness", "meaning") if k in history}

    def features(self, ep, ctx):
        cue = _cos(ctx["cue_vec"], ep.get("sensory_vec", []))
        vivid = _sig(_z(ep.get("scene_detail", 0), ctx["detail_history"]))
        warmth = (max(ep["valence"], 0.0) * (0.5 + 0.5 * vivid)
                  * (0.5 + 0.5 * ep.get("social", 0.0)))
        irret = _med([self.irretrievability(
            ctx["sightings"].get(p, []), ctx["now"])
            for p in ep.get("people", [])] or
            [self.irretrievability(
                ctx["sightings"].get(ep.get("place", ""), []), ctx["now"])])
        d = self.deficit(ctx["now_state"], ctx["history"])
        return {"cue": cue, "warmth": warmth, "ache": warmth * irret,
                "social": ep.get("social", 0.0),
                "continuity": self.continuity(ep, ctx["active"],
                                              ctx["links"]),
                "irretriev": irret,
                "meaning_then": ep.get("meaning", 0.0),
                "self_rel": ep.get("self_rel", 0.0),
                "deficit_social": d.get("connectedness", 0.0),
                "deficit_meaning": d.get("meaning", 0.0)}

    def loop_load(self, episode_id):
        with self._db() as db:
            rows = db.execute(
                "SELECT outcome FROM nostalgia_events WHERE episode_id=? "
                "AND outcome IS NOT NULL ORDER BY ts DESC",
                (episode_id,)).fetchall()
        return sum(max(0.0, -r[0]) / (i + 1) for i, r in enumerate(rows))

    def evaluate(self, ep, ctx):
        x = self.features(ep, ctx)
        need = (x["social"] * x["deficit_social"]
                + x["meaning_then"] * x["deficit_meaning"])
        activation = (0.25 + x["cue"]) * x["warmth"] * (1.0 + need)
        benefit = sum(self.w[f] * x[f] for f in FEATURES)
        dwell = (activation * (1.0 + benefit)
                 - activation * self.loop_load(ep["id"]))
        return {"episode_id": ep["id"], "features": x,
                "warmth": x["warmth"], "ache": x["ache"],
                "bittersweet": min(x["warmth"], x["ache"]),
                "activation": activation, "predicted_benefit": benefit,
                "dwell": dwell,
                "bridge_needed": x["continuity"] < _med(
                    ctx.get("continuity_history", [x["continuity"]]))}

    def rank(self, episodes, ctx):
        return sorted((self.evaluate(e, ctx) for e in episodes),
                      key=lambda r: r["dwell"], reverse=True)

    def record(self, result):
        with self.lock, self._db() as db:
            cur = db.execute(
                "INSERT INTO nostalgia_events"
                "(ts,episode_id,features,activation) VALUES(?,?,?,?)",
                (time.time(), result["episode_id"],
                 json.dumps(result["features"]), result["activation"]))
            return cur.lastrowid

    def learn(self, x, y):
        with self.lock:
            self.n += 1
            pred = sum(self.w[f] * x[f] for f in FEATURES)
            eta = 1.0 / math.sqrt(self.n)
            norm = 1.0 + sum(x[f] ** 2 for f in FEATURES)
            with self._db() as db:
                for f in FEATURES:
                    self.w[f] += eta * (y - pred) * x[f] / norm
                    db.execute("INSERT OR REPLACE INTO nostalgia_weights "
                               "VALUES(?,?,?)", (f, self.w[f], self.n))

    def outcome(self, event_id, before, after, history, acted):
        y = sum(_z(after[k], history[k]) - _z(before[k], history[k])
                for k in ("connectedness", "meaning", "vitality")
                if k in history)
        y -= (_z(after.get("distress", 0), history.get("distress", [0]))
              - _z(before.get("distress", 0), history.get("distress", [0])))
        y += 1.0 if acted else 0.0
        y = 3.0 * math.tanh(y / 3.0)  # soft bound, own-scale
        with self.lock, self._db() as db:
            row = db.execute("SELECT features FROM nostalgia_events "
                             "WHERE id=?", (event_id,)).fetchone()
            db.execute("UPDATE nostalgia_events SET outcome=? WHERE id=?",
                       (y, event_id))
        if row:
            self.learn(json.loads(row[0]), y)
        return y

    def anticipated(self, present_ep, ctx, expected_irretriev):
        value = (max(present_ep["valence"], 0.0)
                 * (0.5 + 0.5 * present_ep.get("social", 0.0))
                 * (0.5 + 0.5 * present_ep.get("meaning", 0.0)))
        cont = self.continuity(present_ep, ctx["active"], ctx["links"])
        return {"savour": value * expected_irretriev,
                "encode_boost": value * expected_irretriev * (0.5 + cont),
                "anticipatory_ache": value * expected_irretriev * (1 - cont)}

    def stats(self):
        with self._db() as db:
            ev = db.execute("SELECT COUNT(*),COALESCE(AVG(outcome),0) "
                            "FROM nostalgia_events").fetchone()
        return {"recalls": ev[0], "mean_outcome": round(ev[1], 3),
                "learned_n": self.n,
                "weights": {f: round(self.w[f], 3) for f in FEATURES
                            if abs(self.w[f]) > 0.01}}
