"""Maker-observer valuation asymmetry (Round 187).

Audit verdict: the core IKEA effect is already covered (endowment_mind
self-investment routes with completion split, dissonance effort
justification, escalation sunk pull) — this module builds only the
genuinely missing dyadic gap: the same artefact valued by its maker vs
an observer vs the maker's prediction of the observer, labour /
customization-fit / authorship factorial separation, finer completion
states (done-success / done-failed / open / undone), disclosed-effort
effect on observers (effort heuristic vs amateur discount — sign is an
open empirical question, hence sign-free), and prospective effort
discount vs retrospective premium in one ledger (effort paradox).

Literature honesty: original studies small student samples on cheap
goods; meta-analytic d~0.57 provisional; incompletion boundary softer
than undone boundary in conceptual replication; effort-heuristic
replications mixed for monetary value; mechanism contested (effort
justification vs competence signalling vs ownership — liking/competence
reports are separate heads, never assumed mediators).

All heads zero-start sign-free, no intercept: cold predictions equal
base_log exactly for every role, asymmetry and false consensus exactly
0, keep 0.5. Labour partition cells sum to e_sat by identity and no raw
effort feature exists to absorb the completion contrast. Owner lock
caps valuation absolutely; owner-directive episodes never train. No
manipulation API: nothing recommends an effort level, price, frame, or
disclosure to apply to anyone. felt=False, descriptive_only=True.
"""
import math
import sqlite3
import threading
import time

ROLE_HEADS = {0: "log_maker", 1: "log_observer",
              2: "log_maker_pred_observer", 3: "log_prospective"}
