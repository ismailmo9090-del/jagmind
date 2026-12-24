"""Cognitive load: structural proxies, allocation not additive germane.

Study mind owns retention scheduling with caller-supplied load scalars;
missing was deriving load from structure: intrinsic proxy from an
opaque element-dependency graph compressed by learned per-element
schema (expertise collapses interactivity), extraneous components from
format (split-source search spatial/temporal/switch separate, content
redundancy vs channel redundancy separate, irrelevant salience),
germane as allocation share I/(I+E) per the 2019 redefinition, never
I+E+G. Assistance enters only as interactions with schema/intrinsic
(expertise reversal sign learned), signaling/segmenting/pre-training/
pacing moderators sign-free, overload I x E curvature so format costs
bite mainly at high intrinsic. All head weights zero-start: every
format predicts 0.5 retention/transfer before lived episodes, no
literature effect size seeded. Structural proxies are not measured
load, split-attention load mediation unconfirmed, felt effort not
claimed; garbage dependency graph, garbage intrinsic proxy.
"""
import json
import math
import sqlite3
import threading
import time

HEADS = ("retention", "transfer", "effort", "log_time")


class CognitiveLoadMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.RLock()
        with self._lock, self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS cload_w(
              head TEXT, feat TEXT, w REAL DEFAULT 0, n INTEGER DEFAULT 0,
              PRIMARY KEY(head, feat));
            CREATE TABLE IF NOT EXISTS cload_schema(
              element_id INTEGER PRIMARY KEY, s REAL DEFAULT 0,
              n INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS cload_ep(
              id INTEGER PRIMARY KEY AUTOINCREMENT, feats TEXT,
              elements TEXT, assistance REAL, resolved INTEGER DEFAULT 0,
              ts REAL);
            CREATE TABLE IF NOT EXISTS cload_state(
              id INTEGER PRIMARY KEY, n INTEGER DEFAULT 0,
              brier_ret REAL DEFAULT 0, brier_trans REAL DEFAULT 0);
            """)

    def _db(self):
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _schema(self, c, element_id):
        r = c.execute("SELECT s FROM cload_schema WHERE element_id=?",
                      (element_id,)).fetchone()
        return r["s"] if r else 0.0

    def _features(self, c, elements, edges, sources, fmt):
        sources = sources or {}
        fmt = fmt or {}
        novelty = {e: 1.0 - self._schema(c, e) for e in elements}
        schema_mean = (sum(1 - novelty[e] for e in elements)
                       / len(elements)) if elements else 0.0
        # connected components of required edges
        parent = {e: e for e in elements}

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for a, b, w in edges:
            if a in parent and b in parent:
                parent[find(a)] = find(b)
        comps = {}
        for e in elements:
            comps.setdefault(find(e), []).append(e)
        intrinsic = 0.0
        for comp in comps.values():
            comp_edges = [w for a, b, w in edges if a in comp and b in comp]
            mean_w = sum(comp_edges) / len(comp_edges) if comp_edges else 0.0
            val = sum(novelty[e] for e in comp) * (1.0 + mean_w) / 4.0
            intrinsic = max(intrinsic, val)
        total_novelty = sum(novelty.values())
        split_spatial = split_temporal = switches = 0.0
        for a, b, w in edges:
            sa, sb = sources.get(a, {}), sources.get(b, {})
            if sa.get("source", 0) != sb.get("source", 0):
                dist = math.hypot(sa.get("x", 0) - sb.get("x", 0),
                                  sa.get("y", 0) - sb.get("y", 0))
                split_spatial += w * dist
                split_temporal += w * abs(sa.get("onset", 0)
                                          - sb.get("onset", 0))
                switches += w
        content_red = float(fmt.get("content_overlap", 0.0)) \
            * (1.0 - float(fmt.get("mutual_need", 0.0))) * schema_mean
        channel_load = {}
        for e in elements:
            ch = sources.get(e, {}).get("channel", 0)
            channel_load[ch] = channel_load.get(ch, 0.0) + novelty[e]
        channel_red = sum(v * v for v in channel_load.values()) / 16.0
        irrelevant = sum(sources.get(e, {}).get("salience", 0.0)
                         * (1.0 - sources.get(e, {}).get("relevance", 1.0))
                         for e in elements)
        extraneous = split_spatial + content_red + channel_red + irrelevant
        assistance = float(fmt.get("assistance", 0.0))
        cue = float(fmt.get("cue", 0.0))
        segment = float(fmt.get("segment", 0.0))
        pre = float(fmt.get("preexposed", 0.0))
        pacing = float(fmt.get("pacing", 0.0))
        generation = float(fmt.get("generation", 0.0))
        share = intrinsic / (intrinsic + extraneous) \
            if (intrinsic + extraneous) > 0 else 0.0
        feats = {
            "intrinsic": intrinsic, "log_novelty": math.log1p(total_novelty),
            "split_spatial": split_spatial,
            "split_temporal": split_temporal, "switches": switches,
            "content_redundancy": content_red,
            "channel_redundancy": channel_red,
            "irrelevant": irrelevant, "extraneous": extraneous,
            "germane_share": share, "schema_mean": schema_mean,
            "assistance": assistance, "cue": cue, "segment": segment,
            "preexposed": pre, "pacing": pacing, "generation": generation,
            "cue_x_split": cue * split_spatial,
            "cue_x_irrelevant": cue * irrelevant,
            "assistance_x_schema": assistance * schema_mean,
            "assistance_x_intrinsic": assistance * intrinsic,
            "assistance_delta": float(fmt.get("assistance_delta", 0.0)),
            "segment_x_intrinsic": segment * intrinsic,
            "preexposed_x_intrinsic": pre * intrinsic,
            "pacing_x_split": pacing * split_spatial,
            "pacing_x_redundancy": pacing * (content_red + channel_red),
            "generation_x_intrinsic": generation * intrinsic,
            "intrinsic_x_extraneous": intrinsic * extraneous,
            "extraneous_sq": extraneous * extraneous,
            "intrinsic_sq": intrinsic * intrinsic,
        }
        return feats

    def _weights(self, c, head):
        return {r["feat"]: r["w"] for r in c.execute(
            "SELECT feat,w FROM cload_w WHERE head=?", (head,))}

    def _predict(self, c, feats):
        out = {}
        for head in HEADS:
            w = self._weights(c, head)
            z = sum(w.get(k, 0.0) * v for k, v in feats.items())
            if head in ("retention", "transfer"):
                out[head] = 1.0 / (1.0 + math.exp(-z))
            else:
                out[head] = z
        return out

    def assess(self, elements, edges=None, sources=None, fmt=None,
               store=True, ts=None):
        edges = edges or []
        ts = time.time() if ts is None else ts
        # sources keys may arrive as strings from JSON callers
        norm_sources = {}
        for k, v in (sources or {}).items():
            norm_sources[int(k)] = v
        with self._lock, self._db() as c:
            feats = self._features(c, elements, edges, norm_sources, fmt)
            preds = self._predict(c, feats)
            ep_id = None
            if store:
                cur = c.execute("INSERT INTO cload_ep(feats,elements,"
                                "assistance,ts) VALUES(?,?,?,?)",
                                (json.dumps(feats), json.dumps(elements),
                                 float((fmt or {}).get("assistance", 0.0)),
                                 ts))
                ep_id = cur.lastrowid
            return {"episode_id": ep_id, "features": feats,
                    "predictions": preds,
                    "germane_share": feats["germane_share"],
                    "intrinsic": feats["intrinsic"],
                    "extraneous": feats["extraneous"]}

    def observe(self, episode_id, retention=None, transfer=None,
                effort=None, time_taken=None):
        with self._lock, self._db() as c:
            e = c.execute("SELECT * FROM cload_ep WHERE id=?",
                          (episode_id,)).fetchone()
            if e is None or e["resolved"]:
                return {"trained": False}
            feats = json.loads(e["feats"])
            preds = self._predict(c, feats)
            targets = {"retention": retention, "transfer": transfer,
                       "effort": effort,
                       "log_time": math.log1p(time_taken)
                       if time_taken is not None else None}
            state = c.execute("SELECT * FROM cload_state WHERE id=1"
                              ).fetchone()
            n = state["n"] if state else 0
            eta = 1.0 / (1.0 + math.log1p(n))
            for head, y in targets.items():
                if y is None:
                    continue
                err = y - preds[head]
                denom = 1.0 + sum(v * v for v in feats.values())
                for k, v in feats.items():
                    if v == 0.0:
                        continue
                    r = c.execute("SELECT w,n FROM cload_w WHERE head=? "
                                  "AND feat=?", (head, k)).fetchone()
                    cw, cn = (r["w"], r["n"]) if r else (0.0, 0)
                    nw = max(-8.0, min(8.0, cw + eta * err * v / denom * 4.0))
                    c.execute("INSERT INTO cload_w VALUES(?,?,?,1) "
                              "ON CONFLICT(head,feat) DO UPDATE SET "
                              "w=excluded.w, n=n+1", (head, k, nw))
            # schema builds from outcome, unaided faster than assisted
            y = retention if retention is not None else transfer
            if y is not None:
                for element_id in json.loads(e["elements"]):
                    s = self._schema(c, element_id)
                    ns = max(0.0, min(1.0, s + 0.2 * (y - s)
                                      * (1.0 - 0.5 * e["assistance"])))
                    c.execute("INSERT INTO cload_schema VALUES(?,?,1) "
                              "ON CONFLICT(element_id) DO UPDATE SET "
                              "s=excluded.s, n=n+1", (element_id, ns))
            brier_ret = (preds["retention"] - retention) ** 2 \
                if retention is not None else 0.0
            brier_trans = (preds["transfer"] - transfer) ** 2 \
                if transfer is not None else 0.0
            c.execute("INSERT INTO cload_state VALUES(1,1,?,?) "
                      "ON CONFLICT(id) DO UPDATE SET n=n+1, "
                      "brier_ret=brier_ret+excluded.brier_ret, "
                      "brier_trans=brier_trans+excluded.brier_trans",
                      (brier_ret, brier_trans))
            c.execute("UPDATE cload_ep SET resolved=1 WHERE id=?",
                      (episode_id,))
            return {"trained": True, "predictions_before": preds}

    def compare(self, candidates):
        scored = []
        for cand in candidates:
            a = self.assess(cand["elements"], cand.get("edges"),
                            cand.get("sources"), cand.get("fmt"),
                            store=False)
            scored.append({"candidate_id": cand.get("candidate_id"),
                           "predictions": a["predictions"],
                           "intrinsic": a["intrinsic"],
                           "extraneous": a["extraneous"],
                           "germane_share": a["germane_share"]})
        pareto = []
        for s in scored:
            dominated = any(
                o is not s
                and o["predictions"]["retention"]
                >= s["predictions"]["retention"]
                and o["predictions"]["transfer"]
                >= s["predictions"]["transfer"]
                and o["predictions"]["effort"] <= s["predictions"]["effort"]
                and (o["predictions"]["retention"]
                     > s["predictions"]["retention"]
                     or o["predictions"]["transfer"]
                     > s["predictions"]["transfer"]
                     or o["predictions"]["effort"]
                     < s["predictions"]["effort"])
                for o in scored)
            if not dominated:
                pareto.append(s["candidate_id"])
        return {"candidates": scored, "pareto": pareto}

    def stats(self):
        with self._lock, self._db() as c:
            state = c.execute("SELECT * FROM cload_state WHERE id=1"
                              ).fetchone()
            schema = c.execute("SELECT AVG(s) a, COUNT(*) n FROM "
                               "cload_schema").fetchone()
            return {"episodes": state["n"] if state else 0,
                    "mean_schema": schema["a"] if schema["n"] else None,
                    "schema_elements": schema["n"],
                    "felt_effort_claimed": False,
                    "load_measured_claimed": False}
