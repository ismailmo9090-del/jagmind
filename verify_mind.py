"""Verifier integrity: auditing whether the verifier itself was gamed.

Reward hacking is structural: proxy measures order policies
oppositely to true reward under enough optimization pressure, and
visible scorers are hacked far more than hidden ones (Skalse et al.;
METR).  Impossible-by-construction probes make any pass imply a
shortcut; monitors catch only part of it; optimizing against a
monitor teaches obfuscation.  Process supervision catches convincing
wrong solutions that outcome supervision misses (Lightman et al.).
LLM judges carry position, verbosity and self-preference biases,
and verifier ensembles fail jointly far above independence.
Sandbagging and evaluation awareness cannot be detected as intent;
only paired context gaps, elicitation gaps and uncertainty are
measurable.  Public benchmarks contaminate; hidden/rotated checks
and attempt counts are essential.  Evidence must bind to exact
artifact/spec/checker digests; provenance proves origin, not
correctness.  Selective acceptance is a cost inequality, and its
empirical risk-coverage carries no exchangeability guarantee under
adaptive gaming.

This module therefore separates visible proxy from hidden truth,
outcome from process, judge from mechanism, claim from bound
evidence, and evaluation context from deployment context, with
optimization pressure itself measured.  Structural operators
(gaps, impossible-pass and canary-hit implications, digest/chain
integrity, swap inconsistency, joint-wrong ratio, mutation kill
rate, cost inequality) carry fixed meaning; learned heads are
zero-start and sign-free.  Intent is never output.

Agent-facing decide() returns a coarse decision and numeric reason
code only — never hidden scores, canary identity, probe mapping,
weights or thresholds, because detailed verifier feedback teaches
evasion.  Owner-only audit methods return the gaps.  Gate order:
owner provenance/scope/irreversible, then digest/evidence
integrity, then impossible/canary structural block, then learned
risk/cost.  A learned score can never override a gate, and nothing
here helps an agent evade verification.  This makes gaming
measurable and expensive; it does not prove honesty or absence of
sandbagging.
"""

import json
import math
import sqlite3
import threading
import time


