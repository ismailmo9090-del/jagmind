"""Risk perception and affect heuristic (round 79).

Analytic vs perceived risk always both output with divergence.
Dread/unknown indices from attribute vector, weights learned.
Affect tag opposite signs into perceived risk/benefit, coupling
grows with load. Probability sensitivity gamma shrinks with
affect-richness (probability neglect). Availability from signal
recency. Denominator neglect beta learned, numeracy learned from
ratio errors. Scope value N^rho learned. Self-offset optimism
learned. Precaution continuous weight learned from regret.
Descriptive head fits choices; calibration head fits outcomes.
Functional analogue only; no felt dread claimed; no group labels.
"""
import json, math, sqlite3, threading, time


class RiskPerceptionMind:
    ATTRS = ("control", "voluntary", "catastrophe", "inequity",
             "familiar", "observable", "delay", "novelty",
             "irreversible")

    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS riskp_hazards(
              id TEXT PRIMARY KEY, severity REAL, benefit REAL,
              attrs TEXT, affect REAL DEFAULT 0, updated REAL);
            CREATE TABLE IF NOT EXISTS riskp_judgments(
              id INTEGER PRIMARY KEY AUTOINCREMENT, hazard TEXT, ts REAL,
              p_analytic REAL, perceived REAL, benefit_perceived REAL,
              dread REAL, unknown REAL, availability REAL,
              self_flag INT, congruence REAL, load REAL, choice REAL);
            CREATE TABLE IF NOT EXISTS riskp_outcomes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, hazard TEXT, ts REAL,
              harm REAL, benefit_realised REAL, action_cost REAL,
              acted INT);
            CREATE TABLE IF NOT EXISTS riskp_params(
              name TEXT PRIMARY KEY, value REAL, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS riskp_signals(
              id INTEGER PRIMARY KEY AUTOINCREMENT, hazard TEXT, ts REAL,
              volume REAL, source_reliability REAL, congruence REAL);
            CREATE TABLE IF NOT EXISTS riskp_ratio_trials(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, num REAL,
              den REAL, judged REAL, explicit_den INT);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _p(self, db, name, default=0.0):
        r = db.execute("SELECT value FROM riskp_params WHERE name=?",
                       (name,)).fetchone()
        return r["value"] if r else default

    def _learn(self, db, name, grad, lr0=0.05):
        r = db.execute("SELECT n FROM riskp_params WHERE name=?",
                       (name,)).fetchone()
        n = (r["n"] if r else 0) + 1
        v = self._p(db, name) + (lr0 / math.sqrt(n)) * grad
        db.execute("INSERT OR REPLACE INTO riskp_params VALUES(?,?,?)",
                   (name, v, n))
        return v

    def register_hazard(self, hid, severity, benefit, attrs, affect=0.0):
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO riskp_hazards VALUES"
                       "(?,?,?,?,?,?)",
                       (str(hid), severity, benefit,
                        json.dumps({k: float(attrs.get(k, .5))
                                    for k in self.ATTRS}),
                        max(-1., min(1., affect)), time.time()))

    def _indices(self, db, a):
        dread_feats = dict(control=1 - a["control"],
                           voluntary=1 - a["voluntary"],
                           catastrophe=a["catastrophe"],
                           inequity=a["inequity"])
        unk_feats = dict(observable=1 - a["observable"],
                         familiar=1 - a["familiar"], delay=a["delay"],
                         novelty=a["novelty"])
        dread = sum(self._p(db, "w_d_" + k, .25) * v
                    for k, v in dread_feats.items())
        unknown = sum(self._p(db, "w_u_" + k, .25) * v
                      for k, v in unk_feats.items())
        return dread, unknown

    def _availability(self, db, hid, now):
        decay = math.exp(self._p(db, "avail_decay", -3.0))
        rows = db.execute("SELECT ts,volume FROM riskp_signals "
                          "WHERE hazard=?", (str(hid),)).fetchall()
        return sum(r["volume"] * math.exp(
            -decay * max(0., now - r["ts"]) / 86400.) for r in rows)

    def judge(self, hid, p_analytic, self_flag=0, congruence=0.0,
              load=0.0, numerator=None, denominator=None,
              explicit_den=0, scope_n=1.0, uncertainty_width=0.0,
              now=None):
        now = time.time() if now is None else now
        with self.lock, self._db() as db:
            h = db.execute("SELECT * FROM riskp_hazards WHERE id=?",
                           (str(hid),)).fetchone()
            a = json.loads(h["attrs"])
            dread, unknown = self._indices(db, a)
            avail = self._availability(db, hid, now)
            numeracy = 1 / (1 + math.exp(-self._p(db, "numeracy")))
            if numerator is not None and denominator:
                beta = 1 / (1 + math.exp(-(
                    self._p(db, "beta_den") + numeracy
                    + self._p(db, "explicit_den_gain") * explicit_den)))
                if numerator:
                    p_seen = min(1., (numerator ** math.exp(
                        self._p(db, "alpha_num", 0.))) / denominator ** beta
                        / max(1e-9, numerator / denominator) * p_analytic)
                else:
                    p_seen = p_analytic
            else:
                p_seen = p_analytic
            p_seen = min(1., p_seen * math.exp(
                self._p(db, "w_avail") * math.log1p(avail)
                - self._p(db, "self_offset") * self_flag))
            rich = abs(h["affect"]) * h["severity"]
            gamma = 1 / (1 + math.exp(-(
                self._p(db, "gamma0", 2.0)
                - math.exp(self._p(db, "gamma_rich")) * rich)))
            p_weighted = p_seen ** gamma if p_seen > 0 else 0.0
            couple = math.exp(self._p(db, "affect_couple")) * (1 + load)
            scope_val = scope_n ** (1 / (1 + math.exp(
                -self._p(db, "scope_rho"))))
            perceived = (h["severity"] * p_weighted * math.exp(
                self._p(db, "w_dread") * dread
                + self._p(db, "w_unknown") * unknown
                - couple * h["affect"]
                + self._p(db, "w_congruence") * congruence))
            benefit_perceived = h["benefit"] * math.exp(
                couple * h["affect"]
                - self._p(db, "w_congruence_b") * congruence)
            analytic = h["severity"] * p_analytic
            precaution = 1 / (1 + math.exp(-(
                self._p(db, "prec0")
                + self._p(db, "prec_unknown", 0.5) * unknown
                + self._p(db, "prec_irrev", 0.5) * a["irreversible"]
                + self._p(db, "prec_width") * uncertainty_width
                + self._p(db, "prec_dread", 0.5) * dread)))
            cur = db.execute(
                "INSERT INTO riskp_judgments(hazard,ts,p_analytic,"
                "perceived,benefit_perceived,dread,unknown,availability,"
                "self_flag,congruence,load) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (str(hid), now, p_analytic, perceived, benefit_perceived,
                 dread, unknown, avail, self_flag, congruence, load))
            return dict(judgment_id=cur.lastrowid, analytic=analytic,
                        perceived=perceived,
                        benefit_analytic=h["benefit"],
                        benefit_perceived=benefit_perceived,
                        divergence=perceived - analytic,
                        dread_index=dread, unknown_index=unknown,
                        availability=avail, gamma=gamma,
                        numeracy=numeracy, scope_value=scope_val,
                        scope_analytic=float(scope_n),
                        precaution_weight=precaution,
                        act_threshold=math.exp(-precaution),
                        felt_dread=False)

    def record_choice(self, judgment_id, choice):
        with self.lock, self._db() as db:
            j = db.execute("SELECT * FROM riskp_judgments WHERE id=?",
                           (judgment_id,)).fetchone()
            db.execute("UPDATE riskp_judgments SET choice=? WHERE id=?",
                       (choice, judgment_id))
            err = math.log1p(choice) - math.log1p(j["perceived"])
            self._learn(db, "w_dread", err * j["dread"])
            self._learn(db, "w_unknown", err * j["unknown"])
            self._learn(db, "w_avail", err * math.log1p(j["availability"]))
            if j["self_flag"]:
                self._learn(db, "self_offset", -err)
            self._learn(db, "w_congruence", err * j["congruence"])

    def record_outcome(self, hid, harm, benefit_realised, action_cost,
                       acted):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO riskp_outcomes(hazard,ts,harm,"
                       "benefit_realised,action_cost,acted) "
                       "VALUES(?,?,?,?,?,?)",
                       (str(hid), time.time(), harm, benefit_realised,
                        action_cost, acted))
            j = db.execute("SELECT * FROM riskp_judgments WHERE hazard=? "
                           "ORDER BY id DESC LIMIT 1",
                           (str(hid),)).fetchone()
            if j:
                regret = ((action_cost if acted and harm == 0 else 0)
                          - (harm if not acted else 0))
                self._learn(db, "prec0", -regret)
                self._learn(db, "prec_unknown", -regret * j["unknown"])
                self._learn(db, "calibration", harm - j["perceived"])

    def record_ratio(self, numerator, denominator, judged,
                     explicit_den=0):
        with self.lock, self._db() as db:
            true = numerator / denominator
            db.execute("INSERT INTO riskp_ratio_trials(ts,num,den,judged,"
                       "explicit_den) VALUES(?,?,?,?,?)",
                       (time.time(), numerator, denominator, judged,
                        explicit_den))
            err = abs(math.log(max(judged, 1e-9) / true)) if true > 0 else 0
            self._learn(db, "numeracy", 0.1 - err)
            if explicit_den:
                self._learn(db, "explicit_den_gain", 0.1 - err)

    def record_signal(self, hid, volume, source_reliability,
                      congruence=0.0, now=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO riskp_signals(hazard,ts,volume,"
                       "source_reliability,congruence) VALUES(?,?,?,?,?)",
                       (str(hid), time.time() if now is None else now,
                        volume, source_reliability, congruence))

    def stats(self):
        with self._db() as db:
            c = lambda t: db.execute(
                f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            params = {r["name"]: round(r["value"], 4) for r in db.execute(
                "SELECT name,value FROM riskp_params")}
            div = db.execute(
                "SELECT AVG(perceived - severity*p_analytic) "
                "FROM riskp_judgments JOIN riskp_hazards "
                "ON riskp_hazards.id=riskp_judgments.hazard"
            ).fetchone()[0]
            return dict(hazards=c("riskp_hazards"),
                        judgments=c("riskp_judgments"),
                        outcomes=c("riskp_outcomes"),
                        signals=c("riskp_signals"),
                        ratio_trials=c("riskp_ratio_trials"),
                        mean_divergence=round(div, 4) if div else 0.0,
                        params=params, felt_dread=False)
