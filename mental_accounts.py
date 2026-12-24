"""Mental accounting & choice bracketing (Round 134).

Labelled accounts and sources violate fungibility -- measured from
lived episodes, never preset: fresh mind is fully fungible, divergence
is learned. Hedonic editing preferences learned per sign/magnitude
pattern (segregate-losses representable, contrary to textbook rule).
Bracketing joint-vs-single difference learned, reversible. Payment
coupling/pain-of-paying coefficients learned. Closure/realization
burst learned separately for gains and losses, can come out zero.
Owner caps hard: learned propensity never overrides owner rule.
Descriptive only; no framing/manipulation advice.
"""
import json, math, sqlite3, threading, time

class MentalAccountsMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS macc_account(id TEXT PRIMARY KEY,
              balance REAL DEFAULT 0, reference REAL, period_spent REAL DEFAULT 0,
              soft_budget REAL, status TEXT DEFAULT 'open', n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS macc_owner_rule(account_id TEXT PRIMARY KEY,
              cap REAL, transfer_out INT DEFAULT 1);
            CREATE TABLE IF NOT EXISTS macc_source(id TEXT PRIMARY KEY, n INT DEFAULT 0,
              inflow REAL DEFAULT 0, spent REAL DEFAULT 0, propensity REAL DEFAULT 0,
              pain REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS macc_episode(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, account_id TEXT, source_id TEXT, amount REAL, chosen INT, affect REAL);
            CREATE TABLE IF NOT EXISTS macc_transfer(from_id TEXT, to_id TEXT,
              n INT DEFAULT 0, accepted INT DEFAULT 0, PRIMARY KEY(from_id,to_id));
            CREATE TABLE IF NOT EXISTS macc_w(k TEXT PRIMARY KEY, w REAL DEFAULT 0, n INT DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _train(self, c, head, feats, y):
        pred = self._predict(c, head, feats)
        err = y - pred
        for name, x in feats.items():
            if x == 0: continue
            k = f"{head}:{name}"
            r = c.execute("SELECT w,n FROM macc_w WHERE k=?", (k,)).fetchone()
            w, n = (r["w"], r["n"]) if r else (0.0, 0)
            w = w + (4.0 / (10 + n)) * err * x
            c.execute("INSERT INTO macc_w(k,w,n) VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET w=excluded.w,n=n+1",
                      (k, w))
        return pred
    def _predict(self, c, head, feats):
        total = 0.0
        for name, x in feats.items():
            r = c.execute("SELECT w FROM macc_w WHERE k=?", (f"{head}:{name}",)).fetchone()
            if r: total += r["w"] * x
        return total
    def open_account(self, account_id, reference=None):
        with self.lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO macc_account(id,reference) VALUES(?,?)",
                      (account_id, reference))
            return {"opened": account_id}
    def set_owner_rule(self, account_id, cap=None, transfer_out=1):
        with self.lock, self._db() as c:
            self.open_account(account_id)
            c.execute("INSERT OR REPLACE INTO macc_owner_rule VALUES(?,?,?)",
                      (account_id, cap, transfer_out))
            return {"owner_rule_set": account_id, "cap": cap}
    def _account(self, c, account_id):
        c.execute("INSERT OR IGNORE INTO macc_account(id) VALUES(?)", (account_id,))
        return dict(c.execute("SELECT * FROM macc_account WHERE id=?", (account_id,)).fetchone())
    def _source(self, c, source_id):
        c.execute("INSERT OR IGNORE INTO macc_source(id) VALUES(?)", (source_id,))
        return dict(c.execute("SELECT * FROM macc_source WHERE id=?", (source_id,)).fetchone())
    def record_inflow(self, source_id, account_id, amount, effort=0.0, expectedness=0.0):
        with self.lock, self._db() as c:
            self._source(c, source_id); self._account(c, account_id)
            c.execute("UPDATE macc_source SET inflow=inflow+?,n=n+1 WHERE id=?", (amount, source_id))
            c.execute("UPDATE macc_account SET balance=balance+? WHERE id=?", (amount, account_id))
            return {"balance": self._account(c, account_id)["balance"]}
    def _spend_feats(self, c, account_id, amount, value, coupling, lag, typicality,
                     source_id, effort, expectedness):
        acct = self._account(c, account_id)
        budget_pressure = acct["period_spent"] / acct["soft_budget"] \
            if acct["soft_budget"] else 0.0
        scale = amount / 100.0
        return {"value": value, "amount": scale, "amount_coupling": scale * coupling,
                "amount_lag_pos": scale * max(0.0, lag), "amount_lag_neg": scale * max(0.0, -lag),
                "amount_effort": scale * effort, "amount_expected": scale * expectedness,
                "amount_typicality": scale * typicality,
                "budget_pressure": budget_pressure,
                "source_propensity": self._source(c, source_id)["propensity"] if source_id else 0.0}
    def evaluate_spend(self, account_id, amount, value=0.5, coupling=0.5, lag=0.0,
                       typicality=0.5, source_id=None, effort=0.0, expectedness=0.0):
        with self.lock, self._db() as c:
            acct = self._account(c, account_id)
            rule = c.execute("SELECT * FROM macc_owner_rule WHERE account_id=?",
                             (account_id,)).fetchone()
            allowed = True
            if rule and rule["cap"] is not None and acct["period_spent"] + amount > rule["cap"]:
                allowed = False
            feats = self._spend_feats(c, account_id, amount, value, coupling, lag,
                                      typicality, source_id, effort, expectedness)
            return {"allowed_by_owner": allowed,
                    "propensity": self._predict(c, "propensity", feats),
                    "pain": self._predict(c, "pain", feats),
                    "budget_pressure": feats["budget_pressure"],
                    "period_spent": acct["period_spent"]}
    def record_spend(self, account_id, amount, chosen, affect, value=0.5, coupling=0.5,
                     lag=0.0, typicality=0.5, source_id=None, effort=0.0,
                     expectedness=0.0, regret=0.0):
        with self.lock, self._db() as c:
            feats = self._spend_feats(c, account_id, amount, value, coupling, lag,
                                      typicality, source_id, effort, expectedness)
            shrink = 1.0 / (1.0 + regret)
            self._train(c, "propensity", feats, (1.0 if chosen else 0.0) * shrink)
            self._train(c, "pain", feats, -affect * shrink)
            if source_id:
                src = self._source(c, source_id)
                prop = src["propensity"] + 0.2 * ((1.0 if chosen else 0.0) - src["propensity"])
                pain = src["pain"] + 0.2 * (-affect - src["pain"])
                c.execute("UPDATE macc_source SET propensity=?,pain=?,spent=spent+?,n=n+1 WHERE id=?",
                          (prop, pain, amount if chosen else 0, source_id))
            if chosen:
                acct = self._account(c, account_id)
                spent = acct["period_spent"] + amount
                soft = spent if acct["soft_budget"] is None else \
                    acct["soft_budget"] + 0.1 * (spent - acct["soft_budget"])
                c.execute("""UPDATE macc_account SET period_spent=?,balance=balance-?,
                  soft_budget=?,n=n+1 WHERE id=?""", (spent, amount, soft, account_id))
            c.execute("""INSERT INTO macc_episode(ts,account_id,source_id,amount,chosen,affect)
              VALUES(?,?,?,?,?,?)""", (time.time(), account_id, source_id, amount,
                                       1 if chosen else 0, affect))
            return {"recorded": True}
    def transfer(self, from_id, to_id, amount, accepted, affect=0.0):
        with self.lock, self._db() as c:
            rule = c.execute("SELECT transfer_out FROM macc_owner_rule WHERE account_id=?",
                             (from_id,)).fetchone()
            if rule and not rule["transfer_out"]:
                return {"allowed_by_owner": False}
            c.execute("""INSERT INTO macc_transfer VALUES(?,?,1,?)
              ON CONFLICT(from_id,to_id) DO UPDATE SET n=n+1,accepted=accepted+excluded.accepted""",
              (from_id, to_id, 1 if accepted else 0))
            if accepted:
                self._account(c, from_id); self._account(c, to_id)
                c.execute("UPDATE macc_account SET balance=balance-? WHERE id=?", (amount, from_id))
                c.execute("UPDATE macc_account SET balance=balance+? WHERE id=?", (amount, to_id))
            return {"allowed_by_owner": True, "accepted": accepted}
    def fungibility(self):
        with self.lock, self._db() as c:
            sources = [dict(r) for r in c.execute("SELECT * FROM macc_source WHERE n>0")]
            if len(sources) < 2:
                return {"fungibility": 1.0, "sources": len(sources)}
            props = [s["propensity"] for s in sources]
            pains = [s["pain"] for s in sources]
            def spread(vals):
                mean = sum(vals) / len(vals)
                return math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
            friction_rows = [dict(r) for r in c.execute("SELECT * FROM macc_transfer WHERE n>0")]
            friction = 1 - (sum(r["accepted"] for r in friction_rows) /
                            sum(r["n"] for r in friction_rows)) if friction_rows else 0.0
            dispersion = spread(props) + spread(pains)
            return {"fungibility": max(0.0, 1 - dispersion - 0.5 * friction),
                    "dispersion": dispersion, "transfer_friction": friction,
                    "sources": len(sources)}
    def _bracket_feats(self, items):
        gains = sum(x for x in items if x > 0); losses = sum(x for x in items if x < 0)
        return {"width": len(items) - 1, "offsetting": min(gains, -losses) / 100.0,
                "dispersion": (max(items) - min(items)) / 100.0 if items else 0,
                "net": sum(items) / 100.0}
    def evaluate_bracket(self, items):
        with self.lock, self._db() as c:
            feats = self._bracket_feats(items)
            joint = self._predict(c, "bracket", feats)
            singles = sum(self._predict(c, "bracket", self._bracket_feats([x])) for x in items)
            width_w = c.execute("SELECT w FROM macc_w WHERE k='bracket:width'").fetchone()
            return {"joint": joint, "sum_of_singles": singles,
                    "learned_width_weight": width_w["w"] if width_w else 0.0}
    def record_bracket_outcome(self, items, chosen, affect):
        with self.lock, self._db() as c:
            feats = self._bracket_feats(items)
            self._train(c, "bracket", feats, affect if chosen else -abs(affect))
            return {"recorded": True}
    def _edit_feats(self, x, y):
        return {"gain_pair": 1.0 if x > 0 and y > 0 else 0.0,
                "loss_pair": 1.0 if x < 0 and y < 0 else 0.0,
                "mixed": 1.0 if x * y < 0 else 0.0,
                "ratio": min(abs(x), abs(y)) / max(abs(x), abs(y), 1e-9),
                "magnitude": (abs(x) + abs(y)) / 100.0,
                "small_gain_large_loss": 1.0 if 0 < max(x, y) < abs(min(x, y)) / 3 else 0.0,
                "small_loss_large_gain": 1.0 if 0 < abs(min(x, y)) < max(x, y) / 3 else 0.0}
    def editing_preference(self, x, y):
        with self.lock, self._db() as c:
            return {"segregate_minus_integrate": self._predict(c, "edit", self._edit_feats(x, y))}
    def record_editing(self, x, y, segregated, affect):
        with self.lock, self._db() as c:
            target = affect if segregated else -abs(affect)
            self._train(c, "edit", self._edit_feats(x, y), target)
            return {"recorded": True}
    def closure_pull(self, account_id, paper):
        with self.lock, self._db() as c:
            feats = {"realized_gain": max(0.0, paper) / 100.0,
                     "realized_loss": max(0.0, -paper) / 100.0, "const": 1.0}
            return {"pull": self._predict(c, "closure", feats)}
    def close_account(self, account_id, realized, affect):
        with self.lock, self._db() as c:
            feats = {"realized_gain": max(0.0, realized) / 100.0,
                     "realized_loss": max(0.0, -realized) / 100.0, "const": 1.0}
            self._train(c, "closure", feats, affect)
            c.execute("UPDATE macc_account SET status='closed',reference=? WHERE id=?",
                      (realized, account_id))
            return {"closed": account_id, "burst": affect}
    def paper_affect(self, account_id, paper, affect):
        with self.lock, self._db() as c:
            feats = {"paper_gain": max(0.0, paper) / 100.0,
                     "paper_loss": max(0.0, -paper) / 100.0}
            self._train(c, "paper", feats, affect)
            return {"recorded": True}
    def stats(self):
        with self.lock, self._db() as c:
            return {"accounts": c.execute("SELECT COUNT(*) n FROM macc_account").fetchone()["n"],
                    "sources": c.execute("SELECT COUNT(*) n FROM macc_source").fetchone()["n"],
                    "episodes": c.execute("SELECT COUNT(*) n FROM macc_episode").fetchone()["n"],
                    "fungibility": self.fungibility()["fungibility"], "felt": False}
