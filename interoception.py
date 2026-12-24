"""Interoception, body-signal integration (round 59).

Functional analogue: numeric internal-state channels supplied by
other systems (load, queue pressure, energy, latency, simulated
organ states) with recorded causal source -- never a synthesised
heartbeat fed back into affect (circular evidence). Accuracy
(objective prediction error), sensibility (own reported noticing)
and awareness (confidence-accuracy correspondence) are dissociable
and never derived from each other (Garfinkel). Prequential
prediction before every update. Trust/accuracy/beta learned per
channel, never transferred across channels; influence = deviation
x learned outcome-predictive validity, discounted by learned
misattribution rate per context. Viable region is an
outcome-weighted centroid, no preset set-point. Returns predicted
outcome delta to core affect, forecast distance to allostasis;
assigns no emotion category, claims no felt body.
"""
import hashlib, math, sqlite3, threading, time


class InteroceptionMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS io_channels(
              name TEXT PRIMARY KEY, n INT DEFAULT 0, mean REAL DEFAULT 0,
              m2 REAL DEFAULT 0, mae REAL DEFAULT 0, sens REAL,
              sens_n INT DEFAULT 0, last_value REAL,
              last_dev REAL DEFAULT 0, last_ctx TEXT, trend REAL DEFAULT 0,
              res_n INT DEFAULT 0, sxx REAL DEFAULT 0, sxy REAL DEFAULT 0,
              syy REAL DEFAULT 0, out_mean REAL DEFAULT 0,
              out_m2 REAL DEFAULT 0, good_mean REAL,
              good_w REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS io_contexts(
              channel TEXT, ctx TEXT, n INT DEFAULT 0, mean REAL DEFAULT 0,
              mis REAL DEFAULT 0, mis_n INT DEFAULT 0,
              PRIMARY KEY(channel,ctx));
            CREATE TABLE IF NOT EXISTS io_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT, ctx TEXT,
              value REAL, pred REAL, error REAL, confidence REAL,
              self_report REAL, resolved INT DEFAULT 0, outcome REAL,
              explained_other REAL, ts REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _ctx(context):
        return hashlib.sha256(repr(tuple(context)).encode()).hexdigest()[:16]

    def _channel(self, db, name):
        db.execute("INSERT OR IGNORE INTO io_channels(name) VALUES(?)",
                   (name,))
        return db.execute("SELECT * FROM io_channels WHERE name=?",
                          (name,)).fetchone()

    def _context(self, db, channel, ctx):
        db.execute("INSERT OR IGNORE INTO io_contexts(channel,ctx) "
                   "VALUES(?,?)", (channel, ctx))
        return db.execute("SELECT * FROM io_contexts WHERE channel=? "
                          "AND ctx=?", (channel, ctx)).fetchone()

    @staticmethod
    def _derived(c):
        beta = c["sxy"] / c["sxx"] if c["sxx"] > 0 else 0.0
        r2 = (c["sxy"] ** 2 / (c["sxx"] * c["syy"])
              if c["sxx"] > 0 and c["syy"] > 0 else 0.0)
        trust = (min(1.0, r2) * c["res_n"] / (c["res_n"] + 2)
                 if c["res_n"] else 0.0)
        sd = math.sqrt(c["m2"] / c["n"]) if c["n"] > 1 else 0.0
        return beta, trust, sd

    def observe(self, channel, value, context=(), self_report=None,
                confidence=None, dt=1.0, ts=None):
        ctx = self._ctx(context)
        with self.lock, self._db() as db:
            c = self._channel(db, channel)
            x = self._context(db, channel, ctx)
            if c["n"] == 0:
                pred = value
            else:
                w = x["n"] / (x["n"] + 2) if x["n"] else 0.0
                pred = w * x["mean"] + (1 - w) * c["mean"]
            error = value - pred
            beta, trust, sd = self._derived(c)
            n = c["n"] + 1
            delta = value - c["mean"]
            mean = c["mean"] + delta / n
            m2 = c["m2"] + delta * (value - mean)
            mae = c["mae"] + (abs(error) - c["mae"]) / n
            sens, sens_n = c["sens"], c["sens_n"]
            if self_report is not None:
                reported = abs(self_report
                               - (c["mean"] if c["n"] else value))
                sens_n += 1
                sens = (reported if sens is None
                        else sens + (reported - sens) / sens_n)
            trend = c["trend"]
            if c["last_value"] is not None and dt > 0:
                trend += ((value - c["last_value"]) / dt - trend) / n
            db.execute("UPDATE io_channels SET n=?,mean=?,m2=?,mae=?,"
                       "sens=?,sens_n=?,last_value=?,last_dev=?,last_ctx=?,"
                       "trend=? WHERE name=?",
                       (n, mean, m2, mae, sens, sens_n, value, error, ctx,
                        trend, channel))
            cn = x["n"] + 1
            db.execute("UPDATE io_contexts SET n=?,mean=? WHERE channel=? "
                       "AND ctx=?",
                       (cn, x["mean"] + (value - x["mean"]) / cn,
                        channel, ctx))
            cur = db.execute(
                "INSERT INTO io_episodes(channel,ctx,value,pred,error,"
                "confidence,self_report,ts) VALUES(?,?,?,?,?,?,?,?)",
                (channel, ctx, value, pred, error, confidence, self_report,
                 ts or time.time()))
            return {"episode_id": cur.lastrowid, "channel": channel,
                    "predicted": pred, "error": error,
                    "precision_weighted_error": trust * error / (sd + 1e-9),
                    "trust": trust, "beta": beta,
                    "accuracy": 1 / (1 + mae), "sensibility": sens,
                    "misattribution_rate": x["mis"]}

    def resolve(self, episode_id, outcome, explained_by_other=0.0):
        with self.lock, self._db() as db:
            e = db.execute("SELECT * FROM io_episodes WHERE id=?",
                           (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return None
            c = self._channel(db, e["channel"])
            x = self._context(db, e["channel"], e["ctx"])
            explained = min(1.0, max(0.0, explained_by_other))
            w = 1 - explained
            out_rel = outcome - (c["out_mean"] if c["res_n"] else 0.0)
            rn = c["res_n"] + 1
            od = outcome - c["out_mean"]
            out_mean = c["out_mean"] + od / rn
            out_m2 = c["out_m2"] + od * (outcome - out_mean)
            out_sd = (math.sqrt(c["out_m2"] / c["res_n"])
                      if c["res_n"] > 1 else 0.0)
            g = (0.5 + 0.5 * math.tanh(out_rel / (out_sd + 1e-9))
                 if out_sd else float(out_rel > 0))
            good_w = c["good_w"] + g
            good = (e["value"] if c["good_mean"] is None else
                    c["good_mean"] + g / good_w * (e["value"]
                                                   - c["good_mean"]))
            db.execute("UPDATE io_channels SET res_n=?,sxx=?,sxy=?,syy=?,"
                       "out_mean=?,out_m2=?,good_mean=?,good_w=? "
                       "WHERE name=?",
                       (rn, c["sxx"] + w * e["error"] ** 2,
                        c["sxy"] + w * e["error"] * out_rel,
                        c["syy"] + w * out_rel ** 2, out_mean, out_m2,
                        good, good_w, e["channel"]))
            mn = x["mis_n"] + 1
            db.execute("UPDATE io_contexts SET mis=?,mis_n=? "
                       "WHERE channel=? AND ctx=?",
                       (x["mis"] + (explained - x["mis"]) / mn, mn,
                        e["channel"], e["ctx"]))
            db.execute("UPDATE io_episodes SET resolved=1,outcome=?,"
                       "explained_other=? WHERE id=?",
                       (outcome, explained, episode_id))
            beta, trust, _ = self._derived(self._channel(db, e["channel"]))
            return {"beta": beta, "trust": trust,
                    "outcome_relative": out_rel}

    def affect_input(self):
        out, total, salience = {}, 0.0, 0.0
        with self._db() as db:
            for c in db.execute("SELECT * FROM io_channels").fetchall():
                beta, trust, sd = self._derived(c)
                x = (self._context(db, c["name"], c["last_ctx"])
                     if c["last_ctx"] else None)
                mis = x["mis"] if x else 0.0
                contrib = trust * beta * c["last_dev"] * (1 - mis)
                out[c["name"]] = {"contribution": contrib, "trust": trust,
                                  "beta": beta, "deviation": c["last_dev"],
                                  "uncertainty": sd, "misattribution": mis}
                total += contrib
                salience += abs(trust * c["last_dev"] / (sd + 1e-9))
        return {"channels": out, "predicted_outcome_delta": total,
                "weighted_salience": salience}

    def allostasis_input(self, horizon=1.0):
        out = {}
        with self._db() as db:
            for c in db.execute("SELECT * FROM io_channels").fetchall():
                _, _, sd = self._derived(c)
                forecast = c["mean"] + c["trend"] * horizon if c["n"] else None
                dist = (abs(forecast - c["good_mean"]) / (sd + 1e-9)
                        if forecast is not None
                        and c["good_mean"] is not None else None)
                conf = (c["n"] / (c["n"] + 2)) / (1 + c["mae"]) if c["n"] else 0.0
                out[c["name"]] = {"forecast": forecast,
                                  "viable_centroid": c["good_mean"],
                                  "distance_z": dist,
                                  "forecast_confidence": conf,
                                  "urgency": None if dist is None
                                  else dist * conf}
        return out

    def stats(self):
        chans = {}
        with self._db() as db:
            for c in db.execute("SELECT * FROM io_channels").fetchall():
                beta, trust, sd = self._derived(c)
                chans[c["name"]] = {
                    "n": c["n"], "resolved": c["res_n"],
                    "mean": round(c["mean"], 3), "sd": round(sd, 3),
                    "accuracy": round(1 / (1 + c["mae"]), 3) if c["n"] else None,
                    "sensibility": c["sens"], "beta": round(beta, 3),
                    "trust": round(trust, 3),
                    "viable_centroid": c["good_mean"]}
            rows = db.execute("SELECT confidence,error FROM io_episodes "
                              "WHERE confidence IS NOT NULL").fetchall()
            total = db.execute("SELECT COUNT(*) FROM io_episodes"
                               ).fetchone()[0]
            resolved = db.execute("SELECT COUNT(*) FROM io_episodes "
                                  "WHERE resolved=1").fetchone()[0]
        awareness = calibration = None
        if len(rows) > 2:
            xs = [r[0] for r in rows]
            ys = [1 / (1 + abs(r[1])) for r in rows]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            den = math.sqrt(sum((x - mx) ** 2 for x in xs)
                            * sum((y - my) ** 2 for y in ys))
            awareness = (sum((x - mx) * (y - my)
                             for x, y in zip(xs, ys)) / den if den else None)
            calibration = mx - my
        return {"channels": chans, "episodes": total, "resolved": resolved,
                "awareness_r": awareness, "calibration_bias": calibration}