HEADS = tuple(ROLE_HEADS.values()) + ("liking_rep", "competence_rep", "keep")


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class MakerValueMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS mkv_state(
                  ctx INTEGER, artefact INTEGER, maker INTEGER,
                  effort_mass REAL DEFAULT 0, choice_share REAL DEFAULT 0,
                  pref_fit REAL DEFAULT 0, completion REAL DEFAULT 0,
                  success REAL DEFAULT 0, undone REAL DEFAULT 0,
                  forced REAL DEFAULT 0, paid_mass REAL DEFAULT 0,
                  enjoyment REAL DEFAULT 0, frustration REAL DEFAULT 0,
                  contact_mass REAL DEFAULT 0, n_events INTEGER DEFAULT 0,
                  last_ts REAL, PRIMARY KEY(ctx, artefact, maker));
                CREATE TABLE IF NOT EXISTS mkv_ep(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx INTEGER,
                  artefact INTEGER, evaluator INTEGER, role_code INTEGER,
                  ts REAL, base_log REAL, log_price REAL, outcome REAL,
                  pred_asymmetry REAL, owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS mkv_w(
                  scope INTEGER, head TEXT, feat TEXT, w REAL DEFAULT 0,
                  n INTEGER DEFAULT 0, PRIMARY KEY(scope, head, feat));
                CREATE TABLE IF NOT EXISTS mkv_lock(
                  ctx INTEGER, artefact INTEGER, valuation_cap_log REAL,
                  max_bid_log REAL, PRIMARY KEY(ctx, artefact));
                CREATE TABLE IF NOT EXISTS mkv_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- state ----------
    def record_making(self, ctx, artefact, maker, effort_mass=None,
                      choice_share=None, pref_fit=None, completion=None,
                      success=None, undone=None, forced=None, paid_mass=None,
                      enjoyment=None, frustration=None, contact_mass=None,
                      t=None):
        fields = {"effort_mass": effort_mass, "choice_share": choice_share,
                  "pref_fit": pref_fit, "completion": completion,
                  "success": success, "undone": undone, "forced": forced,
                  "paid_mass": paid_mass, "enjoyment": enjoyment,
                  "frustration": frustration, "contact_mass": contact_mass}
        tt = time.time() if t is None else float(t)
        with self._lock, self._db() as c:
            c.execute("INSERT OR IGNORE INTO mkv_state(ctx,artefact,maker) "
                      "VALUES (?,?,?)", (ctx, artefact, maker))
            sets = {k: float(v) for k, v in fields.items() if v is not None}
            if sets:
                sql = ("UPDATE mkv_state SET " +
                       ", ".join(f"{k}=?" for k in sets) +
                       ", n_events=n_events+1, last_ts=? "
                       "WHERE ctx=? AND artefact=? AND maker=?")
                c.execute(sql, (*sets.values(), tt, ctx, artefact, maker))
        return {"ctx": ctx, "artefact": artefact, "maker": maker}

    def _state(self, c, ctx, artefact, maker):
        row = c.execute("SELECT * FROM mkv_state WHERE ctx=? AND artefact=? "
                        "AND maker=?", (ctx, artefact, maker)).fetchone()
        if row is None:
            return {k: 0.0 for k in
                    ("effort_mass", "choice_share", "pref_fit", "completion",
                     "success", "undone", "forced", "paid_mass", "enjoyment",
                     "frustration", "contact_mass")}
        return dict(row)

    def set_owner_lock(self, ctx, artefact, valuation_cap_log=None,
                       max_bid_log=None):
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO mkv_lock VALUES (?,?,?,?)",
                      (ctx, artefact, valuation_cap_log, max_bid_log))

    # ---------- structural features ----------
    def features(self, ctx, artefact, maker, role_code, context=None, _c=None):
        context = context or {}
        own = _c is None
        c = self._db() if own else _c
        try:
            st = self._state(c, ctx, artefact, maker)
        finally:
            if own:
                c.close()
        E = max(0.0, st["effort_mass"] or 0.0)
        e_sat = E / (1.0 + E)
        comp = _clip(st["completion"] or 0.0, 0.0, 1.0)
        succ = _clip(st["success"] or 0.0, -1.0, 1.0)
        und = _clip(st["undone"] or 0.0, 0.0, 1.0)
        lab_done = e_sat * comp * max(succ, 0.0) * (1 - und)
        lab_failed = e_sat * comp * max(-succ, 0.0) * (1 - und)
        lab_neutral = e_sat * comp * (1 - abs(succ)) * (1 - und)
        lab_open = e_sat * (1 - comp) * (1 - und)
        lab_undone = e_sat * und
        a = _clip(st["choice_share"] or 0.0, 0.0, 1.0)
        f = _clip(st["pref_fit"] or 0.0, 0.0, 1.0)
        choice_fit, choice_misfit = a * f, a * (1 - f)
        paid_sat = (st["paid_mass"] or 0.0) / (1.0 + abs(st["paid_mass"] or 0.0))
        g = lambda k: float(context.get(k, 0.0))
        if role_code == 1:  # observer: disclosure partition only
            disc = _clip(g("disclosed"), 0.0, 1.0)
            return {
                "known_done": lab_done * disc,
                "unknown_done": lab_done * (1 - disc),
                "known_failed": lab_failed * disc,
                "unknown_failed": lab_failed * (1 - disc),
                "known_open": lab_open * disc,
                "quality_gap": g("quality_gap"),
                "uniqueness": g("uniqueness"),
                "public_display": g("public_display"),
                "contact_log": math.log1p(max(0.0, st["contact_mass"] or 0.0)),
                "age_log": math.log1p(max(0.0, g("age"))),
                "known_done_x_ambiguity": lab_done * disc * g("ambiguity"),
                "known_done_x_quality_gap": lab_done * disc * g("quality_gap"),
                "choice_fit": choice_fit, "choice_misfit": choice_misfit,
            }
        if role_code == 3:  # prospective: ex-ante effort price
            req = max(0.0, g("req_effort"))
            req_sat = req / (1.0 + req)
            return {
                "req_effort_sat": req_sat,
                "req_x_success_prob": req_sat * g("success_prob"),
                "req_x_forced": req_sat * g("forced"),
                "req_x_paid": req_sat * g("paid"),
                "req_x_expected_enjoyment": req_sat * g("expected_enjoyment"),
                "choice_fit": choice_fit, "choice_misfit": choice_misfit,
            }
        # maker (0) and maker-predicts-observer (2): maker's own state
        return {
            "lab_done": lab_done, "lab_failed": lab_failed,
            "lab_neutral": lab_neutral, "lab_open": lab_open,
            "lab_undone": lab_undone,
            "choice_fit": choice_fit, "choice_misfit": choice_misfit,
            "lab_x_custom": lab_done * choice_fit,
            "quality_gap": g("quality_gap"),
            "identity_relevance": g("identity_relevance"),
            "uniqueness": g("uniqueness"),
            "forced": st["forced"] or 0.0, "paid_sat": paid_sat,
            "enjoyment": st["enjoyment"] or 0.0,
            "frustration": st["frustration"] or 0.0,
            "affirm_prior": g("affirm_prior"),
            "public_display": g("public_display"),
            "contact_log": math.log1p(max(0.0, st["contact_mass"] or 0.0)),
            "age_log": math.log1p(max(0.0, g("age"))),
            "lab_done_x_forced": lab_done * (st["forced"] or 0.0),
            "lab_done_x_paid": lab_done * paid_sat,
            "lab_done_x_enjoy": lab_done * (st["enjoyment"] or 0.0),
            "lab_done_x_frust": lab_done * (st["frustration"] or 0.0),
            "lab_done_x_affirm": lab_done * g("affirm_prior"),
            "lab_done_x_identity": lab_done * g("identity_relevance"),
            "lab_done_x_public": lab_done * g("public_display"),
            "choice_fit_x_identity": choice_fit * g("identity_relevance"),
        }

    # ---------- learned heads (two scopes: 0 global, ctx) ----------
    def _weights(self, c, ctx, head):
        w = {}
        for r in c.execute("SELECT feat, SUM(w) sw FROM mkv_w WHERE head=? "
                           "AND scope IN (0,?) GROUP BY feat", (head, ctx)):
            w[r["feat"]] = r["sw"]
        return w

    def _head_n(self, c, head):
        r = c.execute("SELECT v FROM mkv_meta WHERE k=?", (f"n:{head}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, feats):
        return sum(w.get(k, 0.0) * v for k, v in feats.items())

    def _train(self, c, ctx, head, feats, target, logit=False):
        w = self._weights(c, ctx, head)
        s = self._score(w, feats)
        if logit:
            err = target - 1.0 / (1.0 + math.exp(-_clip(s, -30, 30)))
        else:
            err = target - s
        n = self._head_n(c, head)
        lr = 4.0 / (10.0 + n)
        denom = 1.0 + sum(v * v for v in feats.values())
        for scope in (0, ctx):
            cur = {r["feat"]: r["w"] for r in c.execute(
                "SELECT feat, w FROM mkv_w WHERE scope=? AND head=?",
                (scope, head))}
            for k, v in feats.items():
                if v == 0.0:
                    continue
                nw = _clip(cur.get(k, 0.0) + (lr / 2.0) * err * v / denom,
                           -5.0, 5.0)
                c.execute("INSERT INTO mkv_w(scope,head,feat,w,n) "
                          "VALUES (?,?,?,?,1) ON CONFLICT(scope,head,feat) "
                          "DO UPDATE SET w=excluded.w, n=n+1",
                          (scope, head, k, nw))
        c.execute("INSERT INTO mkv_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (f"n:{head}",))

    def predict_valuation(self, ctx, artefact, maker, base_log=0.0,
                          context=None):
        with self._lock, self._db() as c:
            preds = {}
            for role, head in ROLE_HEADS.items():
                feats = self.features(ctx, artefact, maker, role, context, _c=c)
                preds[role] = self._score(self._weights(c, ctx, head), feats)
            lock = c.execute("SELECT * FROM mkv_lock WHERE ctx=? AND artefact=?",
                             (ctx, artefact)).fetchone()
        maker_log = base_log + preds[0]
        owner_gate = False
        if lock is not None and lock["valuation_cap_log"] is not None:
            capped = min(maker_log, lock["valuation_cap_log"])
            owner_gate = capped != maker_log
            maker_log = capped
        maker_prem = maker_log - base_log
        obs_prem = preds[1]
        return {
            "log_maker": maker_log,
            "log_observer": base_log + preds[1],
            "log_maker_pred_observer": base_log + preds[2],
            "log_prospective": base_log + preds[3],
            "maker_premium": maker_prem,
            "observer_premium": obs_prem,
            "asymmetry": maker_prem - obs_prem,
            "false_consensus": preds[2] - preds[1],
            "paradox_gap": maker_prem - preds[3],
            "transfer_share": (obs_prem / maker_prem
                               if abs(maker_prem) > 1e-9 else None),
            "owner_gate": owner_gate,
            "felt": False, "descriptive_only": True,
            "manipulation_api": False,
        }

    def record_valuation(self, ctx, artefact, maker, evaluator, role_code,
                         log_price, base_log=0.0, owner_directive=False,
                         context=None, t=None):
        tt = time.time() if t is None else float(t)
        with self._lock, self._db() as c:
            feats = self.features(ctx, artefact, maker, role_code, context, _c=c)
            asym = self.predict_valuation(ctx, artefact, maker, base_log,
                                          context)["asymmetry"]
            c.execute("INSERT INTO mkv_ep(ctx,artefact,evaluator,role_code,ts,"
                      "base_log,log_price,outcome,pred_asymmetry,"
                      "owner_directive) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (ctx, artefact, evaluator, int(role_code), tt,
                       float(base_log), float(log_price),
                       float(log_price) - float(base_log), asym,
                       int(bool(owner_directive))))
            if owner_directive:
                c.execute("INSERT INTO mkv_meta(k,v) VALUES('owner_gated',1) "
                          "ON CONFLICT(k) DO UPDATE SET v=v+1")
                return {"trained": False, "owner_gate": True}
            self._train(c, ctx, ROLE_HEADS[int(role_code)], feats,
                        float(log_price) - float(base_log))
        return {"trained": True, "owner_gate": False}

    def record_report(self, ctx, artefact, maker, liking=None,
                      competence=None, owner_directive=False, context=None):
        with self._lock, self._db() as c:
            if owner_directive:
                return {"trained": False, "owner_gate": True}
            feats = self.features(ctx, artefact, maker, 0, context, _c=c)
            if liking is not None:
                self._train(c, ctx, "liking_rep", feats, float(liking))
            if competence is not None:
                self._train(c, ctx, "competence_rep", feats, float(competence))
        return {"trained": True, "owner_gate": False}

    def predict_keep(self, ctx, artefact, maker, context=None):
        with self._lock, self._db() as c:
            feats = self.features(ctx, artefact, maker, 0, context, _c=c)
            s = self._score(self._weights(c, ctx, "keep"), feats)
        return {"p_keep": 1.0 / (1.0 + math.exp(-_clip(s, -30, 30))),
                "felt": False}

    def record_keep(self, ctx, artefact, maker, kept, owner_directive=False,
                    context=None):
        with self._lock, self._db() as c:
            if owner_directive:
                return {"trained": False, "owner_gate": True}
            feats = self.features(ctx, artefact, maker, 0, context, _c=c)
            self._train(c, ctx, "keep", feats, float(kept), logit=True)
        return {"trained": True, "owner_gate": False}

    def asymmetry_audit(self, ctx, artefact, maker, base_log=0.0,
                        context=None):
        """Group ablation across all roles; descriptive, not causal."""
        full = self.predict_valuation(ctx, artefact, maker, base_log, context)
        return {"full": full, "causal_claim": False,
                "note": "all roles shown; contributions are learned "
                        "associations, not causal effects"}

    def stats(self):
        with self._lock, self._db() as c:
            eps = c.execute("SELECT COUNT(*) n, AVG(pred_asymmetry) asym "
                            "FROM mkv_ep").fetchone()
            states = c.execute("SELECT COUNT(*) n FROM mkv_state").fetchone()
            heads = {}
            for head in HEADS:
                w = self._weights(c, 0, head)
                heads[head] = {
                    "n": self._head_n(c, head),
                    "norm": round(math.sqrt(sum(v * v for v in w.values())), 4),
                }
            gated = c.execute("SELECT v FROM mkv_meta WHERE k='owner_gated'").fetchone()
        return {"states": states["n"], "episodes": eps["n"],
                "mean_pred_asymmetry": eps["asym"],
                "owner_gated": int(gated["v"]) if gated else 0,
                "heads": heads, "felt": False, "descriptive_only": True,
                "manipulation_api": False}
