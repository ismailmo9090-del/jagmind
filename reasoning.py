"""Reasoning + causal mind (round 36).

Humans build small mental models, not logic-rule proofs
(Johnson-Laird): necessary = true in all premise-models, possible =
true in some. Believability and validity are separate signals and
their conflict triggers deliberation. Pearl's ladder: seeing
P(Y|X), doing P(Y|do X) with graph surgery, and counterfactuals
that fix this episode's latent residuals. Abduction ranks rival
explanations defeasibly. The causal graph starts empty and is
learned from lived episodes by BIC-scored structure search;
interventional episodes count more because they break confounding.
No seeded causes, no canned sentences.
"""
import itertools, json, math, sqlite3, threading, time

def _clip(x, lo=0.01, hi=0.99):
    return max(lo, min(hi, x))

class ReasoningMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS causal_episodes(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
              vars_json TEXT, intervened_json TEXT, source TEXT);
            CREATE TABLE IF NOT EXISTS causal_edges(
              parent TEXT, child TEXT, weight REAL, PRIMARY KEY(parent,child));
            CREATE TABLE IF NOT EXISTS reasoning_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
              validity REAL, believability REAL, conflict INTEGER);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def observe(self, vars, intervened=(), source="lived"):
        """vars: {name: 0/1}. intervened: names set by doing, not seeing."""
        clean = {str(k): 1 if float(v) >= 0.5 else 0 for k, v in vars.items()}
        with self.lock, self._db() as db:
            cur = db.execute("INSERT INTO causal_episodes(ts,vars_json,"
                             "intervened_json,source) VALUES(?,?,?,?)",
                             (time.time(), json.dumps(clean),
                              json.dumps(list(intervened)), source))
            ep_id = cur.lastrowid
        self.learn_structure()
        return ep_id

    def _episodes(self):
        with self._db() as db:
            rows = db.execute("SELECT * FROM causal_episodes").fetchall()
        return [{"id": r["id"], "vars": json.loads(r["vars_json"]),
                 "intervened": set(json.loads(r["intervened_json"] or "[]"))}
                for r in rows]

    def _score_dag(self, nodes, parents, episodes):
        """BIC log-likelihood; intervened nodes contribute no likelihood
        for themselves (their incoming edges were cut by the doing)."""
        ll, params = 0.0, 0
        for node in nodes:
            ps = parents[node]
            counts = {}
            for ep in episodes:
                if node in ep["intervened"] or node not in ep["vars"]:
                    continue
                key = tuple(ep["vars"].get(p, 0) for p in ps)
                c = counts.setdefault(key, [1.0, 1.0])  # smoothing
                c[ep["vars"][node]] += 2.0 if ep["intervened"] else 1.0
            params += max(1, len(counts))
            for ones_total in counts.values():
                total = sum(ones_total)
                for cnt in ones_total:
                    if cnt > 1.0:
                        ll += (cnt - 1.0) * math.log(cnt / total)
        n = max(2, len(episodes))
        return ll - 0.5 * params * math.log(n)

    def learn_structure(self):
        episodes = self._episodes()
        nodes = sorted({k for ep in episodes for k in ep["vars"]})
        if len(nodes) < 2 or len(episodes) < 8:
            return self.edges()
        pairs = [(a, b) for a in nodes for b in nodes if a != b]
        best, best_score = None, -1e18
        if len(nodes) <= 4:
            subsets = [c for r in range(len(pairs) + 1)
                       for c in itertools.combinations(pairs, r)]
        else:  # greedy forward for larger worlds
            subsets = [()]
            cur, cur_score = (), self._score_dag(
                nodes, {n: [] for n in nodes}, episodes)
            improved = True
            while improved:
                improved = False
                for p in pairs:
                    if p in cur:
                        continue
                    trial = cur + (p,)
                    parents = {n: [a for a, b in trial if b == n] for n in nodes}
                    if self._has_cycle(nodes, trial):
                        continue
                    sc = self._score_dag(nodes, parents, episodes)
                    if sc > cur_score + 0.5:
                        cur, cur_score, improved = trial, sc, True
            subsets = [cur]
        for subset in subsets:
            if self._has_cycle(nodes, subset):
                continue
            parents = {n: [a for a, b in subset if b == n] for n in nodes}
            sc = self._score_dag(nodes, parents, episodes)
            if sc > best_score:
                best, best_score = subset, sc
        with self.lock, self._db() as db:
            db.execute("DELETE FROM causal_edges")
            for a, b in (best or ()):
                w = self._effect(episodes, a, b)
                db.execute("INSERT INTO causal_edges VALUES(?,?,?)", (a, b, w))
        return self.edges()

    @staticmethod
    def _has_cycle(nodes, edges):
        graph = {n: [b for a, b in edges if a == n] for n in nodes}
        seen, stack = set(), set()
        def dfs(n):
            if n in stack:
                return True
            if n in seen:
                return False
            seen.add(n); stack.add(n)
            cyc = any(dfs(m) for m in graph.get(n, []))
            stack.discard(n)
            return cyc
        return any(dfs(n) for n in nodes)

    @staticmethod
    def _effect(episodes, x, y):
        rates = []
        for xv in (0, 1):
            rows = [ep for ep in episodes if ep["vars"].get(x) == xv
                    and y in ep["vars"]]
            rates.append((sum(ep["vars"][y] for ep in rows) + 1)
                         / (len(rows) + 2) if rows else 0.5)
        return round(rates[1] - rates[0], 3)

    def edges(self):
        with self._db() as db:
            return [{"parent": r[0], "child": r[1], "weight": r[2]}
                    for r in db.execute("SELECT * FROM causal_edges")]

    def _parents(self):
        parents = {}
        for e in self.edges():
            parents.setdefault(e["child"], []).append(e["parent"])
            parents.setdefault(e["parent"], parents.get(e["parent"], []))
        return parents

    def _cpt(self, node, parent_values, episodes):
        ps = self._parents().get(node, [])
        rows = [ep for ep in episodes if node not in ep["intervened"]
                and all(ep["vars"].get(p, 0) == parent_values.get(p, 0)
                        for p in ps) and node in ep["vars"]]
        if not rows:
            rows = [ep for ep in episodes if node in ep["vars"]
                    and node not in ep["intervened"]]
        if not rows:
            return 0.5
        return _clip((sum(ep["vars"][node] for ep in rows) + 1)
                     / (len(rows) + 2))

    def _query(self, query, evidence, intervention):
        episodes = self._episodes()
        nodes = sorted({k for ep in episodes for k in ep["vars"]}
                       | set(evidence) | set(intervention) | {query})
        parents = self._parents()
        num = den = 0.0
        for bits in itertools.product((0, 1), repeat=len(nodes)):
            world = dict(zip(nodes, bits))
            if any(world[k] != v for k, v in evidence.items()):
                continue
            if any(world[k] != v for k, v in intervention.items()):
                continue
            p = 1.0
            for n in nodes:
                if n in intervention:
                    continue  # graph surgery: incoming edges cut
                pv = {par: world[par] for par in parents.get(n, [])}
                prob1 = self._cpt(n, pv, episodes)
                p *= prob1 if world[n] else 1 - prob1
            den += p
            if world[query]:
                num += p
        return round(num / den, 3) if den else 0.5

    def see(self, query, evidence):
        """Rung 1: association."""
        return {"rung": 1, "p": self._query(query, evidence, {})}

    def do(self, query, intervention):
        """Rung 2: intervention."""
        return {"rung": 2, "p": self._query(query, {}, intervention)}

    def counterfactual(self, episode_id, query, intervention):
        """Rung 3: fix this episode's residual, then imagine otherwise."""
        episodes = self._episodes()
        ep = next((e for e in episodes if e["id"] == episode_id), None)
        if not ep:
            return {"ok": False}
        parents = self._parents().get(query, [])
        expected = self._cpt(query, {p: ep["vars"].get(p, 0) for p in parents},
                             episodes)
        residual = ep["vars"].get(query, 0) - expected
        population = self._query(query, {}, intervention)
        return {"ok": True, "rung": 3,
                "p_counterfactual": round(_clip(population + residual), 3),
                "p_population_do": population,
                "episode_residual": round(residual, 3)}

    def evaluate_conclusion(self, premise_models, conclusion_var, prior=None):
        """Mental models: validity = share of premise-models where the
        conclusion holds; believability = prior/base rate. Conflict
        between them is the deliberation trigger, logged for calibration."""
        if not premise_models:
            return {"ok": False}
        validity = sum(1 for m in premise_models
                       if m.get(conclusion_var)) / len(premise_models)
        if prior is None:
            episodes = self._episodes()
            rows = [ep for ep in episodes if conclusion_var in ep["vars"]]
            prior = ((sum(ep["vars"][conclusion_var] for ep in rows) + 1)
                     / (len(rows) + 2)) if rows else 0.5
        conflict = abs(validity - prior) > 0.45
        with self.lock, self._db() as db:
            db.execute("INSERT INTO reasoning_log(ts,kind,validity,"
                       "believability,conflict) VALUES(?,?,?,?,?)",
                       (time.time(), "conclusion", validity, prior,
                        1 if conflict else 0))
        return {"validity": round(validity, 3),
                "believability": round(prior, 3), "conflict": conflict,
                "deliberate": conflict,
                "necessary": validity == 1.0, "possible": validity > 0}

    def abduce(self, observed_var, observed_value=1):
        """Rival explanations ranked defeasibly; new evidence re-ranks."""
        episodes = self._episodes()
        rivals = []
        for e in self.edges():
            if e["child"] != observed_var:
                continue
            cause = e["parent"]
            rows = [ep for ep in episodes if cause in ep["vars"]
                    and observed_var in ep["vars"]]
            like = ((sum(1 for ep in rows if ep["vars"][cause] == 1
                         and ep["vars"][observed_var] == observed_value) + 1)
                    / (sum(1 for ep in rows if ep["vars"][cause] == 1) + 2))
            prior = ((sum(ep["vars"][cause] for ep in rows) + 1)
                     / (len(rows) + 2)) if rows else 0.5
            score = math.log(_clip(prior)) + math.log(_clip(like)) \
                - 0.1  # complexity penalty per cause
            rivals.append({"cause": cause, "score": round(score, 3),
                           "prior": round(prior, 3),
                           "likelihood": round(like, 3)})
        rivals.sort(key=lambda r: -r["score"])
        if rivals:
            top = max(r["score"] for r in rivals)
            z = sum(math.exp(r["score"] - top) for r in rivals)
            for r in rivals:
                r["posterior"] = round(math.exp(r["score"] - top) / z, 3)
        return {"observed": observed_var, "rivals": rivals,
                "held_defeasibly": True}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM causal_episodes").fetchone()[0]
            conflicts = db.execute("SELECT COALESCE(SUM(conflict),0) "
                                   "FROM reasoning_log").fetchone()[0]
        return {"causal_episodes": n, "edges": self.edges(),
                "belief_logic_conflicts": int(conflicts)}
