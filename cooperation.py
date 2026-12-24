"""Cooperation and reciprocity dynamics (round 91).

Learned action-value heads over lived features; leniency/WSLS/
sanction/exit emerge only if they paid. Noise posterior, standing
with disagreement, market outside option, second-order sanction
decline, antisocial guard, honesty gate, no extortion action.
Functional analogue only.
"""
import math, sqlite3, threading, time

NF = 14


def _c(x, lo=-1., hi=1.):
    return max(lo, min(hi, float(x)))


def _s(x):
    return 1 / (1 + math.exp(-_c(x, -30, 30)))


class CoopMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS coop_state(k TEXT PRIMARY KEY, v REAL);
            CREATE TABLE IF NOT EXISTS coop_partner(
              partner TEXT PRIMARY KEY, n INT DEFAULT 0,
              coop_ema REAL DEFAULT .5, pay_ema REAL DEFAULT 0,
              asp REAL DEFAULT 0, noise_a REAL DEFAULT 1,
              noise_b REAL DEFAULT 1, last_my REAL DEFAULT .5,
              last_other REAL DEFAULT .5, last_pay REAL DEFAULT 0,
              off_c REAL DEFAULT 0, off_w REAL DEFAULT 0,
              off_s REAL DEFAULT 0, n_c INT DEFAULT 0,
              n_w INT DEFAULT 0, n_s INT DEFAULT 0, last REAL);
            CREATE TABLE IF NOT EXISTS coop_rep(
              observer TEXT, subject TEXT, score REAL DEFAULT .5,
              n INT DEFAULT 0, PRIMARY KEY(observer,subject));
            CREATE TABLE IF NOT EXISTS coop_edge(
              a TEXT, b TEXT, w REAL DEFAULT 0, n INT DEFAULT 0,
              PRIMARY KEY(a,b));
            CREATE TABLE IF NOT EXISTS coop_round(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              partner TEXT, action TEXT, my REAL, other REAL, pay REAL,
              cost REAL, benefit REAL, witnessed REAL);
            """)
            for h in "cws":
                for i in range(NF):
                    db.execute("INSERT OR IGNORE INTO coop_state "
                               "VALUES(?,0)", (f"q{h}{i}",))
            for k, v in dict(lr=.08, repair=0., outside_ema=0.).items():
                db.execute("INSERT OR IGNORE INTO coop_state VALUES(?,?)",
                           (k, v))

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.row_factory = sqlite3.Row
        return db

    def _g(self, db, k):
        return db.execute("SELECT v FROM coop_state WHERE k=?",
                          (k,)).fetchone()["v"]

    def _set(self, db, k, v):
        db.execute("INSERT OR REPLACE INTO coop_state VALUES(?,?)",
                   (k, float(v)))

    def _p(self, db, p):
        db.execute("INSERT OR IGNORE INTO coop_partner(partner) VALUES(?)",
                   (str(p),))
        return db.execute("SELECT * FROM coop_partner WHERE partner=?",
                          (str(p),)).fetchone()

    def _rep(self, db, subject):
        rows = db.execute("SELECT score,n FROM coop_rep WHERE subject=?",
                          (str(subject),)).fetchall()
        if not rows:
            return .5, 0.
        tot = max(1, sum(r["n"] for r in rows))
        m = sum(r["score"] * r["n"] for r in rows) / tot
        return m, sum(r["n"] * (r["score"] - m) ** 2 for r in rows) / tot

    def _x(self, db, partner, f):
        p = self._p(db, partner)
        stand, var = self._rep(db, partner)
        noise = p["noise_a"] / (p["noise_a"] + p["noise_b"])
        cost = max(1e-9, f.get("cost", 1.))
        ben = f.get("benefit", 2.)
        seen = 1. if p["n"] else 0.
        return [1., seen * (2 * p["last_other"] - 1),
                seen * (2 * p["coop_ema"] - 1),
                (2 * stand - 1) / (1 + 4 * var),
                _c(2 * p["last_my"] - 1)
                * _c((p["last_pay"] - p["asp"]) / (abs(p["asp"]) + 1)),
                noise * (1 - p["last_other"]) * seen,
                _c(f.get("own_error", 0), 0, 1),
                _c(f.get("continuation", .5), 0, 1) - .5,
                _c(math.log(max(ben, 1e-9) / cost), -2, 2) / 2,
                _c(f.get("similarity", 0), 0, 1) * _c(ben - cost, -2, 2) / 2,
                _c(f.get("cluster", .5), 0, 1) - .5
                - _c(math.log(max(1., f.get("degree", 1))), 0, 3) / 6,
                _c(f.get("outside", self._g(db, "outside_ema"))
                   - p["pay_ema"], -2, 2) / 2,
                _c(f.get("others_sanction", 0), 0, 1),
                (2 * _c(f.get("group_rate", .5), 0, 1) - 1)
                / (1 + f.get("group_var", 1.))]

    def _q(self, db, head, x, p):
        return (sum(self._g(db, f"q{head}{i}") * x[i] for i in range(NF))
                + p[f"off_{head}"] / (1 + p["n"] / 8))

    def decide(self, partner, **f):
        with self.lock, self._db() as db:
            p = self._p(db, partner)
            x = self._x(db, partner, f)
            if f.get("deceptive", 0) > 0 or f.get("third_party_harm", 0) > 0:
                return dict(action="refuse", coop_p=0., sanction_p=0.,
                            exit_p=0., probe=0., scores={}, gate="honesty")
            qc, qw, qs = (self._q(db, h, x, p) for h in "cws")
            qc += .15 / math.sqrt(p["n_c"] + 1)
            qw += .15 / math.sqrt(p["n_w"] + 1)
            qs += .15 / math.sqrt(p["n_s"] + 1)
            shortfall = f.get("shortfall",
                              max(0., p["coop_ema"] - p["last_other"])
                              if p["n"] else 0.)
            if shortfall <= 0 or ("target_coop" in f
                                  and f["target_coop"] >= f.get("my_coop", 0)):
                qs = -9.
            exit_v = (f.get("outside", self._g(db, "outside_ema"))
                      - f.get("switch_cost", 0))
            scores = dict(cooperate=qc, withhold=qw, sanction=qs,
                          exit=exit_v)
            action = max(scores, key=scores.get)
            probe = (f.get("stake", 1.) * _s(self._g(db, "repair"))
                     / (1 + p["n_c"] / 10) if action == "cooperate" else 0.)
            return dict(action=action,
                        coop_p=_s(2 * (qc - max(qw, qs, exit_v))),
                        sanction_p=_s(2 * (qs - max(qc, qw, exit_v)))
                        if qs > -9 else 0.,
                        exit_p=_s(2 * (exit_v - max(qc, qw, qs))),
                        probe=probe, scores=scores, features=x)

    def observe_round(self, partner, action, my_coop, other_coop, payoff,
                      **f):
        with self.lock, self._db() as db:
            p = self._p(db, partner)
            x = self._x(db, partner, f)
            lr = self._g(db, "lr")
            head = dict(cooperate="c", withhold="w",
                        sanction="s").get(action)
            if head:
                err = _c(payoff, -3, 3) / 3 - self._q(db, head, x, p)
                for i in range(NF):
                    self._set(db, f"q{head}{i}",
                              self._g(db, f"q{head}{i}") + lr * err * x[i])
                db.execute(f"UPDATE coop_partner SET off_{head}="
                           f"off_{head}+? WHERE partner=?",
                           (lr * err / (1 + p["n"] / 8), str(partner)))
            if action == "exit":
                self._set(db, "outside_ema",
                          .9 * self._g(db, "outside_ema") + .1 * payoff)
            na, nb = p["noise_a"], p["noise_b"]
            if "intended_other" in f:
                if abs(f["intended_other"] - other_coop) > .5:
                    na += 1
                else:
                    nb += .25
            if f.get("corrected"):
                na += 2
            if f.get("confirmed_intent"):
                nb += 2
            a = 1 / (p["n"] + 2)
            db.execute("UPDATE coop_partner SET n=n+1,"
                       "coop_ema=coop_ema+?*(?-coop_ema),"
                       "pay_ema=pay_ema+?*(?-pay_ema),"
                       "asp=asp+?*(?-asp),noise_a=?,noise_b=?,last_my=?,"
                       "last_other=?,last_pay=?,last=?,n_c=n_c+?,"
                       "n_w=n_w+?,n_s=n_s+? WHERE partner=?",
                       (a, other_coop, a, payoff, a, payoff, na, nb,
                        my_coop, other_coop, payoff, time.time(),
                        action == "cooperate", action == "withhold",
                        action == "sanction", str(partner)))
            for obs in f.get("witnessed_by", []):
                self._observe_rep(db, obs, partner, other_coop,
                                  f.get("recipient_standing", 0.))
            db.execute("INSERT INTO coop_round(ts,partner,action,my,other,"
                       "pay,cost,benefit,witnessed) VALUES(?,?,?,?,?,?,?,?,?)",
                       (time.time(), str(partner), action, my_coop,
                        other_coop, payoff, f.get("cost", 1),
                        f.get("benefit", 2),
                        len(f.get("witnessed_by", []))))

    def _observe_rep(self, db, observer, actor, actor_coop,
                     recipient_standing):
        target = max(actor_coop,
                     _c(-recipient_standing, 0, 1) * (1 - actor_coop))
        db.execute("INSERT OR IGNORE INTO coop_rep(observer,subject) "
                   "VALUES(?,?)", (str(observer), str(actor)))
        r = db.execute("SELECT * FROM coop_rep WHERE observer=? "
                       "AND subject=?",
                       (str(observer), str(actor))).fetchone()
        db.execute("UPDATE coop_rep SET score=score+?*(?-score),n=n+1 "
                   "WHERE observer=? AND subject=?",
                   (1 / (r["n"] + 2), target, str(observer), str(actor)))

    def observe_reputation(self, observer, actor, actor_coop,
                           recipient_standing=0.):
        with self.lock, self._db() as db:
            self._observe_rep(db, observer, actor, actor_coop,
                              recipient_standing)

    def observe_repair(self, reciprocated, probe_cost=0.):
        with self.lock, self._db() as db:
            r = self._g(db, "repair")
            self._set(db, "repair",
                      r + .1 * ((1. if reciprocated else 0.) - _s(r))
                      - .01 * probe_cost)

    def choose_partner(self, candidates):
        out = []
        for partner, f in candidates:
            d = self.decide(partner, **f)
            out.append((max(d["scores"].values()) if d["scores"] else -9,
                        partner, d))
        return sorted(out, key=lambda t: (-t[0], str(t[1])))

    def stats(self):
        with self._db() as db:
            one = lambda q: db.execute(q).fetchone()[0] or 0
            return dict(
                partners=one("SELECT COUNT(*) FROM coop_partner"),
                rounds=one("SELECT COUNT(*) FROM coop_round"),
                mean_coop=round(one(
                    "SELECT COALESCE(AVG(other),0) FROM coop_round"), 3),
                sanctions=one("SELECT COALESCE(SUM(n_s),0) "
                              "FROM coop_partner"),
                rep_views=one("SELECT COUNT(*) FROM coop_rep"),
                weights={h: [round(self._g(db, f"q{h}{i}"), 3)
                             for i in range(NF)] for h in "cws"},
                repair_logit=round(self._g(db, "repair"), 3),
                outside_ema=round(self._g(db, "outside_ema"), 3))
