"""Habituation and sensitization dual-process substrate (round 90).

S-R decremental trace (short+long) + diffuse state gain sum to
response. Dishabituation is superimposed state, never erasure.
Familiarity/tedium separate learned signals, inverted-U sum.
Magnitudes learned from lived prediction error; timescales from
lived ISI. Functional analogue only.
"""
import math, sqlite3, threading, time


def _cos(a, b):
    if not a or not b:
        return 0.0
    d = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return d / (na * nb) if na and nb else 0.0


class HabituationMind:
    PARAMS = ("alpha_h", "alpha_long", "sens_gain", "sens_rate",
              "gen_width", "fluency_gain", "tedium_gain",
              "novelty_gain", "setpoint")

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS hab_stim(
              stim TEXT PRIMARY KEY, h_short REAL DEFAULT 0,
              h_long REAL DEFAULT 0, exposures INT DEFAULT 0,
              mean_isi REAL DEFAULT 0, last_seen REAL DEFAULT 0,
              mean_intensity REAL DEFAULT 0, mean_conseq REAL DEFAULT 0,
              cycles INT DEFAULT 0, satiation REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS hab_feat(
              stim TEXT, dim INT, val REAL, PRIMARY KEY(stim,dim));
            CREATE TABLE IF NOT EXISTS hab_state(
              id INT PRIMARY KEY, sens REAL DEFAULT 0,
              sens_last REAL DEFAULT 0, sens_isi REAL DEFAULT 0,
              int_mean REAL DEFAULT 0, int_m2 REAL DEFAULT 0,
              int_n INT DEFAULT 0, stim_ema REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS hab_param(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            INSERT OR IGNORE INTO hab_state(id) VALUES(1);
            """)
            for k in self.PARAMS:
                db.execute("INSERT OR IGNORE INTO hab_param(k) VALUES(?)",
                           (k,))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db, k):
        return db.execute("SELECT v FROM hab_param WHERE k=?",
                          (k,)).fetchone()["v"]

    def _learn(self, db, k, delta):
        n = db.execute("SELECT n FROM hab_param WHERE k=?",
                       (k,)).fetchone()["n"]
        v = self._p(db, k) + delta / (1.0 + n / 20.0)
        db.execute("UPDATE hab_param SET v=?,n=n+1 WHERE k=?",
                   (max(-3.0, min(3.0, v)), k))

    def _rows(self, db):
        feats = {}
        for r in db.execute("SELECT * FROM hab_feat"):
            feats.setdefault(r["stim"], {})[r["dim"]] = r["val"]
        out = {}
        for r in db.execute("SELECT * FROM hab_stim"):
            f = feats.get(r["stim"], {})
            out[r["stim"]] = (r, [f.get(i, 0.0)
                                  for i in range(max(f) + 1)] if f else [])
        return out

    @staticmethod
    def _recovered_h(row, now):
        if not row["last_seen"] or row["mean_isi"] <= 0:
            return row["h_short"]
        dt = max(0.0, now - row["last_seen"])
        tau = row["mean_isi"] * (1.0 + row["cycles"])
        return (row["h_long"] + (row["h_short"] - row["h_long"])
                * math.exp(-dt / tau))

    def _sens_now(self, db, now):
        s = db.execute("SELECT * FROM hab_state WHERE id=1").fetchone()
        if s["sens_isi"] <= 0:
            return s["sens"]
        dt = max(0.0, now - s["sens_last"])
        return s["sens"] * math.exp(-dt / s["sens_isi"])

    def peek(self, stim, features, intensity, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            rows = self._rows(db)
            width = 1.0 + abs(self._p(db, "gen_width"))
            h_eff = sat_eff = 0.0
            best_sim = 0.0
            for name, (row, proto) in rows.items():
                sim = (1.0 if name == str(stim)
                       else max(0.0, _cos(features, proto)))
                best_sim = max(best_sim, sim)
                g = sim ** width
                h_eff = max(h_eff, self._recovered_h(row, now) * g)
                sat_eff = max(sat_eff, row["satiation"] * g)
            novelty = 1.0 - best_sim
            row = rows.get(str(stim), (None, []))[0]
            exp_n = row["exposures"] if row else 0
            familiarity = 1.0 - math.exp(
                -exp_n * abs(self._p(db, "alpha_h")))
            liking = (self._p(db, "fluency_gain") * familiarity
                      - self._p(db, "tedium_gain") * sat_eff)
            sens = self._sens_now(db, now)
            drive = intensity * (1.0 + self._p(db, "novelty_gain")
                                 * novelty)
            response = (drive * (1.0 - min(1.0, h_eff))
                        + self._p(db, "sens_gain") * sens)
            return dict(response=response, novelty=novelty, h=h_eff,
                        familiarity=familiarity, liking=liking,
                        satiation=sat_eff, sensitization=sens)

    def observe(self, stim, features, intensity, consequence=0.0,
                now=None):
        now = time.time() if now is None else now
        pred = self.peek(stim, features, intensity, now)
        with self.lock, self._db() as db:
            db.execute("INSERT OR IGNORE INTO hab_stim(stim) VALUES(?)",
                       (str(stim),))
            row = db.execute("SELECT * FROM hab_stim WHERE stim=?",
                             (str(stim),)).fetchone()
            isi = now - row["last_seen"] if row["last_seen"] else 0.0
            mean_isi = (isi if not row["mean_isi"] else
                        row["mean_isi"] + (isi - row["mean_isi"])
                        / (row["exposures"] + 1))
            h = self._recovered_h(row, now)
            cycles = row["cycles"] + (1 if row["h_short"] - h > 0.05
                                      else 0)
            harmless = 1.0 / (1.0 + abs(consequence))
            weak = 1.0 / (1.0 + intensity)
            alpha = min(0.5, abs(self._p(db, "alpha_h"))) * (1.0 + cycles * 0.1)
            h_new = h + alpha * (1.0 - h) * harmless * weak
            spaced = 1.0 if (mean_isi and isi > mean_isi) else 0.0
            below = (1.0 if pred["response"]
                     < 0.1 * max(intensity, 1e-9) else 0.0)
            h_long = (row["h_long"] + abs(self._p(db, "alpha_long"))
                      * (h_new - row["h_long"]) * max(spaced, below)
                      * harmless)
            sat = (row["satiation"]
                   + alpha * (1.0 - row["satiation"]) * harmless)
            n = row["exposures"] + 1
            db.execute("UPDATE hab_stim SET h_short=?,h_long=?,"
                       "exposures=?,mean_isi=?,last_seen=?,cycles=?,"
                       "satiation=?,mean_intensity=mean_intensity"
                       "+(?-mean_intensity)/?,mean_conseq=mean_conseq"
                       "+(?-mean_conseq)/? WHERE stim=?",
                       (h_new, h_long, n, mean_isi, now, cycles, sat,
                        intensity, n, consequence, n, str(stim)))
            for i, v in enumerate(features):
                old = db.execute("SELECT val FROM hab_feat WHERE stim=? "
                                 "AND dim=?", (str(stim), i)).fetchone()
                val = v if old is None else old["val"] + (v - old["val"]) / n
                db.execute("INSERT OR REPLACE INTO hab_feat VALUES(?,?,?)",
                           (str(stim), i, val))
            s = db.execute("SELECT * FROM hab_state WHERE id=1").fetchone()
            cnt = s["int_n"] + 1
            d = intensity - s["int_mean"]
            mean = s["int_mean"] + d / cnt
            m2 = s["int_m2"] + d * (intensity - mean)
            sd = math.sqrt(m2 / cnt) if cnt > 1 else 0.0
            excess = (max(0.0, intensity - mean - sd)
                      + max(0.0, -consequence))
            sens = (self._sens_now(db, now)
                    + abs(self._p(db, "sens_rate")) * excess * (1.0 - h))
            sens_isi = s["sens_isi"]
            if excess > 0 and s["sens_last"]:
                gap = now - s["sens_last"]
                sens_isi = (gap if not sens_isi
                            else sens_isi + (gap - sens_isi) / cnt)
            db.execute("UPDATE hab_state SET sens=?,sens_last=?,"
                       "sens_isi=?,int_mean=?,int_m2=?,int_n=?,"
                       "stim_ema=stim_ema+(?-stim_ema)/? WHERE id=1",
                       (sens, now if excess > 0 else s["sens_last"],
                        sens_isi, mean, m2, cnt, intensity, cnt))
        return pred

    def feedback(self, stim, predicted, observed_response=None,
                 observed_liking=None):
        with self.lock, self._db() as db:
            if observed_response is not None:
                err = observed_response - predicted["response"]
                self._learn(db, "alpha_h", -err * (1.0 - predicted["h"]))
                self._learn(db, "alpha_long", -err * 0.5)
                self._learn(db, "sens_gain",
                            err * predicted["sensitization"])
                self._learn(db, "sens_rate", err * predicted["novelty"])
                self._learn(db, "novelty_gain", err * predicted["novelty"])
            if observed_liking is not None:
                err = observed_liking - predicted["liking"]
                self._learn(db, "fluency_gain",
                            err * predicted["familiarity"])
                self._learn(db, "tedium_gain",
                            -err * predicted["satiation"])

    def variety_value(self, candidates, now=None):
        now = time.time() if now is None else now
        with self._db() as db:
            s = db.execute("SELECT stim_ema FROM hab_state WHERE id=1"
                           ).fetchone()
            hunger = self._p(db, "setpoint") - s["stim_ema"]
        scored = []
        for stim, feats, inten in candidates:
            p = self.peek(stim, feats, inten, now)
            scored.append((stim, p["liking"] + hunger * p["novelty"]
                           - p["satiation"], p))
        return sorted(scored, key=lambda x: -x[1])

    def note_choice(self, stimulation_level, engaged):
        with self.lock, self._db() as db:
            if engaged:
                self._learn(db, "setpoint",
                            stimulation_level - self._p(db, "setpoint"))

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM hab_stim").fetchone()[0]
            exp = db.execute("SELECT COALESCE(SUM(exposures),0) "
                             "FROM hab_stim").fetchone()[0]
            s = db.execute("SELECT sens FROM hab_state WHERE id=1"
                           ).fetchone()[0]
            params = {r["k"]: round(r["v"], 4) for r in db.execute(
                "SELECT k,v FROM hab_param")}
            return dict(stimuli=n, exposures=exp,
                        sensitization=round(s, 4), params=params)
