"""Optimism bias / unrealistic optimism (Round 189).

Taxonomy: absolute (own estimate vs objective standard) and comparative
(own vs others') are different quantities, and comparative optimism can
live entirely in a gloomy other-estimate with the self-estimate accurate
(egocentrism/focalism) — hence the identity decomposition A, O, C = A-O
is structural and checked exactly, so other-gloom is never credited to
self. Group-comparative measures are artifact-prone (Harris & Hahn:
unbiased responders look optimistic from scale/rarity geometry), and
belief-updating asymmetry (Sharot) is genuinely contested: symmetric
logit updating plus raw-space classification manufactures a spurious
good-news advantage. This module therefore measures updating in logit
space with neutral-valence and other-target controls, and can learn
asymmetry exactly 0 or negative. Desirability causation is limited
evidence; control/desirability/stereotype are collinear features with
grouped contributions only. Defensive pessimism is a stated-vs-believed
brace gap plus preparation pattern, reported descriptively, never
labelled. Audit: hope.py presets the asymmetry sign (a_bad <= a_good,
non-zero defaults, preset brace factor) — flagged for deprecation;
single-writer routing: an episode training optb_ must not train hope
a_good/a_bad or risk_perception self_offset, and hope.calibrate never
stacks on an optb implied p. Owner-directive rows never train and an
owner probability is returned exactly. Cold predictions A=O=D=B=0 and
asymmetry contrast exactly 0. felt_optimism=False,
diagnosis_claimed=False, descriptive_only=True.
"""
import json
import math
import sqlite3
import threading

HEAD_NAMES = {0: "abs_self", 1: "other_vs_base", 2: "direct_disc",
              3: "update_frac", 4: "brace_gap"}


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _logit(p):
    p = _clip(float(p), 1e-6, 1 - 1e-6)
    return math.log(p / (1 - p))


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-_clip(x, -30, 30)))


def _sign(x):
    return 1 if x > 0 else -1 if x < 0 else 0


class OptimismBiasMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS optb_ep(
                  ep_id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  domain_id INTEGER, valence REAL, p_self REAL,
                  p_other REAL, p_base REAL, p_adj REAL, direct_gap REAL,
                  outcome_self REAL, seq INTEGER,
                  owner_directive INTEGER DEFAULT 0, feats TEXT,
                  resolved INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS optb_update(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  domain_id INTEGER, target_id INTEGER, is_self INTEGER,
                  valence REAL, p1 REAL, p_info REAL, p2 REAL,
                  info_precision REAL, seq INTEGER,
                  owner_directive INTEGER DEFAULT 0, u REAL,
                  trained INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS optb_brace(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, ctx_id INTEGER,
                  domain_id INTEGER, valence REAL, stated_p REAL,
                  believed_p REAL, prep REAL, anxiety_pre REAL,
                  anxiety_post REAL, performance REAL, past_rate REAL,
                  owner_directive INTEGER DEFAULT 0, feats TEXT);
                CREATE TABLE IF NOT EXISTS optb_w(
                  head INTEGER, valence_sign INTEGER, name TEXT,
                  w REAL DEFAULT 0, n INTEGER DEFAULT 0,
                  PRIMARY KEY(head, valence_sign, name));
                CREATE TABLE IF NOT EXISTS optb_log(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, head INTEGER,
                  pred REAL, target REAL, err REAL, trained INTEGER,
                  owner_directive INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS optb_meta(
                  k TEXT PRIMARY KEY, v REAL DEFAULT 0);
                """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------- features / heads ----------
    def _ep_phi(self, feats, p_adj):
        f = feats or {}
        g = lambda k, d=0.0: float(f.get(k, d))
        return {"bias": 1.0,
                "desirability_abs": abs(g("desirability")),
                "control_c": g("control", 0.5) - 0.5,
                "stereotype_dist": g("stereotype_dist"),
                "experience": g("experience"),
                "log_time_feedback": g("log_time_feedback"),
                "accountability": g("accountability"),
                "self_info": g("self_info"), "other_info": g("other_info"),
                "rarity": _logit(p_adj) if p_adj is not None else 0.0,
                "directness": g("directness")}

    def _update_phi(self, g_fav, is_self, gap_abs, lp1, valence,
                    info_precision=0.5):
        tg = math.tanh(g_fav)
        isc = float(is_self) - 0.5
        return {"bias": 1.0, "tanh_g": tg, "is_self_c": isc,
                "tanh_g_x_self": tg * isc, "gap_abs_c": gap_abs - 1.0,
                # valence main effect only: valence*tanh(g) is exactly
                # collinear with tanh(g) at fixed valence sign and would
                # absorb the self/other interaction contrast
                "lp1": lp1, "valence": float(valence),
                "info_precision_c": float(info_precision) - 0.5}

    def _weights(self, c, head, vsign):
        return {r["name"]: r["w"] for r in c.execute(
            "SELECT name, w FROM optb_w WHERE head=? AND valence_sign=?",
            (head, vsign))}

    def _head_n(self, c, head, vsign):
        r = c.execute("SELECT v FROM optb_meta WHERE k=?",
                      (f"n:{head}:{vsign}",)).fetchone()
        return int(r["v"]) if r else 0

    @staticmethod
    def _score(w, phi):
        return sum(w.get(k, 0.0) * v for k, v in phi.items())

    def _predict(self, c, head, vsign, phi):
        return self._score(self._weights(c, head, vsign), phi)

    def _train(self, c, head, vsign, phi, target, owner):
        pred = self._predict(c, head, vsign, phi)
        c.execute("INSERT INTO optb_log(head,pred,target,err,trained,"
                  "owner_directive) VALUES (?,?,?,?,?,?)",
                  (head, pred, target, target - pred,
                   0 if owner else 1, int(bool(owner))))
        if owner:
            return pred
        n = self._head_n(c, head, vsign)
        # sqrt decay: 1/n decay shrinks interaction contrasts so the
        # self/other asymmetry separation cannot be represented
        eta = 3.0 / math.sqrt(5.0 + n)
        norm = 1.0 + sum(v * v for v in phi.values())
        err = target - pred
        w = self._weights(c, head, vsign)
        for k, v in phi.items():
            if v == 0.0:
                continue
            nw = _clip(w.get(k, 0.0) + eta * err * v / norm, -5.0, 5.0)
            c.execute("INSERT INTO optb_w(head,valence_sign,name,w,n) "
                      "VALUES (?,?,?,?,1) ON CONFLICT(head,valence_sign,name) "
                      "DO UPDATE SET w=excluded.w, n=n+1",
                      (head, vsign, k, nw))
        c.execute("INSERT INTO optb_meta(k,v) VALUES (?,1) "
                  "ON CONFLICT(k) DO UPDATE SET v=v+1",
                  (f"n:{head}:{vsign}",))
        return pred

    # ---------- episodes: absolute / comparative decomposition ----------
    def register_episode(self, ctx_id, domain_id, valence, p_self, p_other,
                         p_adj=None, p_base=None, direct_gap=None, seq=0,
                         feats=None, owner_directive=0):
        v = _sign(valence)
        A = O = C = D = None
        if p_adj is not None:
            A = v * (_logit(p_self) - _logit(p_adj))
            O = v * (_logit(p_other) - _logit(p_adj))
            C = v * (_logit(p_self) - _logit(p_other))
            assert abs(C - (A - O)) < 1e-12
            if direct_gap is not None:
                D = direct_gap - C
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO optb_ep(ctx_id,domain_id,valence,p_self,p_other,"
                "p_base,p_adj,direct_gap,seq,owner_directive,feats) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (ctx_id, domain_id, float(valence), float(p_self),
                 float(p_other), p_base, p_adj, direct_gap, int(seq),
                 int(owner_directive), json.dumps(feats or {})))
            ep_id = cur.lastrowid
            phi = self._ep_phi(feats, p_adj)
            if A is not None:
                self._train(c, 0, v, phi, A, owner_directive)
                self._train(c, 1, v, phi, O, owner_directive)
            if D is not None:
                self._train(c, 2, v, phi, D, owner_directive)
        return {"ep_id": ep_id, "A": A, "O": O, "C": C, "D": D,
                "trained": not bool(owner_directive)}

    def resolve_episode(self, ep_id, outcome_self):
        with self._lock, self._db() as c:
            c.execute("UPDATE optb_ep SET outcome_self=?, resolved=1 "
                      "WHERE ep_id=?", (float(outcome_self), int(ep_id)))
        return {"ep_id": ep_id, "resolved": True}

    def predict_episode(self, valence, p_adj, feats=None, owner_p=None):
        v = _sign(valence)
        phi = self._ep_phi(feats, p_adj)
        with self._lock, self._db() as c:
            A = self._predict(c, 0, v, phi)
            O = self._predict(c, 1, v, phi)
            D = self._predict(c, 2, v, phi)
        C = A - O
        implied_self = (_sigmoid(_logit(p_adj) + v * A)
                        if p_adj is not None and v else p_adj)
        implied_other = (_sigmoid(_logit(p_adj) + v * O)
                         if p_adj is not None and v else p_adj)
        return {"pred_A": A, "pred_O": O, "pred_C": C, "pred_D": D,
                "implied_p_self": implied_self,
                "implied_p_other": implied_other,
                "final_p_self": owner_p if owner_p is not None else implied_self,
                "owner_gate": owner_p is not None,
                "felt_optimism": False, "descriptive_only": True}

    # ---------- belief updating asymmetry ----------
    def record_update(self, ctx_id, domain_id, target_id, is_self, valence,
                      p1, p_info, p2, info_precision=0.5, seq=0,
                      owner_directive=0):
        v = _sign(valence)
        gap = _logit(p_info) - _logit(p1)
        g_fav = v * gap
        u = None
        if abs(gap) > 1e-9:
            u = (_logit(p2) - _logit(p1)) / gap
        with self._lock, self._db() as c:
            trained = 0
            if u is not None:
                phi = self._update_phi(g_fav, is_self, abs(gap), _logit(p1),
                                       float(valence), info_precision)
                self._train(c, 3, 0, phi, u, owner_directive)
                trained = 0 if owner_directive else 1
                if trained:
                    cell = ("neutral" if v == 0 else
                            "good" if g_fav > 0 else "bad")
                    for k in (f"support:{cell}",
                              "support:other" if not is_self else "support:self"):
                        c.execute("INSERT INTO optb_meta(k,v) VALUES (?,1) "
                                  "ON CONFLICT(k) DO UPDATE SET v=v+1", (k,))
            c.execute("INSERT INTO optb_update(ctx_id,domain_id,target_id,"
                      "is_self,valence,p1,p_info,p2,info_precision,seq,"
                      "owner_directive,u,trained) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (ctx_id, domain_id, target_id, int(is_self),
                       float(valence), float(p1), float(p_info), float(p2),
                       float(info_precision), int(seq), int(owner_directive),
                       u, trained))
        return {"u": u, "g_favourability": g_fav, "trained": bool(trained)}

    def predict_update(self, g_fav, is_self, gap_abs=1.0, lp1=0.0,
                       valence=-1.0, info_precision=0.5):
        phi = self._update_phi(g_fav, is_self, gap_abs, lp1, valence,
                               info_precision)
        with self._lock, self._db() as c:
            return {"pred_u": self._predict(c, 3, 0, phi),
                    "felt_optimism": False}

    def asymmetry_contrast(self, a=1.0, is_self=1, valence=-1.0):
        good = self.predict_update(a, is_self, gap_abs=a, valence=valence)
        bad = self.predict_update(-a, is_self, gap_abs=a, valence=valence)
        with self._lock, self._db() as c:
            support = {}
            for cell in ("good", "bad", "neutral", "self", "other"):
                r = c.execute("SELECT v FROM optb_meta WHERE k=?",
                              (f"support:{cell}",)).fetchone()
                support[cell] = int(r["v"]) if r else 0
        return {"pred_u_good": good["pred_u"], "pred_u_bad": bad["pred_u"],
                "contrast": good["pred_u"] - bad["pred_u"],
                "support": support,
                "supported": all(support[k] > 0
                                 for k in ("good", "bad", "neutral", "other")),
                "felt_optimism": False, "descriptive_only": True}

    # ---------- brace gap ----------
    def record_brace(self, ctx_id, domain_id, valence, stated_p, believed_p,
                     prep=None, anxiety_pre=None, anxiety_post=None,
                     performance=None, past_rate=None, feats=None,
                     owner_directive=0):
        v = _sign(valence)
        B = -v * (_logit(stated_p) - _logit(believed_p))
        with self._lock, self._db() as c:
            c.execute("INSERT INTO optb_brace(ctx_id,domain_id,valence,"
                      "stated_p,believed_p,prep,anxiety_pre,anxiety_post,"
                      "performance,past_rate,owner_directive,feats) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                      (ctx_id, domain_id, float(valence), float(stated_p),
                       float(believed_p), prep, anxiety_pre, anxiety_post,
                       performance, past_rate, int(owner_directive),
                       json.dumps(feats or {})))
            phi = self._ep_phi(feats, believed_p)
            self._train(c, 4, v, phi, B, owner_directive)
        return {"brace_gap_B": B, "trained": not bool(owner_directive),
                "label_claimed": False}

    def predict_brace(self, valence, believed_p, feats=None):
        v = _sign(valence)
        phi = self._ep_phi(feats, believed_p)
        with self._lock, self._db() as c:
            B = self._predict(c, 4, v, phi)
        return {"pred_brace_gap": B, "felt_pessimism": False,
                "label_claimed": False}

    # ---------- descriptive audits ----------
    def base_slopes(self):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT p_self, p_other, p_adj FROM optb_ep WHERE p_adj IS "
                "NOT NULL AND owner_directive=0").fetchall()
        def slope(key):
            xs = [_logit(r["p_adj"]) for r in rows]
            ys = [_logit(r[key]) for r in rows]
            if len(xs) < 2:
                return None
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            den = sum((x - mx) ** 2 for x in xs)
            if den == 0:
                return None
            return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
        return {"n": len(rows), "slope_self": slope("p_self"),
                "slope_other": slope("p_other")}

    def stats(self):
        with self._lock, self._db() as c:
            heads = {}
            for head, name in HEAD_NAMES.items():
                rows = c.execute(
                    "SELECT pred, target, trained, owner_directive FROM "
                    "optb_log WHERE head=?", (head,)).fetchall()
                trained = [r for r in rows if r["trained"]]
                heads[name] = {
                    "trained_n": len(trained),
                    "prequential_mae": (sum(abs(r["target"] - r["pred"])
                                            for r in trained) / len(trained)
                                        if trained else None),
                    "mean_target": (sum(r["target"] for r in trained)
                                    / len(trained) if trained else None),
                    "owner_excluded": sum(1 for r in rows
                                          if r["owner_directive"]),
                }
            eps = c.execute("SELECT COUNT(*) n FROM optb_ep").fetchone()
        return {"episodes": eps["n"], "heads": heads,
                "base_slopes": self.base_slopes(),
                "asymmetry": self.asymmetry_contrast(),
                "felt_optimism": False, "felt_pessimism": False,
                "diagnosis_claimed": False, "descriptive_only": True}
