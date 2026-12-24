"""Personality as lived state distributions (round 61).

Whole Trait Theory: a trait is a density distribution of states
(TraitDES), produced by explanatory mechanisms (TraitEXP:
expectancy weights situation -> state, the if-then signature as
continuous slopes). Within-person variability, skew and inertia
are themselves traits. TESSERA: development from repeated
trigger-expectancy-state-reaction episodes; selection (chosen vs
unchosen situations) and evocation (reaction-on-state slope)
manufacture trait-confirming environments. No preset scores:
profile is None until lived; character presets are role
instructions only, shaping personality solely through states
actually enacted while wearing them. No word-to-trait mapping,
no high/low labels: channels are numeric vectors from existing
systems. Variability is a trait; long vs short means show who it
has been vs who it is becoming; drift measured from snapshots.
"""
import json, math, sqlite3, threading, time
from collections import defaultdict


class PersonalityMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS pers_samples(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              situation TEXT, state TEXT, reaction REAL);
            CREATE TABLE IF NOT EXISTS pers_offers(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              situation TEXT, chosen INT);
            CREATE TABLE IF NOT EXISTS pers_expectancy(
              feature TEXT, channel TEXT, w REAL, n INT,
              PRIMARY KEY(feature,channel));
            CREATE TABLE IF NOT EXISTS pers_bias(
              channel TEXT PRIMARY KEY, bias REAL, n INT);
            CREATE TABLE IF NOT EXISTS pers_snapshots(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, profile TEXT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def log_offer(self, situation, chosen, ts=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO pers_offers(ts,situation,chosen) "
                       "VALUES(?,?,?)",
                       (time.time() if ts is None else ts, json.dumps(situation),
                        int(chosen)))

    def log_state(self, situation, state, reaction=None, ts=None):
        ts = time.time() if ts is None else ts
        with self.lock, self._db() as db:
            db.execute("INSERT INTO pers_samples(ts,situation,state,"
                       "reaction) VALUES(?,?,?,?)",
                       (ts, json.dumps(situation), json.dumps(state),
                        reaction))
            for ch, val in state.items():
                row = db.execute("SELECT bias,n FROM pers_bias "
                                 "WHERE channel=?", (ch,)).fetchone()
                if row is None:
                    db.execute("INSERT INTO pers_bias VALUES(?,?,1)",
                               (ch, val))
                    continue
                pred = row["bias"] + sum(
                    r["w"] * situation.get(r["feature"], 0.0)
                    for r in db.execute(
                        "SELECT feature,w FROM pers_expectancy "
                        "WHERE channel=?", (ch,)))
                err, lr = val - pred, 1.0 / (row["n"] + 2)
                db.execute("UPDATE pers_bias SET bias=bias+?,n=n+1 "
                           "WHERE channel=?", (lr * err, ch))
                for f, x in situation.items():
                    db.execute(
                        "INSERT INTO pers_expectancy VALUES(?,?,?,1) "
                        "ON CONFLICT(feature,channel) DO UPDATE SET "
                        "w=w+?,n=n+1", (f, ch, lr * err * x, lr * err * x))
        return self.predict(situation)

    def predict(self, situation):
        with self._db() as db:
            out = {r["channel"]: r["bias"] for r in
                   db.execute("SELECT * FROM pers_bias")}
            for r in db.execute("SELECT * FROM pers_expectancy"):
                if r["channel"] in out:
                    out[r["channel"]] += (r["w"]
                                          * situation.get(r["feature"], 0.0))
        return out or None

    def _samples(self):
        with self._db() as db:
            return [(r["ts"], json.loads(r["situation"]),
                     json.loads(r["state"]), r["reaction"])
                    for r in db.execute(
                        "SELECT * FROM pers_samples ORDER BY ts")]

    @staticmethod
    def _quantile(xs, q):
        xs = sorted(xs)
        i = q * (len(xs) - 1)
        lo = int(i)
        return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (i - lo)

    @staticmethod
    def _slope(xs, ys):
        if not xs:
            return 0.0
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        var = sum((x - mx) ** 2 for x in xs)
        return (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var
                if var > 0 else 0.0)

    def profile(self, now=None, tau_long=30 * 86400, tau_short=86400):
        rows = self._samples()
        if not rows:
            return None
        now = now or rows[-1][0]
        chans = defaultdict(list)
        for ts, sit, st, react in rows:
            for ch, v in st.items():
                chans[ch].append((ts, sit, v, react))
        out = {}
        for ch, pts in chans.items():
            vs = [p[2] for p in pts]
            mean = sum(vs) / len(vs)
            sd = math.sqrt(sum((v - mean) ** 2 for v in vs) / len(vs))

            def wmean(tau):
                w = [math.exp(-(now - p[0]) / tau) for p in pts]
                return sum(a * b for a, b in zip(w, vs)) / sum(w)

            feats = {f for p in pts for f in p[1]}
            react = [(p[2], p[3]) for p in pts if p[3] is not None]
            out[ch] = {
                "n": len(vs), "mean": round(mean, 4), "sd": round(sd, 4),
                "q10": round(self._quantile(vs, .1), 4),
                "q50": round(self._quantile(vs, .5), 4),
                "q90": round(self._quantile(vs, .9), 4),
                "inertia_lag1": round(self._slope(vs[:-1], vs[1:]), 4)
                if len(vs) > 2 and sd else 0.0,
                "long_mean": round(wmean(tau_long), 4),
                "short_mean": round(wmean(tau_short), 4),
                "reactivity": {f: round(self._slope(
                    [p[1].get(f, 0.0) for p in pts], vs), 4) for f in feats},
                "evocation": round(self._slope([a for a, _ in react],
                                               [b for _, b in react]), 4)
                if len(react) > 2 else None}
        out["_selection"] = {k: round(v, 4)
                             for k, v in self._selection().items()}
        return out

    def _selection(self):
        with self._db() as db:
            rows = [(json.loads(r["situation"]), r["chosen"]) for r in
                    db.execute("SELECT * FROM pers_offers")]
        if not rows:
            return {}
        feats = {f for s, _ in rows for f in s}

        def mean_of(chosen, f):
            xs = [s.get(f, 0.0) for s, c in rows if c == chosen]
            return sum(xs) / len(xs) if xs else 0.0

        return {f: mean_of(1, f) - mean_of(0, f) for f in feats}

    def snapshot(self, ts=None):
        p = self.profile(now=ts)
        if p is None:
            return None
        with self.lock, self._db() as db:
            db.execute("INSERT INTO pers_snapshots(ts,profile) VALUES(?,?)",
                       (time.time() if ts is None else ts, json.dumps(p)))
        return p

    def drift(self):
        with self._db() as db:
            rows = [json.loads(r["profile"]) for r in db.execute(
                "SELECT profile FROM pers_snapshots ORDER BY id DESC "
                "LIMIT 2")]
        if len(rows) < 2:
            return None
        new, old = rows
        return {ch: round(new[ch]["mean"] - old[ch]["mean"], 4)
                for ch in new if not ch.startswith("_") and ch in old}

    def stats(self):
        p = self.profile()
        if p is None:
            return {"lived": False, "channels": {}}
        return {"lived": True,
                "channels": {k: v for k, v in p.items()
                             if not k.startswith("_")},
                "selection": p.get("_selection", {})}
