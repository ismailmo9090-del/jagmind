"""Place attachment/home/territoriality -- functional analogue only.
Opaque place IDs + numeric feature vectors (caller axes). No preset place
types: identity, dependence, security, restoration, social, cohesion,
legibility, marking are separate traces learned from lived visits at
different rates. Home is derived by argmax, never labelled. Comfort
generalises to similar unseen places; identity/familiarity do not.
Change-while-present (solastalgia analogue) and loss-of-access
(displacement) never rewrite the bond. Digital/physical identical.
"""
import json, math, sqlite3, threading

def _c(x): return min(1.0, max(0.0, float(x)))
def _ema(o, t, lr): return o + lr * (t - o)
def _dist(a, b): return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / max(1, len(a)))
def _cos(a, b):
    n = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / n if n else 0.0

COLS = ("visits dwell identity dependence security restoration social cohesion "
        "legibility marking goal lost permanence grief return_expect").split()

class PlaceMind:
    def __init__(self, db_path):
        self.db_path, self.lock = db_path, threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS place_bonds(place TEXT PRIMARY KEY, feat TEXT,
             exp_feat TEXT, visits INT DEFAULT 0, dwell REAL DEFAULT 0,
             identity REAL DEFAULT 0, dependence REAL DEFAULT 0, security REAL DEFAULT 0,
             restoration REAL DEFAULT 0, social REAL DEFAULT 0, cohesion REAL DEFAULT 0,
             legibility REAL DEFAULT 0, marking REAL DEFAULT 0, goal REAL DEFAULT 0,
             lost INT DEFAULT 0, permanence REAL DEFAULT 0, grief REAL DEFAULT 0,
             return_expect REAL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS place_state(id INTEGER PRIMARY KEY CHECK(id=1),
             current TEXT, displacement REAL DEFAULT 0, solastalgia REAL DEFAULT 0,
             weights TEXT DEFAULT '[]', n INT DEFAULT 0);
            INSERT OR IGNORE INTO place_state(id) VALUES(1);""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _get(self, db, place, feat=None):
        r = db.execute("SELECT * FROM place_bonds WHERE place=?", (place,)).fetchone()
        if r is None:
            f = json.dumps([_c(x) for x in (feat or [])])
            db.execute("INSERT INTO place_bonds(place,feat,exp_feat) VALUES(?,?,?)",
                       (place, f, f))
            r = db.execute("SELECT * FROM place_bonds WHERE place=?", (place,)).fetchone()
        d = dict(r)
        d["feat"], d["exp_feat"] = json.loads(d["feat"]), json.loads(d["exp_feat"])
        if feat is not None: d["feat"] = [_c(x) for x in feat]
        return d

    def _save(self, db, d, s=None):
        db.execute("UPDATE place_bonds SET feat=?,exp_feat=?,"
                   + ",".join(c + "=?" for c in COLS) + " WHERE place=?",
                   [json.dumps(d["feat"]), json.dumps(d["exp_feat"])]
                   + [d[c] for c in COLS] + [d["place"]])
        if s:
            db.execute("UPDATE place_state SET current=?,displacement=?,"
                       "solastalgia=?,weights=?,n=? WHERE id=1",
                       (s["current"], s["displacement"], s["solastalgia"],
                        json.dumps(s["weights"]), s["n"]))

    def _state(self, db):
        s = dict(db.execute("SELECT * FROM place_state WHERE id=1").fetchone())
        s["weights"] = json.loads(s["weights"]); return s

    @staticmethod
    def _fam(d): return 1 - math.exp(-d["dwell"] / 20.0)

    @staticmethod
    def _composite(d):
        return _c(.30 * d["identity"] + .20 * d["security"]
                  + .15 * d["restoration"] + .15 * d["social"]
                  + .10 * d["dependence"] + .10 * d["marking"])

    def visit(self, place, features, dwell=1.0, goal=0.0, calm=0.0,
              self_overlap=0.0, social=0.0, control=0.0, nav=0.0, cohesion=None):
        with self.lock, self._db() as db:
            d, s = self._get(db, place, features), self._state(db)
            d["visits"] += 1; d["dwell"] += max(0.0, dwell); d["lost"] = 0
            targets = {"identity": (_c(self_overlap) * (.5 + .5 * self._fam(d)),
                                    .08 / (1 + .02 * d["visits"])),
                       "dependence": (_c(goal), .25), "goal": (_c(goal), .25),
                       "security": (_c(control),
                                    .30 if control < d["security"] else .08),
                       "restoration": (_c(calm), .15), "social": (_c(social), .12),
                       "legibility": (_c(nav), .15)}
            if cohesion is not None: targets["cohesion"] = (_c(cohesion), .10)
            for k, (t, lr) in targets.items(): d[k] = _ema(d[k], t, lr)
            d["marking"] *= math.exp(-.01); d["grief"] *= .85
            d["exp_feat"] = ([_ema(e, f, .05) for e, f in zip(d["exp_feat"], d["feat"])]
                             if len(d["exp_feat"]) == len(d["feat"]) else list(d["feat"]))
            w = s["weights"] or [0.0] * len(d["feat"])
            if len(w) == len(d["feat"]):
                err = _c(calm) - sum(a * b for a, b in zip(w, d["feat"]))
                s["weights"] = [a + .03 * err * b for a, b in zip(w, d["feat"])]
            s["current"], s["n"] = place, s["n"] + 1; s["solastalgia"] *= .9
            self._save(db, d, s); return self._bond(db, d)

    def _bond(self, db, d):
        alt = db.execute("SELECT MAX(goal) m FROM place_bonds WHERE place<>?",
                         (d["place"],)).fetchone()["m"] or 0
        out = {k: round(d[k], 4) for k in COLS[2:11]}
        out.update(place=d["place"], bond=round(self._composite(d), 4),
                   relative_dependence=round(d["dependence"] - alt, 4),
                   spatial_anxiety=round((1 - d["legibility"]) * (1 - d["security"]), 4),
                   familiarity=round(self._fam(d), 4), visits=d["visits"],
                   lost=bool(d["lost"]), grief=round(d["grief"], 4))
        return out

    def bond(self, place):
        with self.lock, self._db() as db:
            return self._bond(db, self._get(db, place))

    def predict(self, features):
        f = [_c(x) for x in features]
        with self.lock, self._db() as db:
            rows = [self._get(db, r["place"]) for r in
                    db.execute("SELECT place FROM place_bonds")]
            s = self._state(db)
        sim = [(max(0.0, _cos(f, d["feat"])), d) for d in rows if d["feat"]]
        tot = sum(a for a, _ in sim) or 1.0
        near = lambda k: sum(a * d[k] for a, d in sim) / tot
        by_feat = _c(sum(a * b for a, b in zip(s["weights"], f))) \
            if len(s["weights"]) == len(f) else 0.0
        return {"predicted_restoration": round(.5 * near("restoration") + .5 * by_feat, 4),
                "predicted_security": round(near("security"), 4),
                "identity": 0.0, "familiarity": 0.0}

    def seek(self, threat=0.0, fatigue=0.0, social_need=0.0, continuity=0.0,
             goal_need=0.0, costs=None):
        costs, out = costs or {}, []
        with self.lock, self._db() as db:
            for r in db.execute("SELECT place FROM place_bonds WHERE lost=0"):
                d = self._get(db, r["place"])
                out.append((d["place"], round(threat * d["security"]
                            + fatigue * d["restoration"] + social_need * d["social"]
                            + continuity * d["identity"] + goal_need * d["dependence"]
                            - costs.get(d["place"], 0.0), 4)))
        return sorted(out, key=lambda x: -x[1])

    def home(self):
        best = None
        with self.lock, self._db() as db:
            for r in db.execute("SELECT place FROM place_bonds WHERE visits>0 AND lost=0"):
                d = self._get(db, r["place"])
                sc = .4 * d["identity"] + .3 * d["security"] + .2 * d["marking"] \
                    + .1 * self._fam(d)
                if best is None or sc > best[1]: best = (d["place"], sc)
        return best[0] if best and best[1] > .25 else None

    def explore_readiness(self):
        h = self.home(); b = self.bond(h) if h else None
        return round(b["security"] * b["identity"], 4) if b else 0.0

    def return_pull(self, threat=0.0):
        with self.lock, self._db() as db:
            s, h = self._state(db), self.home()
            return 0.0 if not h or s["current"] == h else \
                round(threat * self._composite(self._get(db, h)), 4)

    def invest(self, place, amount, control=1.0):
        with self.lock, self._db() as db:
            d, a = self._get(db, place), _c(amount) * _c(control)
            d["marking"] += a * (1 - d["marking"])
            d["identity"] += .02 * a * (1 - d["identity"])
            self._save(db, d); return self._bond(db, d)

    def intrude(self, place, severity, resolved=False):
        with self.lock, self._db() as db:
            d, sev = self._get(db, place), _c(severity)
            bid = sev * (.5 * d["identity"] + .3 * d["marking"] + .2 * d["security"])
            if resolved:
                d["marking"] += .1 * sev * (1 - d["marking"])
                d["security"] = _ema(d["security"], 1.0, .05)
            else:
                d["security"] -= .35 * sev * d["security"]
                d["marking"] *= 1 - .3 * sev
            self._save(db, d)
            return {"defence_bid": round(bid, 4), **self._bond(db, d)}

    def stewardship(self, place):
        b = self.bond(place)
        return round(min(1.0, b["identity"] * (.5 * b["social"] + .5 * b["cohesion"])
                         + .3 * b["marking"] * b["identity"]), 4)

    def change(self, place, new_features, involuntary=1.0):
        with self.lock, self._db() as db:
            d, s = self._get(db, place), self._state(db)
            nf = [_c(x) for x in new_features]
            dist = _dist(d["exp_feat"], nf) if d["exp_feat"] else 0.0
            sol = self._composite(d) * dist * _c(involuntary)
            d["feat"], d["grief"] = nf, _c(d["grief"] + sol)
            d["exp_feat"] = [_ema(e, f, .10) for e, f in zip(d["exp_feat"], nf)]
            s["solastalgia"] = max(s["solastalgia"] * .9, sol)
            self._save(db, d, s)
            return {"solastalgia": round(sol, 4), "feature_distance": round(dist, 4),
                    "identity": round(d["identity"], 4)}

    def lose(self, place, permanence=1.0, involuntary=1.0):
        with self.lock, self._db() as db:
            d, s = self._get(db, place), self._state(db)
            disp = self._composite(d) * _c(permanence) * (.5 + .5 * _c(involuntary))
            d["lost"], d["permanence"] = 1, _c(permanence)
            d["grief"] = _c(max(d["grief"], disp))
            s["displacement"] = max(s["displacement"], disp)
            if s["current"] == place: s["current"] = None
            self._save(db, d, s)
            return {"displacement": round(disp, 4),
                    "identity": round(d["identity"], 4),
                    "bond": round(self._composite(d), 4)}

    def confront_absence(self, place):
        with self.lock, self._db() as db:
            d = self._get(db, place)
            searching = d["grief"] * d["return_expect"]
            d["return_expect"] *= 1 - .25 * d["permanence"]; d["grief"] *= .9
            self._save(db, d)
            return {"searching": round(searching, 4),
                    "identity": round(d["identity"], 4),
                    "return_expect": round(d["return_expect"], 4)}

    def stats(self):
        with self.lock, self._db() as db:
            s = self._state(db)
            r = db.execute("SELECT COUNT(*) c, COALESCE(SUM(visits),0) v, "
                           "COALESCE(SUM(lost),0) l FROM place_bonds").fetchone()
            return {"places": r["c"], "visits": r["v"], "lost": r["l"],
                    "home": self.home(), "current": s["current"],
                    "displacement": round(s["displacement"], 4),
                    "solastalgia": round(s["solastalgia"], 4),
                    "explore_readiness": self.explore_readiness(),
                    "feature_weights": [round(x, 4) for x in s["weights"]]}
