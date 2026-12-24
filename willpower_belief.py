"""Willpower belief: learned sequential carryover forecast, no tank.

Replication record does not support a medium domain-general depletion
resource (multilab d=0.04-0.10, belief moderation weak); motivation,
attention, value and opportunity cost are better primitives, owned by
self_control/fatigue/core_affect/executive. Missing piece is narrower:
a second-order expectation of how prior exertion predicts later
performance delta and cost, learned zero-start from sequential
outcomes, never a capacity gate, no limited/unlimited labels, no
cultural preset, reverse (energizing) carryover learnable. Inputs are
opaque integer feature ids with caller-owned semantics; pairwise
products let interactions (exertion x incentive/alternative/interval)
be learned sign-free. Caller must record deployment actually used or
withholding effort is learned as incapacity (self-fulfilling belief),
and must never feed the forecast back as a feature. Functional
analogue only, no subjective fatigue claimed; low-count zero forecast
is ignorance, reported with counts and calibration.
"""
import json
import math
import sqlite3
import threading
import time


class WillpowerBeliefMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS wlb_weights(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS wlb_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, x TEXT,
              delta REAL, cost REAL, ts REAL);
            CREATE TABLE IF NOT EXISTS wlb_calibration(
              id INTEGER PRIMARY KEY, n INTEGER DEFAULT 0,
              delta_abs REAL DEFAULT 0, cost_abs REAL DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    @staticmethod
    def _expand(x):
        items = sorted((int(k), float(v)) for k, v in x.items())
        feats = {str(k): v for k, v in items}
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                feats[f"{items[i][0]}x{items[j][0]}"] = \
                    items[i][1] * items[j][1]
        return feats

    def _predict(self, c, head, feats):
        w = {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM wlb_weights WHERE head=?", (head,))}
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def forecast(self, x):
        feats = self._expand(x)
        with self._lock, self._db() as c:
            cal = c.execute("SELECT * FROM wlb_calibration WHERE id=1"
                            ).fetchone()
            n = cal["n"] if cal else 0
            return {"delta_hat": self._predict(c, "delta", feats),
                    "cost_hat": self._predict(c, "cost", feats),
                    "episodes": n,
                    "delta_mae": cal["delta_abs"] / n if n else None,
                    "cost_mae": cal["cost_abs"] / n if n else None,
                    "capacity_gate": False}

    def observe(self, x, delta, cost, ts=None):
        ts = time.time() if ts is None else ts
        feats = self._expand(x)
        with self._lock, self._db() as c:
            preds = {"delta": self._predict(c, "delta", feats),
                     "cost": self._predict(c, "cost", feats)}
            targets = {"delta": float(delta), "cost": float(cost)}
            denom = 1.0 + sum(v * v for v in feats.values())
            for head, y in targets.items():
                err = y - preds[head]
                for k, v in feats.items():
                    if v == 0.0:
                        continue
                    r = c.execute("SELECT w,n FROM wlb_weights WHERE "
                                  "head=? AND feat=?", (head, k)).fetchone()
                    cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
                    lr = 0.5 / math.sqrt(1.0 + cn)
                    nw = max(-8.0, min(8.0, cw + lr * err * v / denom * 4.0))
                    c.execute("INSERT INTO wlb_weights VALUES(?,?,?,1) "
                              "ON CONFLICT(head,feat) DO UPDATE SET "
                              "w=excluded.w, n=n+1", (head, k, nw))
            c.execute("INSERT INTO wlb_episodes(x,delta,cost,ts) "
                      "VALUES(?,?,?,?)",
                      (json.dumps({str(k): v for k, v in x.items()}),
                       delta, cost, ts))
            c.execute("INSERT INTO wlb_calibration VALUES(1,1,?,?) "
                      "ON CONFLICT(id) DO UPDATE SET n=n+1, "
                      "delta_abs=delta_abs+excluded.delta_abs, "
                      "cost_abs=cost_abs+excluded.cost_abs",
                      (abs(delta - preds["delta"]),
                       abs(cost - preds["cost"])))
            return {"delta_hat": preds["delta"], "cost_hat": preds["cost"],
                    "delta_err": delta - preds["delta"],
                    "cost_err": cost - preds["cost"]}

    def stats(self):
        with self._lock, self._db() as c:
            cal = c.execute("SELECT * FROM wlb_calibration WHERE id=1"
                            ).fetchone()
            n = cal["n"] if cal else 0
            return {"episodes": n,
                    "delta_mae": cal["delta_abs"] / n if n else None,
                    "cost_mae": cal["cost_abs"] / n if n else None,
                    "felt_fatigue_claimed": False,
                    "capacity_gate": False, "mindset_label": None}
