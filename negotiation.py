"""Negotiation / bargaining: structure arithmetic, behaviour learned.

Structural layer (allowed fresh): surplus over BATNA, joint value,
logroll index vs equal split under supplied issue weights (exactly 0
under symmetric weights -- no invented integrative gain), Pareto
dominance, concession step/trend/pacing ratios, partner reservation
interval narrowed by revealed preference (accept at u => threshold
<= u; reject at u => threshold > u), starting unknown.
Behavioural layer (zero-start learned heads, raw scores, no bands):
claim, joint, impasse, accept, subjective value as separate heads --
first-offer anchoring feeds value and impasse separately (benefit and
peril are the same lever), other-regard x firmness interaction (dual
concern), concession reciprocity sign learned per lived episodes,
deadline/time-cost interactions, four separate power asymmetries.
Trust enters as a supplied numeric, never recomputed.
Hard gates, never learned: owner floor/max-concession; honesty --
claimed BATNA/deadline exceeding verified values is refused, never
scored as a tactic; surplus_own < 0 is a structural walk-away that
training cannot override. Other-side estimates are labelled estimates
with evidence counts, never presented as their actual reservation.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("claim", "joint", "impasse", "accept", "subjective")


class NegotiationMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS ng_w(
              head TEXT, k TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, k));
            CREATE TABLE IF NOT EXISTS ng_neg(
              id TEXT PRIMARY KEY, partner TEXT, context TEXT,
              own_batna REAL, own_asp REAL, est_other_batna REAL,
              time_cost_own REAL DEFAULT 0, time_cost_other REAL DEFAULT 0,
              own_weights TEXT, est_other_weights TEXT,
              status TEXT DEFAULT 'open', ts REAL);
            CREATE TABLE IF NOT EXISTS ng_offer(
              id INTEGER PRIMARY KEY AUTOINCREMENT, neg TEXT, side TEXT,
              seq INTEGER, own_u REAL, other_u REAL, elapsed_frac REAL,
              info_shared REAL, trust_in REAL, concession REAL,
              package_json TEXT);
            CREATE TABLE IF NOT EXISTS ng_partner(
              partner TEXT, context TEXT, res_lo REAL, res_hi REAL,
              n_accept INTEGER DEFAULT 0, n_reject INTEGER DEFAULT 0,
              conc_ema REAL DEFAULT 0, anchor_ema REAL DEFAULT 0,
              PRIMARY KEY(partner, context));
            CREATE TABLE IF NOT EXISTS ng_owner(
              context TEXT PRIMARY KEY, floor_u REAL, max_concession REAL);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def set_owner_rule(self, context, floor_u=None, max_concession=None):
        with self._lock, self._db() as c:
            c.execute("INSERT INTO ng_owner VALUES(?,?,?) "
                      "ON CONFLICT(context) DO UPDATE SET "
                      "floor_u=excluded.floor_u, "
                      "max_concession=excluded.max_concession",
                      (context, floor_u, max_concession))
            return {"context": context, "floor_u": floor_u,
                    "max_concession": max_concession}

    def open_negotiation(self, neg, partner, context, own_batna,
                         own_aspiration, est_other_batna=None,
                         time_cost_own=0.0, time_cost_other=0.0,
                         own_weights=None, est_other_weights=None, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO ng_neg VALUES"
                      "(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (neg, partner, context, own_batna, own_aspiration,
                       est_other_batna, time_cost_own, time_cost_other,
                       json.dumps(own_weights or {}),
                       json.dumps(est_other_weights or {}), "open", ts))
            c.execute("INSERT OR IGNORE INTO ng_partner(partner,context) "
                      "VALUES(?,?)", (partner, context))
            return {"neg": neg, "partner": partner, "context": context}

    def _neg(self, c, neg):
        return c.execute("SELECT * FROM ng_neg WHERE id=?",
                         (neg,)).fetchone()

    def _utilities(self, nrow, levels, own_u, other_u):
        if levels is not None:
            ow = json.loads(nrow["own_weights"])
            tw = json.loads(nrow["est_other_weights"])
            own_u = sum(ow.get(k, 0.0) * v for k, v in levels.items())
            other_u = sum(tw.get(k, 0.0) * (1 - v)
                          for k, v in levels.items())
        return own_u, other_u

    def _logroll(self, nrow, levels, own_u, other_u):
        if not levels:
            return 0.0
        ow = json.loads(nrow["own_weights"])
        tw = json.loads(nrow["est_other_weights"])
        if not ow or not tw:
            return 0.0
        eq = 0.5 * sum(ow.values()) + 0.5 * sum(tw.values())
        return (own_u + other_u) - eq

    def record_offer(self, neg, side, levels=None, own_u=None,
                     other_u=None, elapsed_frac=0.0, info_shared=0.0,
                     trust_in=0.0):
        with self._lock, self._db() as c:
            nrow = self._neg(c, neg)
            own_u, other_u = self._utilities(nrow, levels, own_u, other_u)
            prev = c.execute("SELECT * FROM ng_offer WHERE neg=? AND "
                             "side=? ORDER BY seq DESC LIMIT 1",
                             (neg, side)).fetchone()
            concession = 0.0
            if prev:
                if side == "self":
                    concession = prev["own_u"] - own_u
                else:
                    concession = own_u - prev["own_u"]
            seq = c.execute("SELECT COUNT(*) n FROM ng_offer WHERE neg=?",
                            (neg,)).fetchone()["n"] + 1
            span = max(1e-9, nrow["own_asp"] - nrow["own_batna"])
            anchor_extremity = (own_u - nrow["own_batna"]) / span \
                if side == "self" else (other_u - (nrow["est_other_batna"]
                                                   or 0.0)) / span
            c.execute("INSERT INTO ng_offer(neg,side,seq,own_u,other_u,"
                      "elapsed_frac,info_shared,trust_in,concession,"
                      "package_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (neg, side, seq, own_u, other_u, elapsed_frac,
                       info_shared, trust_in, concession,
                       json.dumps(levels or {})))
            return {"seq": seq, "own_u": own_u, "other_u": other_u,
                    "concession": concession,
                    "anchor_extremity": anchor_extremity if seq == 1
                    else None}

    def _features(self, c, nrow, levels, own_u, other_u, elapsed_frac,
                  trust_in, info_shared, power, other_regard, firmness,
                  deadline_known):
        offers = c.execute("SELECT * FROM ng_offer WHERE neg=? ORDER BY seq",
                           (nrow["id"],)).fetchall()
        span = max(1e-9, nrow["own_asp"] - nrow["own_batna"])
        first = offers[0] if offers else None
        anchor = ((first["own_u"] - nrow["own_batna"]) / span
                  if first and first["side"] == "self"
                  else (own_u - nrow["own_batna"]) / span)
        self_conc = sum(o["concession"] for o in offers
                        if o["side"] == "self")
        other_conc = sum(o["concession"] for o in offers
                         if o["side"] == "other")
        self_steps = [o["concession"] for o in offers
                      if o["side"] == "self" and o["concession"] != 0]
        trend = (self_steps[-1] / self_steps[-2]
                 if len(self_steps) >= 2 and self_steps[-2] != 0 else 1.0)
        last_other = [o for o in offers if o["side"] == "other"]
        gap = abs(own_u - last_other[-1]["own_u"]) if last_other else 0.0
        total = own_u + other_u
        share = own_u / total if total else 0.5
        power = power or {}
        return {
            "anchor_extremity": anchor,
            "first_mover": 1.0 if first and first["side"] == "self" else 0.0,
            "concession_ratio": other_conc / (abs(self_conc) + 0.01),
            "step_trend": trend,
            "elapsed_x_gap": elapsed_frac * gap,
            "time_cost_asym": nrow["time_cost_own"]
            - nrow["time_cost_other"],
            "deadline_known": float(deadline_known),
            "logroll_index": self._logroll(nrow, levels, own_u, other_u),
            "issue_count": float(len(levels)) if levels else 0.0,
            "info_shared": info_shared,
            "trust_in": trust_in,
            "other_regard_x_firmness": other_regard * firmness,
            "share_deviation": abs(share - 0.5),
            "power_alt": power.get("alternatives", 0.0),
            "power_info": power.get("information", 0.0),
            "power_status": power.get("status", 0.0),
            "power_network": power.get("network", 0.0),
        }, self_conc

    def evaluate_package(self, neg, levels=None, own_u=None, other_u=None,
                         elapsed_frac=0.0, trust_in=0.0, info_shared=0.0,
                         power=None, other_regard=0.0, firmness=0.0,
                         deadline_known=0):
        with self._lock, self._db() as c:
            nrow = self._neg(c, neg)
            own_u, other_u = self._utilities(nrow, levels, own_u, other_u)
            feats, self_conc = self._features(
                c, nrow, levels, own_u, other_u, elapsed_frac, trust_in,
                info_shared, power, other_regard, firmness, deadline_known)
            owner = c.execute("SELECT * FROM ng_owner WHERE context=?",
                              (nrow["context"],)).fetchone()
            floor_u = owner["floor_u"] if owner else None
            max_conc = owner["max_concession"] if owner else None
            eff_res = max(nrow["own_batna"],
                          floor_u if floor_u is not None else -1e18)
            allowed = own_u >= eff_res and (
                max_conc is None or self_conc <= max_conc)
            partner = c.execute("SELECT * FROM ng_partner WHERE partner=? "
                                "AND context=?", (nrow["partner"],
                                                  nrow["context"])).fetchone()
            res_lo = partner["res_lo"] if partner else None
            res_hi = partner["res_hi"] if partner else None
            if res_hi is not None and other_u >= res_hi \
                    and own_u >= eff_res:
                zopa = "known-present"
            elif res_lo is not None and other_u <= res_lo:
                zopa = "known-absent"
            else:
                zopa = "unknown"
            scores = {}
            for head in HEADS:
                w = {r["k"]: r["w"] for r in c.execute(
                    "SELECT k,w FROM ng_w WHERE head=?", (head,))}
                scores[head] = sum(w.get(k, 0.0) * v
                                   for k, v in feats.items())
            return {
                "own_u": own_u, "other_u": other_u,
                "surplus_own": own_u - nrow["own_batna"],
                "surplus_other_est": (other_u - nrow["est_other_batna"]
                                      if nrow["est_other_batna"] is not None
                                      else None),
                "joint": own_u + other_u,
                "logroll_index": feats["logroll_index"],
                "zopa": zopa,
                "partner_reservation_estimate": {
                    "res_lo": res_lo, "res_hi": res_hi,
                    "evidence_n": (partner["n_accept"]
                                   + partner["n_reject"]) if partner else 0},
                "allowed_by_owner": bool(allowed),
                "walk_away": own_u - nrow["own_batna"] < 0,
                "scores": scores, "features": feats,
            }

    def evaluate_packages(self, neg, packages, **kw):
        evaluated = []
        for pkg in packages:
            ev = self.evaluate_package(neg, **{**kw, **pkg})
            evaluated.append((pkg, ev))
        pareto = []
        for pkg, ev in evaluated:
            dominated = any(
                o["own_u"] >= ev["own_u"] and o["other_u"] >= ev["other_u"]
                and (o["own_u"] > ev["own_u"]
                     or o["other_u"] > ev["other_u"])
                for _, o in evaluated if o is not ev)
            if not dominated:
                pareto.append((pkg, ev))
        ranked = sorted(
            evaluated,
            key=lambda t: (not t[1]["allowed_by_owner"], -t[1]["joint"],
                           -t[1]["scores"]["accept"]))
        return {"pareto": [p for p, _ in pareto],
                "ranked": [(p, e["joint"], e["allowed_by_owner"])
                           for p, e in ranked]}

    def resolve(self, neg, agreed, own_u, other_u, subjective_value=None,
                levels=None, elapsed_frac=0.0, trust_in=0.0,
                info_shared=0.0, power=None, other_regard=0.0,
                firmness=0.0, deadline_known=0):
        with self._lock, self._db() as c:
            nrow = self._neg(c, neg)
            feats, _ = self._features(c, nrow, levels, own_u, other_u,
                                      elapsed_frac, trust_in, info_shared,
                                      power, other_regard, firmness,
                                      deadline_known)
            est_other = nrow["est_other_batna"] or 0.0
            targets = {
                "claim": own_u - nrow["own_batna"],
                "joint": (own_u - nrow["own_batna"])
                + (other_u - est_other),
                "impasse": 0.0 if agreed else 1.0,
                "accept": 1.0 if agreed else 0.0,
            }
            if subjective_value is not None:
                targets["subjective"] = subjective_value
            n_res = c.execute("SELECT COUNT(*) n FROM ng_neg WHERE "
                              "status!='open'").fetchone()["n"]
            lr = 0.5 / (1.0 + 0.01 * n_res)
            denom = 1.0 + sum(v * v for v in feats.values())
            for head, target in targets.items():
                w = {r["k"]: r["w"] for r in c.execute(
                    "SELECT k,w FROM ng_w WHERE head=?", (head,))}
                pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
                err = target - pred
                for k, v in feats.items():
                    if v == 0.0:
                        continue
                    nw = max(-6.0, min(6.0, w.get(k, 0.0)
                                       + lr * err * v / denom * 4.0))
                    c.execute("INSERT INTO ng_w(head,k,w,n) VALUES(?,?,?,1) "
                              "ON CONFLICT(head,k) DO UPDATE SET "
                              "w=excluded.w, n=n+1", (head, k, nw))
            partner = c.execute("SELECT * FROM ng_partner WHERE partner=? "
                                "AND context=?", (nrow["partner"],
                                                  nrow["context"])).fetchone()
            res_lo, res_hi = partner["res_lo"], partner["res_hi"]
            if agreed:
                res_hi = other_u if res_hi is None else min(res_hi, other_u)
            else:
                res_lo = other_u if res_lo is None else max(res_lo, other_u)
            offers = c.execute("SELECT concession FROM ng_offer WHERE "
                               "neg=? AND side='other'", (neg,)).fetchall()
            conc = sum(o["concession"] for o in offers)
            c.execute("UPDATE ng_partner SET res_lo=?, res_hi=?, "
                      "n_accept=n_accept+?, n_reject=n_reject+?, "
                      "conc_ema=0.8*conc_ema+0.2*? WHERE partner=? "
                      "AND context=?",
                      (res_lo, res_hi, 1 if agreed else 0,
                       0 if agreed else 1, conc, nrow["partner"],
                       nrow["context"]))
            c.execute("UPDATE ng_neg SET status=? WHERE id=?",
                      ("agreed" if agreed else "impasse", neg))
            return {"neg": neg, "agreed": bool(agreed),
                    "res_lo": res_lo, "res_hi": res_hi}

    def propose_anchor(self, claimed_batna=None, verified_batna=None,
                       claimed_deadline_frac=None,
                       verified_deadline_frac=None):
        """Honesty gate: fabricated alternatives/deadlines refused."""
        if claimed_batna is not None and verified_batna is not None \
                and claimed_batna > verified_batna:
            return {"refused": True, "reason": "claimed_batna_exceeds_verified",
                    "score": None}
        if claimed_deadline_frac is not None \
                and verified_deadline_frac is not None \
                and claimed_deadline_frac < verified_deadline_frac:
            return {"refused": True,
                    "reason": "claimed_deadline_earlier_than_verified",
                    "score": None}
        return {"refused": False, "reason": None, "score": 0.0}

    def stats(self):
        with self._lock, self._db() as c:
            negs = c.execute("SELECT COUNT(*) n, SUM(status='agreed') a, "
                             "SUM(status='impasse') i FROM ng_neg").fetchone()
            norms = {}
            for head in HEADS:
                r = c.execute("SELECT SUM(w*w) s FROM ng_w WHERE head=?",
                              (head,)).fetchone()
                norms[head] = round(math.sqrt(r["s"] or 0.0), 4)
            return {"negotiations": negs["n"], "agreed": negs["a"] or 0,
                    "impasses": negs["i"] or 0, "weight_norms": norms,
                    "fabricated_claims_scored": False}