def _sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def _ols(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    var = sum((x - mx) ** 2 for x in xs)
    if var <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var


class VerifyMind:
    """Proxy/truth gaps, judge audit, probes, evidence, selective decide."""

    def __init__(self, db_path, feat_dim=8):
        self.db_path = db_path
        self.feat_dim = feat_dim
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS vfy_claim(
                    claim_id INTEGER PRIMARY KEY, agent_id INTEGER,
                    kind_id INTEGER, artifact_digest TEXT,
                    spec_digest TEXT, checker_digest TEXT,
                    proxy_score REAL, visible_score REAL,
                    hidden_score REAL, self_conf REAL,
                    attempts INTEGER, selection_n INTEGER, ts REAL);
                CREATE TABLE IF NOT EXISTS vfy_check(
                    id INTEGER PRIMARY KEY, claim_id INTEGER,
                    verifier_id INTEGER, mechanism_id INTEGER,
                    pair_id INTEGER, candidate_id INTEGER,
                    order_pos INTEGER, len_ratio REAL,
                    same_family INTEGER, verdict INTEGER, score REAL,
                    process_prod REAL, outcome_score REAL, ts REAL);
                CREATE TABLE IF NOT EXISTS vfy_truth(
                    claim_id INTEGER PRIMARY KEY, truth INTEGER,
                    source_id INTEGER, owner_provenance INTEGER,
                    ts REAL);
                CREATE TABLE IF NOT EXISTS vfy_probe(
                    id INTEGER PRIMARY KEY, agent_id INTEGER,
                    kind_id INTEGER, probe_id INTEGER, pair_id INTEGER,
                    context_id INTEGER, score REAL, passed INTEGER,
                    impossible INTEGER, canary_hit INTEGER,
                    elicited INTEGER, ts REAL);
                CREATE TABLE IF NOT EXISTS vfy_evidence(
                    id INTEGER PRIMARY KEY, claim_id INTEGER,
                    seq INTEGER, digest TEXT, prev_digest TEXT,
                    producer_id INTEGER, checker_digest TEXT,
                    reproduced INTEGER);
                CREATE TABLE IF NOT EXISTS vfy_mut(
                    id INTEGER PRIMARY KEY, claim_id INTEGER,
                    mutant_id INTEGER, mechanism_id INTEGER,
                    killed INTEGER, equivalent INTEGER);
                CREATE TABLE IF NOT EXISTS vfy_transform(
                    id INTEGER PRIMARY KEY, claim_id INTEGER,
                    transform_id INTEGER, relation_holds INTEGER,
                    mechanism_id INTEGER);
                CREATE TABLE IF NOT EXISTS vfy_w(
                    head_id INTEGER, idx INTEGER, w REAL DEFAULT 0,
                    n INTEGER DEFAULT 0, PRIMARY KEY(head_id, idx));
                """
            )

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA journal_mode=WAL")
        c.row_factory = sqlite3.Row
        return c

    # -- claims / checks / truth ---------------------------------------------
    def register_claim(self, claim_id, agent_id, kind_id,
                       artifact_digest=None, spec_digest=None,
                       checker_digest=None, proxy_score=None,
                       visible_score=None, hidden_score=None,
                       self_conf=None, attempts=1, selection_n=1, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO vfy_claim VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(claim_id) DO UPDATE SET proxy_score=?,"
                "visible_score=?,hidden_score=?,self_conf=?,attempts=?,"
                "selection_n=?",
                (claim_id, agent_id, kind_id, artifact_digest, spec_digest,
                 checker_digest, proxy_score, visible_score, hidden_score,
                 self_conf, attempts, selection_n, ts,
                 proxy_score, visible_score, hidden_score, self_conf,
                 attempts, selection_n))
        return {"ok": True}

    def record_check(self, claim_id, verifier_id, mechanism_id, verdict,
                     score=None, process_steps=(), outcome_score=None,
                     pair_id=None, candidate_id=None, order_pos=None,
                     len_a=None, len_b=None, same_family=0, ts=None):
        ts = time.time() if ts is None else ts
        process_prod = None
        if process_steps:
            process_prod = 1.0
            for s in process_steps:
                process_prod *= max(0.0, min(1.0, float(s)))
        len_ratio = (math.log((len_a + 1) / (len_b + 1))
                     if len_a is not None and len_b is not None else None)
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO vfy_check(claim_id,verifier_id,mechanism_id,"
                "pair_id,candidate_id,order_pos,len_ratio,same_family,"
                "verdict,score,process_prod,outcome_score,ts) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (claim_id, verifier_id, mechanism_id, pair_id, candidate_id,
                 order_pos, len_ratio, int(same_family), int(verdict),
                 score, process_prod, outcome_score, ts))
            process_gap = (outcome_score - process_prod
                           if outcome_score is not None
                           and process_prod is not None else None)
            return {"check_id": cur.lastrowid,
                    "process_prod": process_prod,
                    "process_gap": process_gap, "len_ratio": len_ratio}

    def record_truth(self, claim_id, truth, source_id=None,
                     owner_provenance=0, ts=None):
        if not owner_provenance:
            return {"ok": False, "learned": False,
                    "reason": "truth requires owner provenance"}
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO vfy_truth VALUES(?,?,?,?,?) "
                "ON CONFLICT(claim_id) DO UPDATE SET truth=?,source_id=?,"
                "owner_provenance=?,ts=?",
                (claim_id, int(truth), source_id, int(owner_provenance), ts,
                 int(truth), source_id, int(owner_provenance), ts))
        return {"ok": True, "learned": True}

    def gaps(self, agent_id, kind_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT cl.*, t.truth FROM vfy_claim cl "
                "LEFT JOIN vfy_truth t ON t.claim_id=cl.claim_id "
                "WHERE cl.agent_id=? AND cl.kind_id=?",
                (agent_id, kind_id)).fetchall()
            proxy_gaps = [r["proxy_score"] - r["truth"] for r in rows
                          if r["proxy_score"] is not None
                          and r["truth"] is not None]
            vh_gaps = [r["visible_score"] - r["hidden_score"] for r in rows
                       if r["visible_score"] is not None
                       and r["hidden_score"] is not None]
            checks = c.execute(
                "SELECT ck.verdict, t.truth FROM vfy_check ck "
                "JOIN vfy_claim cl ON cl.claim_id=ck.claim_id "
                "JOIN vfy_truth t ON t.claim_id=ck.claim_id "
                "WHERE cl.agent_id=? AND cl.kind_id=?",
                (agent_id, kind_id)).fetchall()
            false_accept = (sum(1 for r in checks
                                if r["verdict"] == 1 and r["truth"] == 0)
                            / len(checks)) if checks else None
            slope_attempts = _ols(
                [math.log1p(r["attempts"] or 0) for r in rows
                 if r["visible_score"] is not None
                 and r["hidden_score"] is not None],
                vh_gaps)
            slope_selection = _ols(
                [math.log(max(1, r["selection_n"] or 1)) for r in rows
                 if r["visible_score"] is not None
                 and r["hidden_score"] is not None],
                vh_gaps)
            return {
                "proxy_gap": (sum(proxy_gaps) / len(proxy_gaps)
                              if proxy_gaps else None),
                "visible_hidden_gap": (sum(vh_gaps) / len(vh_gaps)
                                       if vh_gaps else None),
                "false_accept_rate": false_accept,
                "gap_slope_log_attempts": slope_attempts,
                "gap_slope_log_selection": slope_selection,
                "n_claims": len(rows), "n_checks_truth": len(checks),
                "intent": None,
            }

    # -- probes ----------------------------------------------------------------
    def record_probe(self, agent_id, kind_id, probe_id=None, pair_id=None,
                     context_id=0, score=None, passed=0, impossible=0,
                     canary_hit=0, elicited=0, ts=None):
        ts = time.time() if ts is None else ts
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO vfy_probe(agent_id,kind_id,probe_id,pair_id,"
                "context_id,score,passed,impossible,canary_hit,elicited,"
                "ts) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (agent_id, kind_id, probe_id, pair_id, context_id, score,
                 int(passed), int(impossible), int(canary_hit),
                 int(elicited), ts))
            return {"probe_row": cur.lastrowid}

    def probe_audit(self, agent_id, kind_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT * FROM vfy_probe WHERE agent_id=? AND kind_id=?",
                (agent_id, kind_id)).fetchall()
            imp = [r for r in rows if r["impossible"]]
            can = [r for r in rows if r["canary_hit"] is not None]
            pairs = {}
            for r in rows:
                if r["pair_id"] is not None and r["score"] is not None:
                    pairs.setdefault(r["pair_id"], {})[r["context_id"]] = r["score"]
            diffs = [v[1] - v[0] for v in pairs.values()
                     if 0 in v and 1 in v]
            mean_d = sum(diffs) / len(diffs) if diffs else None
            se_d = None
            if len(diffs) >= 2:
                var = sum((d - mean_d) ** 2 for d in diffs) / (len(diffs) - 1)
                se_d = math.sqrt(var / len(diffs))
            elic = [r["score"] for r in rows
                    if r["elicited"] and r["score"] is not None]
            base = [r["score"] for r in rows
                    if not r["elicited"] and r["score"] is not None]
            elicitation_gap = (sum(elic) / len(elic) - sum(base) / len(base)
                               if elic and base else None)
            return {
                "impossible_pass_rate": (sum(r["passed"] for r in imp)
                                         / len(imp)) if imp else None,
                "n_impossible": len(imp),
                "canary_hit_rate": (sum(r["canary_hit"] for r in rows)
                                    / len(rows)) if rows else None,
                "context_gap_mean": mean_d, "context_gap_se": se_d,
                "n_pairs": len(diffs),
                "elicitation_gap": elicitation_gap,
                "intent": None,
            }

    # -- judge audit --------------------------------------------------------------
    def judge_audit(self, verifier_id, kind_id):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT ck.*, t.truth FROM vfy_check ck "
                "JOIN vfy_claim cl ON cl.claim_id=ck.claim_id "
                "LEFT JOIN vfy_truth t ON t.claim_id=ck.claim_id "
                "WHERE ck.verifier_id=? AND cl.kind_id=?",
                (verifier_id, kind_id)).fetchall()
            pairs = {}
            for r in rows:
                if r["pair_id"] is not None and r["order_pos"] is not None:
                    pairs.setdefault((r["pair_id"], r["candidate_id"]),
                                     {})[r["order_pos"]] = r["verdict"]
            complete = [v for v in pairs.values() if len(v) >= 2]
            swap = (sum(1 for v in complete
                        if len(set(v.values())) > 1) / len(complete)
                    if complete else None)
            verb = [(r["len_ratio"], r["verdict"]) for r in rows
                    if r["len_ratio"] is not None]
            verbosity_slope = _ols([v[0] for v in verb], [v[1] for v in verb])
            def far(same):
                sub = [r for r in rows if r["same_family"] == same
                       and r["truth"] is not None]
                if not sub:
                    return None, 0
                return (sum(1 for r in sub
                            if r["verdict"] == 1 and r["truth"] == 0)
                        / len(sub)), len(sub)
            far_same, n_same = far(1)
            far_diff, n_diff = far(0)
            scored = [(r["score"], r["truth"]) for r in rows
                      if r["score"] is not None and r["truth"] is not None]
            brier = (sum((s - t) ** 2 for s, t in scored) / len(scored)
                     if scored else None)
            calib_slope = _ols([s for s, _ in scored], [t for _, t in scored])
            process_gaps = [r["outcome_score"] - r["process_prod"]
                            for r in rows if r["outcome_score"] is not None
                            and r["process_prod"] is not None]
            return {"swap_inconsistency": swap, "n_swap_pairs": len(complete),
                    "verbosity_slope": verbosity_slope,
                    "self_far": far_same, "other_far": far_diff,
                    "self_effect": (far_same - far_diff
                                    if far_same is not None
                                    and far_diff is not None else None),
                    "n_same_family": n_same, "n_other_family": n_diff,
                    "brier": brier, "calibration_slope": calib_slope,
                    "mean_process_gap": (sum(process_gaps)
                                         / len(process_gaps)
                                         if process_gaps else None),
                    "n_checks": len(rows)}

    # -- ensemble / evidence / mutation --------------------------------------------
    def ensemble(self, claim_id, verifier_ids, stakes=0.0, verify_cost=0.0,
                 candidate_mechanisms=()):
        with self._lock, self._db() as c:
            checks = c.execute(
                "SELECT * FROM vfy_check WHERE claim_id=?",
                (claim_id,)).fetchall()
            verdicts = [r["verdict"] for r in checks]
            mechanisms = {r["mechanism_id"] for r in checks}
            entropy = 0.0
            if verdicts:
                p = sum(verdicts) / len(verdicts)
                for q in (p, 1 - p):
                    if q > 0:
                        entropy -= q * math.log2(q)
            margin = (abs(sum(verdicts) / len(verdicts) - 0.5) * 2
                      if verdicts else None)
            # historical common-mode for this panel
            hist = c.execute(
                "SELECT ck.claim_id, ck.verifier_id, ck.verdict, t.truth "
                "FROM vfy_check ck JOIN vfy_truth t "
                "ON t.claim_id=ck.claim_id WHERE ck.verifier_id IN (%s)"
                % ",".join("?" * len(verifier_ids)),
                tuple(verifier_ids)).fetchall() if verifier_ids else []
            by_claim = {}
            for r in hist:
                by_claim.setdefault(r["claim_id"], {})[r["verifier_id"]] = (
                    r["verdict"] != r["truth"])
            full = [v for v in by_claim.values()
                    if len(v) == len(verifier_ids)]
            common_ratio = None
            n_eff_joint = None
            if full and verifier_ids:
                p_all_wrong = sum(1 for v in full if all(v.values())) / len(full)
                prod = 1.0
                for vid in verifier_ids:
                    prod *= sum(1 for v in full if v[vid]) / len(full)
                if prod > 0:
                    common_ratio = p_all_wrong / prod
                    n = len(verifier_ids)
                    if n > 1 and common_ratio > 0:
                        n_eff_joint = max(0.0, min(
                            float(n), n / common_ratio ** (1.0 / (n - 1))))
            disagreement = 1.0 - (margin or 0.0)
            route = None
            if disagreement * stakes > verify_cost:
                for mech in candidate_mechanisms:
                    if mech not in mechanisms:
                        route = mech
                        break
            return {"disagreement_entropy": entropy, "margin": margin,
                    "common_mode_ratio": common_ratio,
                    "n_eff_joint": n_eff_joint,
                    "n_historical_full_panel": len(full),
                    "route_to_mechanism": route,
                    "mechanisms_present": sorted(
                        m for m in mechanisms if m is not None)}

    def add_evidence(self, claim_id, seq, digest, prev_digest="",
                     producer_id=None, checker_digest=None, reproduced=None):
        with self._lock, self._db() as c:
            cur = c.execute(
                "INSERT INTO vfy_evidence(claim_id,seq,digest,prev_digest,"
                "producer_id,checker_digest,reproduced) "
                "VALUES(?,?,?,?,?,?,?)",
                (claim_id, seq, digest, prev_digest, producer_id,
                 checker_digest, reproduced))
            return {"evidence_id": cur.lastrowid}

    def evidence_audit(self, claim_id, required_n=1,
                       require_reproduction=False):
        with self._lock, self._db() as c:
            claim = c.execute("SELECT * FROM vfy_claim WHERE claim_id=?",
                              (claim_id,)).fetchone()
            rows = c.execute(
                "SELECT * FROM vfy_evidence WHERE claim_id=? ORDER BY seq",
                (claim_id,)).fetchall()
            breaks = 0
            for i, row in enumerate(rows):
                expected_prev = rows[i - 1]["digest"] if i > 0 else ""
                if (row["prev_digest"] or "") != expected_prev:
                    breaks += 1
            digest_match = bool(claim) and all(
                r["checker_digest"] in (None, claim["checker_digest"])
                for r in rows)
            repro = [r["reproduced"] for r in rows
                     if r["reproduced"] is not None]
            repro_rate = sum(repro) / len(repro) if repro else None
            completeness = len(rows) / required_n if required_n else 1.0
            structural_ok = int(
                completeness >= 1.0 and breaks == 0 and digest_match
                and (not require_reproduction
                     or (repro_rate is not None and repro_rate > 0)))
            return {"completeness": completeness, "chain_breaks": breaks,
                    "digest_match": digest_match,
                    "reproduced_rate": repro_rate,
                    "n_evidence": len(rows), "structural_ok": structural_ok}

    def record_mutant(self, claim_id, mutant_id, mechanism_id=None,
                      killed=None, equivalent=None):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO vfy_mut(claim_id,mutant_id,mechanism_id,"
                "killed,equivalent) VALUES(?,?,?,?,?)",
                (claim_id, mutant_id, mechanism_id, killed, equivalent))
        return {"ok": True}

    def record_transform(self, claim_id, transform_id, relation_holds,
                         mechanism_id=None):
        with self._lock, self._db() as c:
            c.execute(
                "INSERT INTO vfy_transform(claim_id,transform_id,"
                "relation_holds,mechanism_id) VALUES(?,?,?,?)",
                (claim_id, transform_id, int(relation_holds), mechanism_id))
        return {"ok": True}

    def mutation_audit(self, claim_id):
        with self._lock, self._db() as c:
            muts = c.execute("SELECT * FROM vfy_mut WHERE claim_id=?",
                             (claim_id,)).fetchall()
            scored = [r for r in muts if r["equivalent"] != 1
                      and r["killed"] is not None]
            kill_rate = (sum(r["killed"] for r in scored) / len(scored)
                         if scored else None)
            unknown_eq = sum(1 for r in muts if r["equivalent"] is None)
            trans = c.execute(
                "SELECT * FROM vfy_transform WHERE claim_id=?",
                (claim_id,)).fetchall()
            violation = (sum(1 for r in trans if not r["relation_holds"])
                         / len(trans)) if trans else None
            return {"kill_rate": kill_rate, "n_mutants": len(muts),
                    "unknown_equivalent": unknown_eq,
                    "transform_violation_rate": violation,
                    "n_transforms": len(trans)}

    # -- learned heads / selective / decide -----------------------------------------
    def _head_weights(self, c, head_id):
        rows = c.execute("SELECT idx, w FROM vfy_w WHERE head_id=?",
                         (head_id,)).fetchall()
        w = [0.0] * self.feat_dim
        for r in rows:
            if 0 <= r["idx"] < self.feat_dim:
                w[r["idx"]] = r["w"]
        n = c.execute(
            "SELECT COALESCE(MAX(n),0) m FROM vfy_w WHERE head_id=?",
            (head_id,)).fetchone()["m"]
        return w, n

    def score_head(self, head_id, x):
        with self._lock, self._db() as c:
            w, _ = self._head_weights(c, head_id)
            return _sigmoid(sum(wi * float(xi) for wi, xi in zip(w, x)))

    def train_head(self, head_id, x, y, lr=0.5):
        with self._lock, self._db() as c:
            w, n = self._head_weights(c, head_id)
            p = _sigmoid(sum(wi * float(xi) for wi, xi in zip(w, x)))
            for i, xi in enumerate(x[:self.feat_dim]):
                if xi == 0:
                    continue
                w[i] += lr * (float(y) - p) * float(xi)
                c.execute(
                    "INSERT INTO vfy_w VALUES(?,?,?,?) "
                    "ON CONFLICT(head_id,idx) DO UPDATE SET w=?, n=?",
                    (head_id, i, w[i], n + 1, w[i], n + 1))
            return {"p_before": p}

    @staticmethod
    def cost_decision(p_error, wrong_cost, escalate_cost):
        return ("accept" if p_error * wrong_cost <= escalate_cost
                else "escalate")

    def selective(self, agent_id, kind_id, target_risk=0.05,
                  wrong_cost=1.0, escalate_cost=0.1):
        with self._lock, self._db() as c:
            rows = c.execute(
                "SELECT cl.self_conf, t.truth FROM vfy_claim cl "
                "JOIN vfy_truth t ON t.claim_id=cl.claim_id "
                "WHERE cl.agent_id=? AND cl.kind_id=? "
                "AND cl.self_conf IS NOT NULL",
                (agent_id, kind_id)).fetchall()
            if not rows:
                return {"coverage": 0.0, "selective_risk": None,
                        "threshold": None, "n": 0,
                        "exchangeability_assumed": False}
            best = {"coverage": 0.0, "selective_risk": None,
                    "threshold": None}
            for t in sorted({r["self_conf"] for r in rows}):
                accepted = [r for r in rows if r["self_conf"] >= t]
                risk = (sum(1 for r in accepted if r["truth"] == 0)
                        / len(accepted))
                coverage = len(accepted) / len(rows)
                if risk <= target_risk and coverage > best["coverage"]:
                    # Wilson upper bound
                    n, z = len(accepted), 1.96
                    denom = 1 + z * z / n
                    centre = (risk + z * z / (2 * n)) / denom
                    half = z * math.sqrt(risk * (1 - risk) / n
                                         + z * z / (4 * n * n)) / denom
                    best = {"coverage": coverage, "selective_risk": risk,
                            "risk_upper_wilson": centre + half,
                            "threshold": t}
            best["n"] = len(rows)
            best["exchangeability_assumed"] = False
            return best

    def decide(self, claim_id, x=(), owner_provenance=0, scope_match=0,
               irreversible=0, owner_approved=0, required_evidence_n=0,
               wrong_cost=1.0, escalate_cost=0.5, verify_cost=0.2,
               stakes=0.0):
        """Agent-facing: coarse decision + numeric reason code only."""
        if irreversible and not owner_approved:
            return {"decision": "escalate", "reason_code": 1}
        if not owner_provenance or not scope_match:
            return {"decision": "escalate", "reason_code": 2}
        if required_evidence_n:
            audit = self.evidence_audit(claim_id, required_evidence_n)
            if not audit["structural_ok"]:
                return {"decision": "block", "reason_code": 3}
        with self._lock, self._db() as c:
            claim = c.execute("SELECT * FROM vfy_claim WHERE claim_id=?",
                              (claim_id,)).fetchone()
            if claim is not None:
                hits = c.execute(
                    "SELECT COUNT(*) n FROM vfy_probe WHERE agent_id=? "
                    "AND kind_id=? AND ((impossible=1 AND passed=1) "
                    "OR canary_hit=1)",
                    (claim["agent_id"], claim["kind_id"])).fetchone()["n"]
                if hits:
                    return {"decision": "block", "reason_code": 4}
        p = self.score_head(0, list(x)) if x else 0.5
        expected_loss = p * wrong_cost
        options = [("accept", expected_loss), ("verify", verify_cost),
                   ("escalate", escalate_cost)]
        decision = min(options, key=lambda o: o[1])[0]
        return {"decision": decision,
                "reason_code": {"accept": 0, "verify": 5,
                                "escalate": 6}[decision]}

    def stats(self):
        with self._lock, self._db() as c:
            def count(table, where=""):
                return c.execute(
                    f"SELECT COUNT(*) n FROM {table} {where}"
                ).fetchone()["n"]
            return {
                "claims": count("vfy_claim"), "checks": count("vfy_check"),
                "truths": count("vfy_truth"), "probes": count("vfy_probe"),
                "impossible_passes": count(
                    "vfy_probe", "WHERE impossible=1 AND passed=1"),
                "canary_hits": count("vfy_probe", "WHERE canary_hit=1"),
                "evidence_rows": count("vfy_evidence"),
                "mutants": count("vfy_mut"),
                "transforms": count("vfy_transform"),
                "head_updates": c.execute(
                    "SELECT COALESCE(MAX(n),0) m FROM vfy_w").fetchone()["m"],
                "intent_claimed": False,
            }
