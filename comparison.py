"""Envy, jealousy, social comparison (round 52).

Envy is dyadic upward pain; jealousy is triadic bond threat --
never collapsed. Benign envy levels self up, malicious levels
other down; appraisal (deserved x controllable x attainable)
allocates one pain signal, both drives can coexist (van de Ven).
Close other's success reflects pride in low-relevance domains,
threatens in high-relevance (Tesser). Moderate gaps motivate,
extreme gaps disengage. Schadenfreude from remembered malicious
envy x gap closure, opposed by closeness sympathy. Jealousy
evidence = rival attention shift vs bond's own baseline noise;
reactive vs suspicious split continuous. Feed source inflation
learned from verified claims and discounted.
"""
import math, sqlite3, statistics as st, threading, time

def _corr(xs, ys):
    if len(xs) < 3 or st.pstdev(xs) == 0 or st.pstdev(ys) == 0:
        return 0.0
    mx, my = st.mean(xs), st.mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / (len(xs) * st.pstdev(xs) * st.pstdev(ys))

def _slope(xs, ys):
    if len(xs) < 3 or st.pstdev(xs) == 0:
        return 0.0
    mx, my = st.mean(xs), st.mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / \
        sum((x - mx) ** 2 for x in xs)

class ComparisonMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS cmp_lived(
              ts REAL, who TEXT, domain TEXT, effort REAL, outcome REAL);
            CREATE TABLE IF NOT EXISTS cmp_exposure(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, target TEXT,
              domain TEXT, claimed REAL, verified REAL, source TEXT);
            CREATE TABLE IF NOT EXISTS cmp_state(
              target TEXT, domain TEXT, gap REAL, benign REAL,
              malicious REAL, PRIMARY KEY(target,domain));
            CREATE TABLE IF NOT EXISTS cmp_attention(
              ts REAL, bond TEXT, to_whom TEXT, amount REAL);
            CREATE TABLE IF NOT EXISTS cmp_event(
              ts REAL, kind TEXT, target TEXT, domain TEXT, value REAL);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def log_lived(self, who, domain, effort, outcome, ts=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO cmp_lived VALUES(?,?,?,?,?)",
                       (ts or time.time(), who, domain, effort, outcome))

    def log_attention(self, bond, to_whom, amount, ts=None):
        with self.lock, self._db() as db:
            db.execute("INSERT INTO cmp_attention VALUES(?,?,?,?)",
                       (ts or time.time(), bond, to_whom, amount))

    def relevance(self, domain):
        with self._db() as db:
            tot, dom = db.execute(
                "SELECT COALESCE(SUM(effort),0),COALESCE(SUM(CASE WHEN "
                "domain=? THEN effort END),0) FROM cmp_lived "
                "WHERE who='self'", (domain,)).fetchone()
        return dom / tot if tot > 0 else 0.0

    def similarity(self, target):
        with self._db() as db:
            mine = {r[0] for r in db.execute(
                "SELECT DISTINCT domain FROM cmp_lived WHERE who='self'")}
            theirs = {r[0] for r in db.execute(
                "SELECT DISTINCT domain FROM cmp_lived WHERE who=?",
                (target,))}
        return len(mine & theirs) / len(mine | theirs) if mine | theirs else 0.0

    def deservingness(self, domain):
        with self._db() as db:
            rows = db.execute("SELECT effort,outcome FROM cmp_lived WHERE "
                              "who!='self' AND domain=?", (domain,)).fetchall()
        return (_corr([r[0] for r in rows], [r[1] for r in rows]) + 1) / 2

    def controllability(self, domain):
        with self._db() as db:
            rows = db.execute("SELECT effort,outcome FROM cmp_lived WHERE "
                              "who='self' AND domain=?", (domain,)).fetchall()
        if len(rows) < 3:
            return 0.0
        s = max(0.0, _slope([r[0] for r in rows], [r[1] for r in rows]))
        spread = st.pstdev([r[1] for r in rows]) or 1e-9
        return s / (s + spread)

    def gain_scale(self, domain):
        with self._db() as db:
            outs = [r[0] for r in db.execute(
                "SELECT outcome FROM cmp_lived WHERE who='self' AND domain=? "
                "ORDER BY ts", (domain,))]
        diffs = [b - a for a, b in zip(outs, outs[1:]) if b > a]
        return st.mean(diffs) if diffs else 0.5

    def source_inflation(self, source):
        with self._db() as db:
            rows = db.execute("SELECT claimed-verified FROM cmp_exposure "
                              "WHERE source=? AND verified IS NOT NULL",
                              (source,)).fetchall()
        return st.mean([r[0] for r in rows]) if rows else 0.0

    def observe(self, target, domain, self_val, other_claimed,
                closeness=0.5, source="direct", ts=None):
        ts = ts or time.time()
        other = other_claimed - self.source_inflation(source)
        gap = other - self_val
        rel, sim = self.relevance(domain), self.similarity(target)
        pain = max(0.0, gap) * rel * sim
        des, con = self.deservingness(domain), self.controllability(domain)
        att = math.exp(-max(0.0, gap) / max(0.01, self.gain_scale(domain)))
        # appraisal sets direction; attainability modulates it --
        # extreme gaps disengage even when deserved/controllable
        denom = des * con + (1 - des) * (1 - con)
        base = des * con / denom if denom > 0 else 0.5
        share = base * (0.7 + 0.3 * att) + (1 - base) * 0.1 * att
        benign, malicious = pain * share, pain * (1 - share)
        reflection = closeness * max(0.0, gap) * (1 - rel)
        relief = max(0.0, -gap) * rel * sim
        dread = relief * sim * (1 - con)
        with self.lock, self._db() as db:
            db.execute("INSERT OR REPLACE INTO cmp_state VALUES(?,?,?,?,?)",
                       (target, domain, gap, benign, malicious))
            db.execute("INSERT INTO cmp_exposure(ts,target,domain,claimed,"
                       "verified,source) VALUES(?,?,?,?,NULL,?)",
                       (ts, target, domain, other_claimed, source))
            for kind, v in [("benign_envy", benign),
                            ("malicious_envy", malicious),
                            ("reflection", reflection), ("relief", relief)]:
                if v > 0:
                    db.execute("INSERT INTO cmp_event VALUES(?,?,?,?,?)",
                               (ts, kind, target, domain, v))
        return {"gap": round(gap, 3), "benign": round(benign, 3),
                "malicious": round(malicious, 3),
                "reflection": round(reflection, 3),
                "relief": round(relief, 3), "dread": round(dread, 3),
                "relevance": round(rel, 3),
                "deservingness": round(des, 3),
                "controllability": round(con, 3),
                "attainability": round(att, 3)}

    def verify(self, target, domain, verified):
        with self.lock, self._db() as db:
            db.execute("UPDATE cmp_exposure SET verified=? WHERE id="
                       "(SELECT MAX(id) FROM cmp_exposure WHERE target=? "
                       "AND domain=?)", (verified, target, domain))

    def fortune_change(self, target, domain, delta, closeness=0.5, ts=None):
        with self.lock, self._db() as db:
            row = db.execute("SELECT gap,benign,malicious FROM cmp_state "
                             "WHERE target=? AND domain=?",
                             (target, domain)).fetchone()
            if not row:
                return {"schadenfreude": 0.0, "sympathy": 0.0,
                        "happy_for": 0.0}
            gap, benign, malicious = row
            rel = self.relevance(domain)
            closure = min(max(0.0, -delta), max(gap, 0.0)) / (abs(gap) + 1e-9)
            schaden = malicious * closure
            sympathy = closeness * (1 - rel) * max(0.0, -delta)
            happy = (benign + closeness * (1 - rel)) * max(0.0, delta)
            db.execute("UPDATE cmp_state SET gap=gap+? WHERE target=? "
                       "AND domain=?", (delta, target, domain))
        return {"schadenfreude": round(schaden, 3),
                "sympathy": round(sympathy, 3),
                "happy_for": round(happy, 3)}

    def jealousy(self, bond, rival, bond_strength, exclusivity,
                 attachment_anxiety, rival_advantage=1.0, ts=None):
        ts = ts or time.time()
        with self._db() as db:
            hist = [r[0] for r in db.execute(
                "SELECT amount FROM cmp_attention WHERE bond=? AND to_whom=? "
                "AND ts<? ORDER BY ts", (bond, rival, ts))]
            cur = db.execute("SELECT amount FROM cmp_attention WHERE bond=? "
                             "AND to_whom=? AND ts=?",
                             (bond, rival, ts)).fetchone()
        if not hist or not cur:
            return {"total": 0.0, "reactive": 0.0, "suspicious": 0.0}
        shift = max(0.0, cur[0] - st.mean(hist))
        noise = (st.pstdev(hist) if len(hist) > 1 else 0.0) + 1e-9
        evidence = shift / (shift + noise)
        threat = bond_strength * exclusivity * shift * rival_advantage
        reactive = threat * evidence
        suspicious = threat * (1 - evidence) * attachment_anxiety
        with self.lock, self._db() as db:
            db.execute("INSERT INTO cmp_event VALUES(?,?,?,?,?)",
                       (ts, "jealousy", rival, bond, reactive + suspicious))
        return {"total": round(reactive + suspicious, 3),
                "reactive": round(reactive, 3),
                "suspicious": round(suspicious, 3),
                "evidence": round(evidence, 3)}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM cmp_event").fetchone()[0]
            states = [dict(r) for r in db.execute(
                "SELECT target,domain,gap,benign,malicious FROM cmp_state "
                "ORDER BY malicious DESC LIMIT 5")]
        return {"events": n, "comparisons": states}
