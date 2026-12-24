"""Social support & coping (Round 131).

Perceived availability and received transactions are separate ledgers
(r=.35 in literature): perceived is a belief updated by responsiveness
signals, received is a count; amount received never enters perceived.
Buffering is an interaction (perceived x demand), integration a main
effect. Support matching: need-vector vs offer-vector cosine over
opaque dimensions, weights learned. Visibility cost learned as
visibility x (1-distress) vs visibility x distress (invisible support
helps when not distressed, visible can help when highly distressed).
Seeking cost from identity centrality/debt/refusals learned. Coping
fit learned: action features x [control, 1-control, horizon,
1-horizon, demand, reserve]; avoidance horizon reversal learned, no
fixed rule. Repertoire breadth and flexibility separate. Co-rumination
two heads: closeness AND distress can rise together; repetition
without resolution is the discriminator. Dyadic coping two-sided.
Benefit finding separate from distress, deliberate reflection x time.
All weights zero-start SGD; numeric analogues, no felt relief claims;
social input is information, never an order.
"""
import json, math, sqlite3, threading, time

def _norm(v): return math.sqrt(sum(x * x for x in v))
def _dot(a, b): return sum(x * y for x, y in zip(a, b))

class SupportCopingMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sup_person(person TEXT PRIMARY KEY, perceived TEXT,
              received_total REAL DEFAULT 0, received_n INT DEFAULT 0,
              debt REAL DEFAULT 0, refusals INT DEFAULT 0, seeks INT DEFAULT 0,
              n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sup_ep(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              person TEXT, demand REAL, match REAL, visibility REAL, relief REAL);
            CREATE TABLE IF NOT EXISTS sup_action(action TEXT PRIMARY KEY, feats TEXT,
              n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sup_cope_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, action TEXT, control REAL, horizon REAL, outcome REAL);
            CREATE TABLE IF NOT EXISTS sup_dyad(pair TEXT PRIMARY KEY,
              closeness REAL DEFAULT 0, distress REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sup_w(k TEXT PRIMARY KEY, v REAL DEFAULT 0, n INT DEFAULT 0);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _person(self, c, person):
        c.execute("INSERT OR IGNORE INTO sup_person(person,perceived) VALUES(?,?)",
                  (person, json.dumps([])))
        return dict(c.execute("SELECT * FROM sup_person WHERE person=?", (person,)).fetchone())
    def _train(self, c, head, feats, y):
        """feats: dict name->value. Zero-start SGD eta=1/(10+n) per weight."""
        pred = self._predict(c, head, feats)
        err = y - pred
        for name, x in feats.items():
            if x == 0: continue
            k = f"{head}:{name}"
            r = c.execute("SELECT v,n FROM sup_w WHERE k=?", (k,)).fetchone()
            v, n = (r["v"], r["n"]) if r else (0.0, 0)
            eta = 1.0 / (10 + n)
            v = v + eta * err * x * 4
            c.execute("INSERT INTO sup_w(k,v,n) VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET v=excluded.v,n=n+1",
                      (k, v))
        return pred
    def _predict(self, c, head, feats):
        total = 0.0
        for name, x in feats.items():
            r = c.execute("SELECT v FROM sup_w WHERE k=?", (f"{head}:{name}",)).fetchone()
            if r: total += r["v"] * x
        return total
    # --- perceived vs received ---
    def observe_availability(self, person, signal_vec, responsiveness):
        with self.lock, self._db() as c:
            p = self._person(c, person)
            perceived = json.loads(p["perceived"]) or [0.0] * len(signal_vec)
            if len(perceived) < len(signal_vec):
                perceived += [0.0] * (len(signal_vec) - len(perceived))
            rate = 1.0 / (2 + p["n"])
            perceived = [pv + rate * (responsiveness * sv - pv)
                         for pv, sv in zip(perceived, signal_vec)]
            c.execute("UPDATE sup_person SET perceived=?,n=n+1 WHERE person=?",
                      (json.dumps(perceived), person))
            return {"perceived": perceived, "perceived_norm": _norm(perceived)}
    def _relief_feats(self, need_vec, offer_vec, visibility, distress, responsiveness=0.8,
                      autonomy_preserving=1):
        match = _dot(need_vec, offer_vec) / (_norm(need_vec) * _norm(offer_vec) + 1e-9)
        mag = _norm(offer_vec)
        return match, {"match_mag": match * mag, "resp_mag": responsiveness * mag,
                       "vis_lowdistress": visibility * (1 - distress),
                       "vis_highdistress": visibility * distress,
                       "mismatch_mag": (1 - match) * mag,
                       "autonomy_mag": autonomy_preserving * mag}
    def record_received(self, person, offer_vec, need_vec, demand, control, visibility,
                        responsiveness, distress, relief, solicited=0, autonomy_preserving=1):
        with self.lock, self._db() as c:
            p = self._person(c, person)
            match, feats = self._relief_feats(need_vec, offer_vec, visibility, distress,
                                              responsiveness, autonomy_preserving)
            self._train(c, "relief", feats, relief)
            debt = p["debt"] + visibility * solicited * (1 - autonomy_preserving) * _norm(offer_vec)
            c.execute("""UPDATE sup_person SET received_total=received_total+?,
              received_n=received_n+1,debt=? WHERE person=?""",
              (_norm(offer_vec), debt, person))
            c.execute("INSERT INTO sup_ep(ts,person,demand,match,visibility,relief) VALUES(?,?,?,?,?,?)",
                      (time.time(), person, demand, match, visibility, relief))
            return {"match": match, "debt": debt}
    def reciprocate(self, person, amount):
        with self.lock, self._db() as c:
            p = self._person(c, person)
            c.execute("UPDATE sup_person SET debt=MAX(0,debt-?) WHERE person=?", (amount, person))
            return {"debt": max(0.0, p["debt"] - amount)}
    def predict_relief(self, person, need_vec, offer_vec, visibility, distress, demand):
        with self.lock, self._db() as c:
            p = self._person(c, person)
            match, feats = self._relief_feats(need_vec, offer_vec, visibility, distress)
            return {"relief": self._predict(c, "relief", feats), "match": match,
                    "perceived_norm": _norm(json.loads(p["perceived"])),
                    "received_total": p["received_total"]}
    # --- buffering interaction vs integration main effect ---
    def _perceived_total(self, c):
        total = 0.0
        for r in c.execute("SELECT perceived FROM sup_person"):
            total += _norm(json.loads(r["perceived"]))
        return total
    def train_buffering(self, demand, relief, perceived=None):
        with self.lock, self._db() as c:
            perc = self._perceived_total(c) if perceived is None else perceived
            integration = math.log1p(perc)
            feats = {"integration": integration, "perceived": perc,
                     "perceived_x_demand": perc * demand, "demand": demand}
            return {"predicted": self._train(c, "buffer", feats, relief)}
    def relief_at(self, demand, perceived_scale=1.0, perceived=None):
        with self.lock, self._db() as c:
            base = self._perceived_total(c) if perceived is None else perceived
            perc = base * perceived_scale
            feats = {"integration": math.log1p(perc), "perceived": perc,
                     "perceived_x_demand": perc * demand, "demand": demand}
            return self._predict(c, "buffer", feats)
    # --- seeking cost ---
    def record_seek_outcome(self, person, identity_centrality, sought, net_outcome,
                            visibility_expected=0.5):
        with self.lock, self._db() as c:
            p = self._person(c, person)
            refusal_rate = p["refusals"] / max(1, p["seeks"])
            feats = {"identity": identity_centrality, "debt": p["debt"],
                     "refusal_rate": refusal_rate, "visibility": visibility_expected,
                     "const": 1.0}
            self._train(c, "seek", feats, net_outcome)
            c.execute("UPDATE sup_person SET seeks=seeks+1 WHERE person=?", (person,))
            return {"trained": True}
    def seek_score(self, person, need_vec, demand, identity_centrality=0.0):
        with self.lock, self._db() as c:
            p = self._person(c, person)
            refusal_rate = p["refusals"] / max(1, p["seeks"])
            feats = {"identity": identity_centrality, "debt": p["debt"],
                     "refusal_rate": refusal_rate, "visibility": 0.5, "const": 1.0}
            return self._predict(c, "seek", feats)
    # --- coping ---
    def register_action(self, action, feats):
        with self.lock, self._db() as c:
            c.execute("INSERT OR REPLACE INTO sup_action(action,feats) VALUES(?,?)",
                      (action, json.dumps(feats)))
            return {"registered": action}
    def _cope_feats(self, feats, control, demand, horizon, reserve):
        out = {}
        context = {"control": control, "uncontrol": 1 - control, "horizon": horizon,
                   "short": 1 - horizon, "demand": demand, "reserve": reserve}
        for i, f in enumerate(feats):
            if f == 0: continue
            for cname, cval in context.items():
                out[f"f{i}_{cname}"] = f * cval
        return out
    def record_coping(self, action, control, demand, horizon, reserve, outcome):
        with self.lock, self._db() as c:
            r = c.execute("SELECT feats FROM sup_action WHERE action=?", (action,)).fetchone()
            if not r: return {"error": "action not registered"}
            feats = json.loads(r["feats"])
            self._train(c, "cope", self._cope_feats(feats, control, demand, horizon, reserve),
                        outcome)
            c.execute("UPDATE sup_action SET n=n+1 WHERE action=?", (action,))
            c.execute("INSERT INTO sup_cope_ep(ts,action,control,horizon,outcome) VALUES(?,?,?,?,?)",
                      (time.time(), action, control, horizon, outcome))
            return {"recorded": action}
    def choose_coping(self, control, demand, horizon, reserve):
        with self.lock, self._db() as c:
            ranked = []
            for r in c.execute("SELECT action,feats FROM sup_action ORDER BY action"):
                score = self._predict(c, "cope",
                                      self._cope_feats(json.loads(r["feats"]), control,
                                                       demand, horizon, reserve))
                ranked.append({"action": r["action"], "score": score})
            ranked.sort(key=lambda d: -d["score"])
            return ranked
    def repertoire(self):
        with self.lock, self._db() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM sup_cope_ep WHERE outcome>0.3")]
            if not rows:
                return {"effective_breadth": 0.0, "flexibility": 0.0, "episodes": 0}
            counts = {}
            for r in rows: counts[r["action"]] = counts.get(r["action"], 0) + 1
            total = sum(counts.values())
            entropy = -sum((n / total) * math.log(n / total) for n in counts.values())
            controls = sorted(r["control"] for r in rows)
            median = controls[len(controls) // 2]
            hi = [r for r in rows if r["control"] >= median]
            lo = [r for r in rows if r["control"] < median]
            def dominant(group):
                if not group: return None
                cc = {}
                for r in group: cc[r["action"]] = cc.get(r["action"], 0) + 1
                return max(cc, key=cc.get)
            flexibility = 1.0 if dominant(hi) != dominant(lo) else 0.0
            return {"effective_breadth": math.exp(entropy), "flexibility": flexibility,
                    "episodes": total}
    # --- co-rumination ---
    def _talk_feats(self, disclosure, repetition, novelty, resolution_progress):
        return {"disclosure": disclosure, "rep_no_novelty": repetition * (1 - novelty),
                "rep_no_resolution": repetition * (1 - resolution_progress),
                "disclosure_resolution": disclosure * resolution_progress}
    def co_ruminate(self, pair, disclosure, repetition, novelty, resolution_progress,
                    closeness_delta, distress_delta):
        with self.lock, self._db() as c:
            feats = self._talk_feats(disclosure, repetition, novelty, resolution_progress)
            self._train(c, "talk_close", feats, closeness_delta)
            self._train(c, "talk_distress", feats, distress_delta)
            c.execute("INSERT OR IGNORE INTO sup_dyad(pair) VALUES(?)", (pair,))
            c.execute("""UPDATE sup_dyad SET closeness=closeness+?,distress=distress+?,n=n+1
              WHERE pair=?""", (closeness_delta, distress_delta, pair))
            return self.predict_talk(pair, disclosure, repetition, novelty, resolution_progress)
    def predict_talk(self, pair, disclosure, repetition, novelty, resolution_progress):
        with self.lock, self._db() as c:
            feats = self._talk_feats(disclosure, repetition, novelty, resolution_progress)
            return {"closeness": self._predict(c, "talk_close", feats),
                    "distress": self._predict(c, "talk_distress", feats)}
    # --- dyadic coping ---
    def _dyadic_feats(self, shared, communication_clarity, joint_action, negative_response):
        return {"shared_joint": shared * joint_action, "clarity": communication_clarity,
                "negative": negative_response, "shared": shared}
    def dyadic(self, pair, shared, communication_clarity, joint_action, negative_response,
               outcome_self, outcome_other):
        with self.lock, self._db() as c:
            feats = self._dyadic_feats(shared, communication_clarity, joint_action,
                                       negative_response)
            self._train(c, "dyad_self", feats, outcome_self)
            self._train(c, "dyad_other", feats, outcome_other)
            return self.predict_dyadic(pair, shared, communication_clarity, joint_action,
                                       negative_response)
    def predict_dyadic(self, pair, shared, communication_clarity, joint_action,
                       negative_response):
        with self.lock, self._db() as c:
            feats = self._dyadic_feats(shared, communication_clarity, joint_action,
                                       negative_response)
            return {"self": self._predict(c, "dyad_self", feats),
                    "other": self._predict(c, "dyad_other", feats)}
    # --- benefit finding ---
    def benefit(self, episode_key, deliberate_reflection, intrusive, time_since,
                responsiveness, benefit_report, distress):
        with self.lock, self._db() as c:
            bfeats = {"deliberate_time": deliberate_reflection * time_since / (1 + time_since),
                      "responsiveness": responsiveness, "intrusive": intrusive}
            dfeats = {"intrusive": intrusive, "deliberate": deliberate_reflection}
            self._train(c, "benefit", bfeats, benefit_report)
            self._train(c, "benefit_distress", dfeats, distress)
            return self.predict_benefit(deliberate_reflection, intrusive, time_since,
                                        responsiveness)
    def predict_benefit(self, deliberate_reflection, intrusive, time_since, responsiveness=0.8):
        with self.lock, self._db() as c:
            bfeats = {"deliberate_time": deliberate_reflection * time_since / (1 + time_since),
                      "responsiveness": responsiveness, "intrusive": intrusive}
            dfeats = {"intrusive": intrusive, "deliberate": deliberate_reflection}
            return {"benefit": self._predict(c, "benefit", bfeats),
                    "distress": self._predict(c, "benefit_distress", dfeats),
                    "note": "numeric analogue of reported benefit; no growth claimed"}
    def stats(self):
        with self.lock, self._db() as c:
            return {"persons": c.execute("SELECT COUNT(*) n FROM sup_person").fetchone()["n"],
                    "perceived_total": self._perceived_total(c),
                    "received_total": c.execute(
                        "SELECT COALESCE(SUM(received_total),0) s FROM sup_person").fetchone()["s"],
                    "support_episodes": c.execute("SELECT COUNT(*) n FROM sup_ep").fetchone()["n"],
                    "coping_episodes": c.execute("SELECT COUNT(*) n FROM sup_cope_ep").fetchone()["n"],
                    "repertoire": self.repertoire(), "felt": False}
