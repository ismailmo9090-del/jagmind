"""Hindsight bias + outcome bias (Round 188).

Three separable components, never pooled (Roese & Vohs; Blank et al.;
Nestler et al. dissociated all pairs): memory distortion (recalled own
prior shifted toward the known outcome), inevitability (postdicted
probability vs recorded foresight), foreseeability impression shift vs
a pre-outcome baseline — plus outcome bias: paired blind vs
outcome-known evaluation of the same decision, luck residual separated
from ex-ante process quality. Effect direction is robust, size
heterogeneous and task-dependent (meta d~0.39; close replications
0.40-0.60; one preregistered attempt ~0.12); surprise, valence,
expertise and debiasing dose/ease are sign-free learned features, never
preset (consider-the-opposite can backfire via generation difficulty;
warnings are weak; accountability timing matters). Outcome information
is legitimately informative when ex-ante information is incomplete, so
information-completeness and effort-observability are recorded and the
luck weight is learned conditional on them.

Honesty architecture is structural: forecasts are INSERT-only (no
update method; conflicting re-registration raises), recollections are
new rows that can never overwrite the recorded prior, sequence order
forecast < outcome < recall/eval-known is enforced (violations stored
as contaminated, never trained), record-shown recalls never train the
memory head, only the first valid recall per (forecast, head) trains
(elicitation pragmatics), owner-directive episodes never train and an
owner evaluation is returned exactly. Cold start predicts shift exactly
0.0 for every head. Identifiability: luck = s*headroom and surprise =
headroom for binary outcomes are the same number, hence one honestly
named feature; grouped contributions, not per-weight causal claims.
No manipulation/recommendation API. felt=False, descriptive_only=True.
"""
import json
import math
import sqlite3
import threading

