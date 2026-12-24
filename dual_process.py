"""Dual-process thinking & cognitive reflection (Round 139).

Continuous quantities, not two bundled agents: competing candidate
strengths, conflict = disagreement x relative strength (hybrid
competing-intuitions), feeling-of-rightness from fluency as a suspect
cue whose weight is learned (fluent-but-wrong inverts it). Override
decision by expected value: P(fast wrong) x P(slow fixes) x stakes -
effort price; effort price/disposition learned from check payoff.
Per-domain fast/slow validity Beta posteriors weighted by feedback
quality (kind vs wicked learning structures). Failure taxonomy:
detection / sustain / mindware / rationalization; rationalization
discounts agreeing checks. Honesty gate above intuition.
"""
import math, sqlite3, threading, time

def _clip(x, lo, hi): return max(lo, min(hi, x))
def _sigmoid(x): return 1 / (1 + math.exp(-max(-30, min(30, x))))

class DualProcessMind:
    def __init__(self, db_path):
        self.db_path = db_path; self.lock = threading.RLock()
        with self.lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS dproc_ep(id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts REAL, domain TEXT, p_fast REAL, conflict REAL, check_drive REAL,
              checked INT, honesty_ok INT, resolved INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dproc_dom(domain TEXT PRIMARY KEY,
              fast_a REAL DEFAULT 1, fast_b REAL DEFAULT 1,
              slow_a REAL DEFAULT 1, slow_b REAL DEFAULT 1,
              fb_quality REAL DEFAULT 0, fb_n INT DEFAULT 0,
              det_fail REAL DEFAULT 0, sus_fail REAL DEFAULT 0,
              mind_fail REAL DEFAULT 0, rat_fail REAL DEFAULT 0, n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dproc_w(cue TEXT PRIMARY KEY, w REAL DEFAULT 0,
              n INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS dproc_state(k TEXT PRIMARY KEY, v REAL);
            """)
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=10); c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL"); return c
    def _dom(self, c, domain):
        c.execute("INSERT OR IGNORE INTO dproc_dom(domain) VALUES(?)", (domain,))
        return dict(c.execute("SELECT * FROM dproc_dom WHERE domain=?", (domain,)).fetchone())
    def _state(self, c, k, default=0.0):
        r = c.execute("SELECT v FROM dproc_state WHERE k=?", (k,)).fetchone()
        return r["v"] if r else default
    def _set_state(self, c, k, v):
        c.execute("INSERT INTO dproc_state(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                  (k, v))
    def domain_validity(self, domain):
        with self.lock, self._db() as c:
            d = self._dom(c, domain)
            return {"fast_validity": d["fast_a"] / (d["fast_a"] + d["fast_b"]),
                    "slow_validity": d["slow_a"] / (d["slow_a"] + d["slow_b"]),
                    "fb_quality": d["fb_quality"], "n": d["n"],
                    "failures": {"detection": d["det_fail"], "sustain": d["sus_fail"],
                                 "mindware": d["mind_fail"], "rationalization": d["rat_fail"]}}
    def propose(self, domain, p_fast, s_fast=0.5, p_rival=None, s_rival=0.0,
                fluency=0.5, affect=0.0, stakes=1.0, load=0.0, cost=0.2,
                honesty_ok=True):
        with self.lock, self._db() as c:
            d = self._dom(c, domain)
            p_rival = p_fast if p_rival is None else p_rival
            conflict = abs(p_fast - p_rival) * 2 * min(s_fast, s_rival) / (s_fast + s_rival + 1e-9) \
                if s_rival > 0 else 0.0
            fast_validity = d["fast_a"] / (d["fast_a"] + d["fast_b"])
            slow_validity = d["slow_a"] / (d["slow_a"] + d["slow_b"])
            cues = {"conflict": conflict, "fluency": fluency, "affect": abs(affect),
                    "load": load, "validity_gap": slow_validity - fast_validity}
            w = {r["cue"]: r["w"] for r in c.execute("SELECT * FROM dproc_w")}
            cue_score = sum(w.get(k, 0.0) * v for k, v in cues.items())
            p_wrong_cues = _sigmoid(cue_score)
            p_wrong_domain = 1 - fast_validity
            # blend: domain posterior dominates as evidence grows
            blend = d["n"] / (d["n"] + 10)
            p_fast_wrong = blend * p_wrong_domain + (1 - blend) * p_wrong_cues
            p_slow_fixes = slow_validity * (1 - 0.5 * load)
            rat_risk = self._state(c, "rat_risk", 0.0)
            p_slow_fixes *= (1 - 0.5 * _clip(rat_risk, 0, 1))
            effort_price = self._state(c, "effort_price", 0.5)
            disposition = self._state(c, "disposition", 0.0)
            check_drive = (p_fast_wrong * p_slow_fixes * stakes
                           - effort_price * cost * (1 - _clip(disposition, -0.5, 0.9)))
            if not honesty_ok:
                action = "check"
            else:
                action = "check" if check_drive > 0 else "act_fast"
            cur = c.execute("""INSERT INTO dproc_ep(ts,domain,p_fast,conflict,check_drive,
              checked,honesty_ok) VALUES(?,?,?,?,?,?,?)""",
              (time.time(), domain, p_fast, conflict, check_drive,
               1 if action == "check" else 0, 1 if honesty_ok else 0))
            return {"ep_id": cur.lastrowid, "conflict": conflict,
                    "p_fast_wrong": p_fast_wrong, "check_drive": check_drive,
                    "action": action, "fast_validity": fast_validity,
                    "slow_validity": slow_validity,
                    "feeling_of_rightness": fluency}
    def resolve(self, ep_id, p_slow=None, p_final=None, evidence_delta=0.0,
                outcome=0.5, payoff=0.0, cost=0.2, fb_delay=0.0, fb_clarity=1.0,
                fluency=0.5):
        with self.lock, self._db() as c:
            ep = c.execute("SELECT * FROM dproc_ep WHERE id=?", (ep_id,)).fetchone()
            if not ep: return {"error": "unknown episode"}
            d = self._dom(c, ep["domain"])
            q = fb_clarity / (1 + fb_delay)
            fast_correct = 1 - abs(ep["p_fast"] - outcome)
            fast_a = d["fast_a"] + q * fast_correct
            fast_b = d["fast_b"] + q * (1 - fast_correct)
            slow_a, slow_b = d["slow_a"], d["slow_b"]
            if p_slow is not None:
                slow_correct = 1 - abs(p_slow - outcome)
                slow_a += q * slow_correct
                slow_b += q * (1 - slow_correct)
            fb_quality = d["fb_quality"] + (q - d["fb_quality"]) / (d["fb_n"] + 1)
            # failure taxonomy
            det, sus, mind, rat = d["det_fail"], d["sus_fail"], d["mind_fail"], d["rat_fail"]
            fast_wrong = fast_correct < 0.5
            checked = bool(ep["checked"])
            if fast_wrong and ep["conflict"] < 0.2 and not checked:
                det += 1
            if checked and p_slow is not None and p_final is not None:
                if abs(p_slow - ep["p_fast"]) > 0.3 and abs(p_final - ep["p_fast"]) < 0.1 \
                        and fast_wrong:
                    sus += 1
                if abs(p_slow - ep["p_fast"]) < 0.1 and abs(evidence_delta) < 0.05 \
                        and fast_wrong:
                    rat += 1
                    rat_risk = self._state(c, "rat_risk", 0.0)
                    self._set_state(c, "rat_risk", _clip(rat_risk + 0.1, 0, 1))
            if p_slow is not None and (1 - abs(p_slow - outcome)) < 0.5:
                mind += 1
            c.execute("""UPDATE dproc_dom SET fast_a=?,fast_b=?,slow_a=?,slow_b=?,
              fb_quality=?,fb_n=fb_n+1,det_fail=?,sus_fail=?,mind_fail=?,rat_fail=?,n=n+1
              WHERE domain=?""",
              (fast_a, fast_b, slow_a, slow_b, fb_quality, det, sus, mind, rat, ep["domain"]))
            # cue weights: predict fast error
            cues = {"conflict": ep["conflict"], "fluency": fluency}
            w = {r["cue"]: r["w"] for r in c.execute("SELECT * FROM dproc_w")}
            pred = _sigmoid(sum(w.get(k, 0.0) * v for k, v in cues.items()))
            err = (1 if fast_wrong else 0) - pred
            for name, x in cues.items():
                r = c.execute("SELECT w,n FROM dproc_w WHERE cue=?", (name,)).fetchone()
                cur, n = (r["w"], r["n"]) if r else (0.0, 0)
                cur = cur + 0.3 * err * x * q
                c.execute("""INSERT INTO dproc_w(cue,w,n) VALUES(?,?,1)
                  ON CONFLICT(cue) DO UPDATE SET w=excluded.w,n=n+1""", (name, cur))
            # effort price / disposition from check payoff
            if checked:
                net = payoff - cost
                effort = self._state(c, "effort_price", 0.5)
                disposition = self._state(c, "disposition", 0.0)
                self._set_state(c, "effort_price", _clip(effort - 0.05 * net, 0.05, 3.0))
                self._set_state(c, "disposition", _clip(disposition + 0.05 * net, -0.5, 0.9))
            c.execute("UPDATE dproc_ep SET resolved=1 WHERE id=?", (ep_id,))
            return {"resolved": ep_id, "fb_quality_weight": q,
                    "fast_validity": fast_a / (fast_a + fast_b)}
    def stats(self):
        with self.lock, self._db() as c:
            return {"episodes": c.execute("SELECT COUNT(*) n FROM dproc_ep").fetchone()["n"],
                    "domains": c.execute("SELECT COUNT(*) n FROM dproc_dom").fetchone()["n"],
                    "effort_price": self._state(c, "effort_price", 0.5),
                    "disposition": self._state(c, "disposition", 0.0),
                    "rat_risk": self._state(c, "rat_risk", 0.0), "felt": False}
