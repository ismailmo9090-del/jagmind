"""Creativity: conceptual blending (round 11).

Generation and evaluation are different operations (Guilford;
Campbell/Simonton blind variation + selective retention). The brain
couples default-mode generation with executive evaluation (Beaty).
Conceptual blending (Fauconnier & Turner): two input spaces, a
generic space of shared structure, selective projection, emergent
inferences in neither input. Good mapping is relational (Gentner
structure-mapping), not surface similarity. Novelty alone is
worthless (Boden: novel + surprising + valuable).
"""
import json, random, sqlite3, threading, time

class Blender:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        self.rng = random.Random()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS blends(
              id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, a TEXT, b TEXT,
              generic TEXT, emergent TEXT, novelty REAL, value REAL,
              coherence REAL, retained INTEGER DEFAULT 0)""")

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def _frame(self, store, node):
        neigh = store.neighbours(node)
        return {"node": node,
                "relations": {n["name"]: n["weight"] for n in neigh},
                "field": (store.node(node) or {}).get("field", "general")}

    def blend(self, store, a=None, b=None, goal_words=()):
        nodes = store.random_nodes(limit=60)
        if len(nodes) < 4:
            return {"kind": "blend", "thought": "Too little material to blend yet."}
        if not a or not b:
            # defocused variation: distant pair, different fields
            for _ in range(20):
                x, y = self.rng.sample(nodes, 2)
                if x["field"] != y["field"]:
                    a, b = x["name"], y["name"]; break
            else:
                a, b = nodes[0]["name"], nodes[1]["name"]
        fa, fb = self._frame(store, a), self._frame(store, b)
        # generic space: shared relational structure
        generic = sorted(set(fa["relations"]) & set(fb["relations"]))
        # structure mapping score: shared relations, weighted
        coherence = round(min(1.0, sum(min(fa["relations"][g], fb["relations"][g])
                                       for g in generic) / 3.0), 3)
        # emergent: relations of each projected onto the other --
        # inferences present in neither input alone
        emergent = []
        for g in generic:
            for rel in list(fa["relations"])[:3]:
                if rel not in fb["relations"] and rel != b:
                    emergent.append(f"{b} may relate to {rel} the way {a} does, via {g}")
            for rel in list(fb["relations"])[:3]:
                if rel not in fa["relations"] and rel != a:
                    emergent.append(f"{a} may relate to {rel} the way {b} does, via {g}")
        emergent = list(dict.fromkeys(emergent))[:4]
        direct = b in fa["relations"]
        novelty = round(0.3 if direct else 0.85, 3)
        if fa["field"] == fb["field"]:
            novelty = round(novelty * 0.6, 3)
        goal = set(goal_words)
        value = round(min(1.0, 0.25 + 0.5 * coherence
                          + 0.1 * len(goal & (set(fa["relations"]) | set(fb["relations"])))
                          + 0.05 * len(emergent)), 3)
        retained = int(coherence >= 0.25 and value >= 0.45 and bool(emergent))
        with self.lock, self._db() as db:
            db.execute("INSERT INTO blends(ts,a,b,generic,emergent,novelty,"
                       "value,coherence,retained) VALUES(?,?,?,?,?,?,?,?,?)",
                       (time.time(), a, b, json.dumps(generic),
                        json.dumps(emergent), novelty, value, coherence, retained))
        if retained:
            store.link(a, b, 0.5)  # selective retention, with provenance in blends
        thought = (f"Blending '{a}' with '{b}': shared structure "
                   f"{generic or 'none found'}; emergent: "
                   f"{emergent[0] if emergent else 'nothing yet'}. "
                   f"Novelty {novelty}, value {value}, coherence {coherence} "
                   f"-> {'retained' if retained else 'let go'}.")
        return {"kind": "blend", "thought": thought, "a": a, "b": b,
                "generic_space": generic, "emergent": emergent,
                "novelty": novelty, "value": value,
                "coherence": coherence, "retained": bool(retained)}

    def stats(self):
        with self._db() as db:
            n = db.execute("SELECT COUNT(*) FROM blends").fetchone()[0]
            r = db.execute("SELECT COUNT(*) FROM blends WHERE retained=1").fetchone()[0]
        return {"blends_tried": n, "blends_retained": r}