HEADS = (0, 1, 2, 3)
HEAD_NAMES = {0: "memory_distortion", 1: "inevitability",
              2: "foreseeability", 3: "outcome_evaluation"}


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class HindsightMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS hind_decision(
                  decision_id INTEGER PRIMARY KEY, ctx INTEGER,
                  agent_id INTEGER, p_exante REAL, process_q REAL,
                  seq INTEGER, owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS hind_forecast(
                  forecast_id INTEGER PRIMARY KEY, ctx INTEGER,
                  agent_id INTEGER, decision_id INTEGER, p0 REAL,
                  pre_foresee REAL, seq INTEGER,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS hind_outcome(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, forecast_id INTEGER,
                  decision_id INTEGER, y REAL, valence REAL, seq INTEGER);
                CREATE TABLE IF NOT EXISTS hind_recall(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, forecast_id INTEGER,
                  head INTEGER, report REAL, seq INTEGER, mods TEXT,
                  pred_before REAL, target REAL, trained INTEGER,
                  order_ok INTEGER);
                CREATE TABLE IF NOT EXISTS hind_eval(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, decision_id INTEGER,
                  ctx INTEGER, agent_id INTEGER, known INTEGER, score REAL,
                  seq INTEGER, mods TEXT, pred_before REAL, target REAL,
                  trained INTEGER, order_ok INTEGER);
                CREATE TABLE IF NOT EXISTS hind_w(
                  ctx INTEGER, head INTEGER, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(ctx, head, feat));
                CREATE TABLE IF NOT EXISTS hind_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                  head INTEGER, phi TEXT, pred_before REAL, target REAL,
                  err REAL, trained INTEGER, order_ok INTEGER,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS hind_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- immutable records ----------
    def register_decision(self, decision_id, ctx, agent_id, p_exante,
                          process_q, seq, owner_directive=0):
        with self._lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO hind_decision VALUES (?,?,?,?,?,?,?)",
                      (decision_id, ctx, agent_id, float(p_exante),
                       float(process_q), int(seq), int(owner_directive)))
        return {"decision_id": decision_id}

    def record_forecast(self, forecast_id, ctx, agent_id, p0, seq,
                        decision_id=None, pre_foresee=None,
                        owner_directive=0):
        with self._lock, self._db() as c:
            row = c.execute("SELECT p0 FROM hind_forecast WHERE forecast_id=?",
                            (forecast_id,)).fetchone()
            if row is not None:
                if row["p0"] != float(p0):
                    raise ValueError(
                        "forecast is insert-only: recorded prior cannot "
                        "be rewritten after the fact")
                return {"forecast_id": forecast_id, "idempotent": True}
            c.execute("INSERT INTO hind_forecast VALUES (?,?,?,?,?,?,?,?)",
                      (forecast_id, ctx, agent_id, decision_id, float(p0),
                       pre_foresee, int(seq), int(owner_directive)))
        return {"forecast_id": forecast_id, "idempotent": False}

    def record_outcome(self, y, valence, seq, forecast_id=None,
                       decision_id=None):
        with self._lock, self._db() as c:
            c.execute("INSERT INTO hind_outcome(forecast_id,decision_id,y,"
                      "valence,seq) VALUES (?,?,?,?,?)",
                      (forecast_id, decision_id, float(y), float(valence),
                       int(seq)))
        return {"y": float(y)}

    # ---------- features ----------
    def _phi(self, head, y, p0, mods, process_q=0.5, valence=0.0):
        m = mods or {}
        g = lambda k, d=0.0: float(m.get(k, d))
        s = 2.0 * y - 1.0
        p0_actual = p0 if y == 1 else 1.0 - p0
        luck = y - p0
        n_for, n_against = g("reasons_for"), g("reasons_against")
        phi = {
            "known": 1.0,
            "s_asym": 0.0 if head == 3 else s,
            "luck": luck if head == 3 else 0.0,
            "alt_c": g("alt", 0.5) - 0.5,
            "alt_ease_c": g("alt_ease", 0.5) - 0.5,
            "explain_ease_c": g("explain_ease", 0.5) - 0.5,
            "reasons_net": (n_for - n_against) / (n_for + n_against + 1.0),
            "delay_log": math.log1p(max(0.0, g("delay"))),
            "warning": g("warning"),
            "acct_pre": g("acct_pre"), "acct_post": g("acct_post"),
            "is_self": g("is_self"),
            "control_c": g("control", 0.5) - 0.5,
            "valence_toward": 0.0 if head == 3 else s * valence,
            "valence_raw": valence if head == 3 else 0.0,
            "severity_c": abs(valence) - 0.5 if valence else 0.0,
            "surprise_room_c": (1.0 - p0_actual) - 0.5 if head != 3 else 0.0,
            "process_c": (process_q - 0.5) if head == 3 else 0.0,
            "luck_x_process": luck * (process_q - 0.5) if head == 3 else 0.0,
            "info_complete_c": (g("info_complete", 0.5) - 0.5) if head == 3 else 0.0,
            "effort_observed_c": (g("effort_observed", 0.5) - 0.5) if head == 3 else 0.0,
            "forgone_diff": g("forgone_diff") if head == 3 else 0.0,
            "expertise_c": g("expertise", 0.5) - 0.5,
            "load_c": g("load", 0.5) - 0.5,
            "record_shown": g("record_shown"),
        }
        return phi

    # ---------- learned heads ----------
    def _weights(self, c, ctx, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat, w FROM hind_w WHERE ctx=? AND head=?", (ctx, head))}

    def _head_n(self, c, ctx, head):
        r = c.execute("SELECT v FROM hind_meta WHERE k=?",
                      (f"n:{ctx}:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, phi):
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def _train(self, c, ctx, head, phi, target, pred_before):
        n = self._head_n(c, ctx, head)
        eta = 4.0 / (10.0 + n)
        norm = 1.0 + sum(v * v for v in phi.values())
        err = target - pred_before
        w = self._weights(c, ctx, head)
        for k, v in phi.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + eta * err * v / norm, -5.0, 5.0)
            c.execute("INSERT INTO hind_w(ctx,head,feat,w,n) VALUES (?,?,?,?,1) "
                      "ON CONFLICT(ctx,head,feat) DO UPDATE SET w=excluded.w, "
                      "n=n+1", (ctx, head, k, nw))
        c.execute("INSERT INTO hind_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{ctx}:{head}",))

    def _log_ep(self, c, ctx, head, phi, pred, target, trained, order_ok,
                owner):
        c.execute("INSERT INTO hind_ep(ctx,head,phi,pred_before,target,err,"
                  "trained,order_ok,owner_directive) VALUES (?,?,?,?,?,?,?,?,?)",
                  (ctx, head, json.dumps(phi), pred, target,
                   (target - pred) if target is not None else None,
                   int(trained), int(order_ok), int(owner)))

    def predict_shift(self, ctx, head, y, p0, mods=None, process_q=0.5,
                      valence=0.0):
        phi = self._phi(head, y, p0, mods, process_q, valence)
        with self._lock, self._db() as c:
            w = self._weights(c, ctx, head)
            n = self._head_n(c, ctx, head)
        return {"shift": self._score(w, phi), "head": HEAD_NAMES[head],
                "trained_n": n, "uncertainty": 1.0 / math.sqrt(1 + n),
                "grouped_contributions": {
                    k: round(w.get(k, 0.0) * v, 4)
                    for k, v in phi.items() if v != 0.0},
                "felt": False, "descriptive_only": True}

    def contrast(self, ctx, head, y, p0, mods_a, mods_b, **kw):
        """Descriptive difference in own predicted shift; no recommendation."""
        a = self.predict_shift(ctx, head, y, p0, mods_a, **kw)["shift"]
        b = self.predict_shift(ctx, head, y, p0, mods_b, **kw)["shift"]
        return {"shift_a": a, "shift_b": b, "difference": a - b,
                "felt": False, "descriptive_only": True}

    # ---------- recall / eval episodes ----------
    def record_recall(self, forecast_id, head, report, seq, mods=None):
        mods = mods or {}
        with self._lock, self._db() as c:
            f = c.execute("SELECT * FROM hind_forecast WHERE forecast_id=?",
                          (forecast_id,)).fetchone()
            if f is None:
                raise KeyError(f"unknown forecast {forecast_id}")
            o = c.execute("SELECT * FROM hind_outcome WHERE forecast_id=? "
                          "ORDER BY id LIMIT 1", (forecast_id,)).fetchone()
            if o is None:
                raise KeyError("outcome not recorded yet")
            y, p0 = o["y"], f["p0"]
            s = 2.0 * y - 1.0
            if head == 0:
                target = (report - p0) * s
            elif head == 1:
                q_actual = report if y == 1 else 1.0 - report
                p0_actual = p0 if y == 1 else 1.0 - p0
                target = q_actual - p0_actual
            elif head == 2:
                target = (report - f["pre_foresee"]
                          if f["pre_foresee"] is not None else None)
            else:
                raise ValueError("recall heads are 0,1,2")
            order_ok = f["seq"] < o["seq"] < int(seq)
            phi = self._phi(head, y, p0, mods, valence=o["valence"] or 0.0)
            pred = self._score(self._weights(c, f["ctx"], head), phi)
            already = c.execute(
                "SELECT COUNT(*) n FROM hind_recall WHERE forecast_id=? "
                "AND head=? AND trained=1", (forecast_id, head)).fetchone()["n"]
            trainable = (order_ok and target is not None
                         and not f["owner_directive"]
                         and not (head == 0 and mods.get("record_shown"))
                         and already == 0)
            c.execute("INSERT INTO hind_recall(forecast_id,head,report,seq,"
                      "mods,pred_before,target,trained,order_ok) "
                      "VALUES (?,?,?,?,?,?,?,?,?)",
                      (forecast_id, head, float(report), int(seq),
                       json.dumps(mods), pred, target, int(trainable),
                       int(order_ok)))
            self._log_ep(c, f["ctx"], head, phi, pred, target, trainable,
                         order_ok, f["owner_directive"])
            if trainable:
                self._train(c, f["ctx"], head, phi, target, pred)
        return {"trained": bool(trainable), "order_ok": bool(order_ok),
                "target": target, "pred_before": pred,
                "recorded_p0": p0, "y": y}

    def record_eval(self, decision_id, known, score, seq, mods=None):
        mods = mods or {}
        with self._lock, self._db() as c:
            d = c.execute("SELECT * FROM hind_decision WHERE decision_id=?",
                          (decision_id,)).fetchone()
            if d is None:
                raise KeyError(f"unknown decision {decision_id}")
            trained, order_ok, target, pred = False, True, None, None
            if known:
                blind = c.execute(
                    "SELECT * FROM hind_eval WHERE decision_id=? AND known=0 "
                    "ORDER BY id LIMIT 1", (decision_id,)).fetchone()
                o = c.execute(
                    "SELECT * FROM hind_outcome WHERE decision_id=? "
                    "ORDER BY id LIMIT 1", (decision_id,)).fetchone()
                if blind is not None and o is not None:
                    order_ok = blind["seq"] < o["seq"] < int(seq)
                    target = float(score) - blind["score"]
                    phi = self._phi(3, o["y"], d["p_exante"], mods,
                                    process_q=d["process_q"],
                                    valence=o["valence"] or 0.0)
                    pred = self._score(self._weights(c, d["ctx"], 3), phi)
                    already = c.execute(
                        "SELECT COUNT(*) n FROM hind_eval WHERE decision_id=? "
                        "AND trained=1", (decision_id,)).fetchone()["n"]
                    trained = (order_ok and not d["owner_directive"]
                               and already == 0)
                    self._log_ep(c, d["ctx"], 3, phi, pred, target, trained,
                                 order_ok, d["owner_directive"])
                    if trained:
                        self._train(c, d["ctx"], 3, phi, target, pred)
            c.execute("INSERT INTO hind_eval(decision_id,ctx,agent_id,known,"
                      "score,seq,mods,pred_before,target,trained,order_ok) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (decision_id, d["ctx"], d["agent_id"], int(known),
                       float(score), int(seq), json.dumps(mods), pred,
                       target, int(trained), int(order_ok)))
        return {"trained": bool(trained), "order_ok": bool(order_ok),
                "target": target, "pred_before": pred}

    def evaluate_decision(self, decision_id, mods=None, owner_eval=None):
        with self._lock, self._db() as c:
            d = c.execute("SELECT * FROM hind_decision WHERE decision_id=?",
                          (decision_id,)).fetchone()
            blind = c.execute("SELECT score FROM hind_eval WHERE "
                              "decision_id=? AND known=0 ORDER BY id LIMIT 1",
                              (decision_id,)).fetchone()
            o = c.execute("SELECT * FROM hind_outcome WHERE decision_id=? "
                          "ORDER BY id LIMIT 1", (decision_id,)).fetchone()
        blind_score = blind["score"] if blind else None
        shift = None
        if o is not None:
            shift = self.predict_shift(
                d["ctx"], 3, o["y"], d["p_exante"], mods,
                process_q=d["process_q"],
                valence=o["valence"] or 0.0)["shift"]
        predicted_known = (blind_score + shift
                           if blind_score is not None and shift is not None
                           else None)
        final = owner_eval if owner_eval is not None else predicted_known
        return {"blind_score": blind_score, "predicted_shift": shift,
                "predicted_known_score": predicted_known,
                "final_eval": final,
                "owner_gate": owner_eval is not None,
                "p_exante": d["p_exante"], "process_q": d["process_q"],
                "felt": False, "descriptive_only": True}

    def audit_forecast(self, forecast_id):
        with self._lock, self._db() as c:
            f = c.execute("SELECT * FROM hind_forecast WHERE forecast_id=?",
                          (forecast_id,)).fetchone()
            o = c.execute("SELECT * FROM hind_outcome WHERE forecast_id=? "
                          "ORDER BY id LIMIT 1", (forecast_id,)).fetchone()
            recalls = [dict(r) for r in c.execute(
                "SELECT head, report, seq, pred_before, target, trained, "
                "order_ok FROM hind_recall WHERE forecast_id=? ORDER BY id",
                (forecast_id,))]
        out = {"forecast_id": forecast_id, "recorded_p0": f["p0"],
               "pre_foresee": f["pre_foresee"], "recalls": recalls,
               "felt": False}
        if o is not None:
            y, p0 = o["y"], f["p0"]
            out.update({"y": y, "luck": y - p0, "brier": (p0 - y) ** 2,
                        "headroom": 1.0 - (p0 if y == 1 else 1.0 - p0)})
        return out

    def stats(self):
        with self._lock, self._db() as c:
            heads = {}
            for head in HEADS:
                rows = c.execute(
                    "SELECT trained, order_ok, owner_directive, err, target, "
                    "phi FROM hind_ep WHERE head=?", (head,)).fetchall()
                trained = [r for r in rows if r["trained"]]
                heads[HEAD_NAMES[head]] = {
                    "trained_n": len(trained),
                    "prequential_mae": (sum(abs(r["err"]) for r in trained)
                                        / len(trained) if trained else None),
                    "mean_target_shift": (sum(r["target"] for r in trained)
                                          / len(trained) if trained else None),
                    "contaminated": sum(1 for r in rows if not r["order_ok"]),
                    "owner_excluded": sum(1 for r in rows
                                          if r["owner_directive"]),
                }
            fc = c.execute("SELECT COUNT(*) n FROM hind_forecast").fetchone()
            dec = c.execute("SELECT COUNT(*) n FROM hind_decision").fetchone()
        return {"forecasts": fc["n"], "decisions": dec["n"], "heads": heads,
                "felt": False, "descriptive_only": True, "owner_gate": True}
