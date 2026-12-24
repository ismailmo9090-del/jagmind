"""Helping / prosocial process layer: stages, modes, recipient, states.

Not another p_help utility (empathy.py owns concern/distress): this is
the process empathy collapses. Five sequential stages (notice ->
interpret -> responsibility -> know-how -> implement) as conditional
probabilities; helping is a conjunction, bottleneck is argmin stage,
different inhibitors act at different stages (pluralistic ignorance at
interpret, diffusion at responsibility -- bystanders enter only as
interactions with ambiguity/danger/known-competent others). Two-sided
cost ledger: cost of helping vs cost of not helping. Motive groups
(other-welfare, self-reward, escape, norm activation interaction,
kin/reciprocity Hamilton form r*b-c with learned sign, licensing
observed vs unobserved split, fatigue) reported with an
identifiability score from lived feature variation -- collinear
history returns motive unknown, never "altruistic". Mode choice:
dependency- vs autonomy-oriented help outcome heads (other gain,
autonomy, threat-to-self-esteem) learned; completeness x identity
centrality can learn to threaten. State dynamics: pay-it-forward chain
credit decaying per decision, exhaustion/exposure/satisfaction as
separate dose accumulators. Scope exponent alpha zero-start (number
insensitive until choices teach otherwise); identifiable-victim bonus
never baked in. Gates: deceptive/third-party-harm refuse, consent
refused blocks direct modes, owner veto locks acted=False, coerced
acts excluded from motive/satisfaction learning. No felt compassion
or pure altruism ever claimed.
"""
import json
import math
import sqlite3
import threading
import time

STAGE_FEATS = (
    ("salience", "hurry"),
    ("clarity", "others_passive", "danger"),
    ("uniqueness", "bystanders_x_ambiguity", "bystanders_x_danger",
     "known_competent"),
    ("competence_match",),
    ("audience", "risk"),
)
MODE_FEATS = ("completeness", "tool_transfer", "recipient_control",
              "directness", "visibility", "competence_match", "cost",
              "risk", "delay", "comp_x_centrality", "comp_x_closeness",
              "tool_x_control")
OUTCOME_HEADS = ("other_d", "autonomy_d", "threat_d", "self_d")


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


class HelpingMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS help_state(
              k TEXT PRIMARY KEY, v REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS help_weight(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS help_episode(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              recipient TEXT, context TEXT, acted INTEGER,
              stage_reached INTEGER, other_g REAL, self_g REAL,
              quality REAL);
            CREATE TABLE IF NOT EXISTS help_recipient(
              id TEXT PRIMARY KEY, n INTEGER DEFAULT 0,
              autonomy_ema REAL DEFAULT 0, threat_ema REAL DEFAULT 0);
            INSERT OR IGNORE INTO help_state(k,v) VALUES
              ('chain_credit',0),('exhaustion',0),('exposure',0),
              ('satisfaction',0),('scope_alpha',0),('decisions',0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _state(self, c, k):
        r = c.execute("SELECT v FROM help_state WHERE k=?", (k,)).fetchone()
        return r["v"] if r else 0.0

    def _set_state(self, c, k, v):
        c.execute("INSERT INTO help_state(k,v) VALUES(?,?) "
                  "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))

    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM help_weight WHERE head=?", (head,))}

    def _train_logistic(self, c, head, feats, label):
        w = self._weights(c, head)
        p = _sigmoid(sum(w.get(k, 0.0) * v for k, v in feats.items()))
        n = c.execute("SELECT COALESCE(MAX(n),0) n FROM help_weight "
                      "WHERE head=?", (head,)).fetchone()["n"]
        lr = 0.5 / math.sqrt(1.0 + n)
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            nw = max(-8.0, min(8.0, w.get(k, 0.0)
                               + lr * (label - p) * v / denom * 4.0))
            c.execute("INSERT INTO help_weight(head,feat,w,n) "
                      "VALUES(?,?,?,1) ON CONFLICT(head,feat) DO UPDATE "
                      "SET w=excluded.w, n=n+1", (head, k, nw))
        return p

    def _train_linear(self, c, head, feats, target):
        w = self._weights(c, head)
        pred = sum(w.get(k, 0.0) * v for k, v in feats.items())
        n = c.execute("SELECT COALESCE(MAX(n),0) n FROM help_weight "
                      "WHERE head=?", (head,)).fetchone()["n"]
        lr = 0.5 / math.sqrt(1.0 + n)
        denom = 1.0 + sum(v * v for v in feats.values())
        for k, v in feats.items():
            if v == 0.0:
                continue
            nw = max(-8.0, min(8.0, w.get(k, 0.0)
                               + lr * (target - pred) * v / denom * 4.0))
            c.execute("INSERT INTO help_weight(head,feat,w,n) "
                      "VALUES(?,?,?,1) ON CONFLICT(head,feat) DO UPDATE "
                      "SET w=excluded.w, n=n+1", (head, k, nw))
        return pred

    def _stage_feats(self, x):
        byst = x.get("bystanders", 0.0)
        vals = {
            "salience": x.get("salience", 0.0), "hurry": x.get("hurry", 0.0),
            "clarity": x.get("clarity", 0.0),
            "others_passive": x.get("others_passive", 0.0),
            "danger": x.get("danger", 0.0),
            "uniqueness": x.get("uniqueness", 0.0),
            "bystanders_x_ambiguity": byst * x.get("ambiguity", 0.0),
            "bystanders_x_danger": byst * x.get("danger", 0.0),
            "known_competent": x.get("known_competent", 0.0),
            "competence_match": x.get("competence_match", 0.0),
            "audience": x.get("audience", 0.0),
            "risk": x.get("risk", 0.0),
        }
        return [{k: vals[k] for k in feats} for feats in STAGE_FEATS]

    def _group_feats(self, c, x):
        need = x.get("need", 0.0)
        eff = x.get("efficacy", 0.0)
        return {
            "other": {
                "need_x_efficacy": need * eff,
                "proportion_met": x.get("proportion_met", 0.0),
                "identified_x_single": x.get("identified", 0.0)
                * (1.0 if x.get("n_victims", 1) <= 1 else 0.0),
                "identified_x_logN": x.get("identified", 0.0)
                * math.log1p(x.get("n_victims", 1)),
                "deliberation_x_identified": x.get("deliberation", 0.0)
                * x.get("identified", 0.0),
            },
            "self": {
                "reward": x.get("reward", 0.0),
                "praise_x_visibility": x.get("praise", 0.0)
                * x.get("visibility", 0.0),
                "mood_repair_alternative": x.get("mood_repair", 0.0),
            },
            "escape": {
                "distress_x_no_escape": x.get("distress", 0.0)
                * (1.0 - x.get("escape_ease", 0.0)),
                "already_helped": x.get("already_helped", 0.0),
            },
            "norm": {
                "awareness_x_resp_x_eff": x.get("awareness", 0.0)
                * x.get("responsibility", 0.0) * eff,
                "blame_if_inactive": x.get("blame", 0.0),
            },
            "kin_recip": {
                "hamilton_rb_c": x.get("relatedness", 0.0)
                * x.get("benefit", 0.0) - x.get("cost_help", 0.0),
                "ledger_balance": x.get("ledger_balance", 0.0),
                "reputation": x.get("reputation", 0.0),
                "chain_credit": self._state(c, "chain_credit")
                * (1.0 if x.get("recipient_is_benefactor", 0.0) == 0
                   else 0.0),
            },
            "licensing": {
                "credit_x_observed": x.get("prior_credit", 0.0)
                * x.get("prior_observed", 0.0),
                "credit_x_unobserved": x.get("prior_credit", 0.0)
                * (1.0 - x.get("prior_observed", 0.0)),
                "credit_x_identity": x.get("prior_credit", 0.0)
                * x.get("identity_salience", 0.0),
            },
            "fatigue": {
                "exhaustion": self._state(c, "exhaustion"),
                "exposure": self._state(c, "exposure"),
                "satisfaction": self._state(c, "satisfaction"),
            },
            "cost": {
                "cost_not_help": x.get("cost_not_help", 0.0),
                "cost_help": x.get("cost_help", 0.0),
            },
        }

    def _mode_feats(self, mode, x):
        f = {k: float(mode.get(k, 0.0)) for k in MODE_FEATS[:9]}
        f["comp_x_centrality"] = f["completeness"] \
            * x.get("identity_centrality", 0.0)
        f["comp_x_closeness"] = f["completeness"] * x.get("closeness", 0.0)
        f["tool_x_control"] = f["tool_transfer"] * f["recipient_control"]
        return f

    def assess(self, recipient, context, modes=None, trade_off=None, **x):
        with self._lock, self._db() as c:
            stage_p = []
            for i, feats in enumerate(self._stage_feats(x)):
                w = self._weights(c, f"stage{i}")
                stage_p.append(_sigmoid(sum(w.get(k, 0.0) * v
                                            for k, v in feats.items())))
            reach = 1.0
            for p in stage_p:
                reach *= p
            groups = self._group_feats(c, x)
            w = self._weights(c, "acted")
            contributions = {}
            logit = 0.0
            for gname, feats in groups.items():
                contrib = sum(w.get(f"{gname}:{k}", 0.0) * v
                              for k, v in feats.items())
                contributions[gname] = contrib
                logit += contrib
            p_acted = _sigmoid(logit)
            # identifiability from lived group variation
            rows = c.execute("SELECT other_g, self_g FROM help_episode") \
                .fetchall()
            if len(rows) >= 2:
                diffs = [r["other_g"] - r["self_g"] for r in rows]
                mean_d = sum(diffs) / len(diffs)
                var_d = sum((d - mean_d) ** 2 for d in diffs) / len(diffs)
                var_o = sum(r["other_g"] ** 2 for r in rows) / len(rows)
                var_s = sum(r["self_g"] ** 2 for r in rows) / len(rows)
                ident = var_d / (var_o + var_s + 1e-9)
            else:
                ident = 0.0
            refuse = x.get("deceptive", 0.0) > 0 \
                or x.get("third_party_harm", 0.0) > 0
            owner_veto = x.get("owner_veto", 0.0) > 0
            consent_block = x.get("consent_refused", 0.0) > 0 \
                and x.get("imminent_harm", 0.0) <= 0
            trade = trade_off or {"other_d": 1.0, "autonomy_d": 1.0,
                                  "threat_d": -1.0, "self_d": 0.0}
            mode_scores = []
            for mode in modes or []:
                feats = self._mode_feats(mode, x)
                preds = {}
                for head in OUTCOME_HEADS:
                    hw = self._weights(c, head)
                    preds[head] = sum(hw.get(k, 0.0) * v
                                      for k, v in feats.items())
                score = sum(trade.get(h, 0.0) * preds[h]
                            for h in OUTCOME_HEADS)
                blocked = consent_block and mode.get("directness", 0.0) > 0.5
                mode_scores.append({"mode": mode, "score": score,
                                    "predicted": preds,
                                    "blocked": bool(blocked or refuse)})
            mode_scores.sort(key=lambda m: -m["score"])
            return {
                "stage_p": stage_p, "reach": reach,
                "bottleneck": min(range(5), key=lambda i: stage_p[i]),
                "latency_proxy": sum(-math.log(max(1e-9, p))
                                     for p in stage_p),
                "p_acted": 0.0 if (refuse or owner_veto) else p_acted,
                "acted": False if (refuse or owner_veto) else None,
                "refused": bool(refuse), "owner_veto": bool(owner_veto),
                "group_contributions": contributions,
                "identifiability": ident,
                "motive": "unknown" if ident < 0.05 else "identifiable",
                "mode_scores": mode_scores,
                "chain_credit": self._state(c, "chain_credit"),
                "felt_compassion_claimed": False,
                "pure_altruism_claimed": False,
            }

    def record(self, recipient, context, acted, stage_reached=None,
               mode=None, outcomes=None, received_help=0.0, coerced=0.0,
               workload=0.0, unresolved_suffering=0.0,
               effective_relief=0.0, quality=None, ts=None, **x):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            if stage_reached is not None:
                for i, feats in enumerate(self._stage_feats(x)):
                    label = 1.0 if i < stage_reached else 0.0
                    if i <= stage_reached or not acted:
                        self._train_logistic(c, f"stage{i}", feats, label)
            groups = self._group_feats(c, x)
            flat = {f"{g}:{k}": v for g, feats in groups.items()
                    for k, v in feats.items()}
            other_g = sum(groups["other"].values())
            self_g = sum(groups["self"].values())
            if not coerced:
                self._train_logistic(c, "acted", flat,
                                     1.0 if acted else 0.0)
            if mode is not None and outcomes:
                feats = self._mode_feats(mode, x)
                for head in OUTCOME_HEADS:
                    if head in outcomes:
                        self._train_linear(c, head, feats, outcomes[head])
                r = c.execute("SELECT * FROM help_recipient WHERE id=?",
                              (str(recipient),)).fetchone()
                if r is None:
                    c.execute("INSERT INTO help_recipient VALUES(?,1,?,?)",
                              (str(recipient),
                               outcomes.get("autonomy_d", 0.0),
                               outcomes.get("threat_d", 0.0)))
                else:
                    c.execute("UPDATE help_recipient SET n=n+1, "
                              "autonomy_ema=0.8*autonomy_ema+0.2*?, "
                              "threat_ema=0.8*threat_ema+0.2*? WHERE id=?",
                              (outcomes.get("autonomy_d", 0.0),
                               outcomes.get("threat_d", 0.0),
                               str(recipient)))
            # state dynamics: chain decays per decision, doses separate
            chain = self._state(c, "chain_credit") * 0.9 + received_help
            self._set_state(c, "chain_credit", chain)
            self._set_state(c, "exhaustion",
                            self._state(c, "exhaustion") + workload)
            self._set_state(c, "exposure",
                            self._state(c, "exposure")
                            + unresolved_suffering)
            if not coerced:
                self._set_state(c, "satisfaction",
                                self._state(c, "satisfaction")
                                + effective_relief)
            self._set_state(c, "decisions",
                            self._state(c, "decisions") + 1)
            c.execute("INSERT INTO help_episode(ts,recipient,context,acted,"
                      "stage_reached,other_g,self_g,quality) "
                      "VALUES(?,?,?,?,?,?,?,?)",
                      (ts, str(recipient), str(context),
                       1 if acted else 0, stage_reached, other_g, self_g,
                       quality))
            return {"recorded": True, "chain_credit": chain}

    def tick(self, dt, recovery=0.0):
        with self._lock, self._db() as c:
            decay = math.exp(-0.01 * max(0.0, dt))
            self._set_state(c, "chain_credit",
                            self._state(c, "chain_credit") * decay)
            for k in ("exhaustion", "exposure"):
                self._set_state(c, k, max(0.0, self._state(c, k) * decay
                                          - recovery))
            return {"chain_credit": self._state(c, "chain_credit")}

    def scope_value(self, n):
        with self._lock, self._db() as c:
            alpha = self._state(c, "scope_alpha")
            return float(n) ** alpha if n > 0 else 0.0

    def observe_scope_choice(self, n_small, n_large, chose_large):
        with self._lock, self._db() as c:
            alpha = self._state(c, "scope_alpha")
            ratio = math.log(max(1.0, n_large) / max(1.0, n_small))
            p = _sigmoid(alpha * ratio)
            alpha += 0.1 * ((1.0 if chose_large else 0.0) - p) * ratio
            self._set_state(c, "scope_alpha", alpha)
            return {"scope_alpha": alpha}

    def stats(self):
        with self._lock, self._db() as c:
            eps = c.execute("SELECT COUNT(*) n, SUM(acted) a FROM "
                            "help_episode").fetchone()
            return {"episodes": eps["n"], "acted": eps["a"] or 0,
                    "chain_credit": round(self._state(c, "chain_credit"), 4),
                    "exhaustion": round(self._state(c, "exhaustion"), 4),
                    "exposure": round(self._state(c, "exposure"), 4),
                    "satisfaction": round(self._state(c, "satisfaction"), 4),
                    "scope_alpha": round(self._state(c, "scope_alpha"), 4),
                    "felt_compassion_claimed": False,
                    "pure_altruism_claimed": False}
