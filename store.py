"""SQLite memory: thought graph, thoughts, agents, people, state."""
import hashlib, hmac, json, math, re, sqlite3, threading, time
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes(
  name TEXT PRIMARY KEY, field TEXT DEFAULT 'general',
  novelty REAL DEFAULT 0.5, visits INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS edges(
  a TEXT, b TEXT, weight REAL DEFAULT 1.0, PRIMARY KEY(a,b));
CREATE TABLE IF NOT EXISTS thoughts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT,
  text TEXT, score REAL, chain TEXT);
CREATE TABLE IF NOT EXISTS agents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, role TEXT,
  field TEXT, character TEXT DEFAULT 'friend', api_key TEXT);
CREATE TABLE IF NOT EXISTS people(
  name TEXT PRIMARY KEY, affection REAL DEFAULT 0.5,
  trust REAL DEFAULT 0.5, interactions INTEGER DEFAULT 0, last_seen REAL);
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tasks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, text TEXT,
  status TEXT DEFAULT 'pending', result TEXT, done_ts REAL);
CREATE TABLE IF NOT EXISTS episodes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT,
  person TEXT, text TEXT, words TEXT, emotion TEXT);
"""

def _locked(fn):
    def wrap(self,*a,**k):
        with self.lock:
            return fn(self,*a,**k)
    return wrap

class _Rows:
    """Materialised cursor: rows fetched under the store lock, so
    no thread ever iterates a live cursor while another writes
    on the one shared connection."""
    def __init__(self, rows, lastrowid=None, rowcount=-1):
        self._rows = list(rows); self._i = 0
        self.lastrowid = lastrowid; self.rowcount = rowcount
    def fetchone(self):
        if self._i >= len(self._rows): return None
        row = self._rows[self._i]; self._i += 1; return row
    def fetchall(self):
        rows = self._rows[self._i:]; self._i = len(self._rows)
        return rows
    def __iter__(self):
        while self._i < len(self._rows):
            yield self.fetchone()

class _LockedConn:
    """The ONE Store connection, serialised statement by statement.

    Parallel streams (thinking/feeling/consolidating) plus request
    threads all share this connection. Unserialised, an unlocked
    writer's commit() committed another thread's half-finished
    transaction and the owner then died with "cannot commit - no
    transaction is active"; live cursors interleaved with writes
    returned torn rows (weight=None in graph_path). Every
    statement now runs under the store RLock and SELECT rows are
    materialised before the lock is released. Multi-statement
    mutators additionally hold the lock via @_locked, so their
    transaction is atomic against other threads. Commit bumps a
    generation counter that read caches key on: a cached read is
    never served across a committed write to the tables it reads
    (nodes/edges/episodes/relations). A commit that only read, or
    only wrote the state table (tick_count, homeostasis snapshot
    -- bookkeeping no cached read touches), does not bump: the
    predictor commits after every read and tick() persists its
    counter before generating, so unconditional bumping left the
    neighbour/edge cache cold at the start of every tick and
    every gated retry, and surface latency paid full BFS scans
    each time. An unrecognised write shape still bumps."""
    _WRITE = re.compile(
        r"^\s*(?:INSERT\s+INTO|REPLACE\s+INTO|UPDATE|"
        r"DELETE\s+FROM)\s+\"?(\w+)", re.I)
    def __init__(self, raw, lock, store):
        self._raw = raw; self._lock = lock; self._store = store
        self._pending_graph_write = False
    def _note(self, sql):
        head = sql.lstrip()[:8].upper()
        if head.startswith(("INSERT", "UPDATE", "DELETE",
                            "REPLACE")):
            m = self._WRITE.match(sql)
            if not m or m.group(1).lower() != "state":
                self._pending_graph_write = True
    @property
    def row_factory(self): return self._raw.row_factory
    @row_factory.setter
    def row_factory(self, value): self._raw.row_factory = value
    @property
    def in_transaction(self): return self._raw.in_transaction
    def execute(self, sql, params=()):
        with self._lock:
            self._note(sql)
            cur = self._raw.execute(sql, params)
            return _Rows(cur.fetchall(), cur.lastrowid, cur.rowcount)
    def executemany(self, sql, seq):
        with self._lock:
            self._note(sql)
            cur = self._raw.executemany(sql, seq)
            return _Rows([], cur.lastrowid, cur.rowcount)
    def executescript(self, script):
        with self._lock:
            self._raw.executescript(script)
            self._pending_graph_write = False
            self._store._commit_gen += 1
            return _Rows([])
    def commit(self):
        with self._lock:
            self._raw.commit()
            if self._pending_graph_write:
                self._pending_graph_write = False
                self._store._commit_gen += 1
    def rollback(self):
        with self._lock:
            self._raw.rollback()
            self._pending_graph_write = False
            self._store._commit_gen += 1
    def close(self):
        with self._lock:
            self._raw.close()


class Store:
    def __init__(self, path=DB_PATH):
        self.lock = threading.RLock()
        self.db_path = path
        self._commit_gen = 0
        self._read_cache = {}
        self._rebuild_guard = threading.Lock()
        self._emb_guard = threading.Lock()
        self.db = _LockedConn(
            sqlite3.connect(path, check_same_thread=False,
                            timeout=30), self.lock, self)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        # NORMAL with WAL: fsync at checkpoint, not per commit.
        # OFF could lose or corrupt recent commits on a crash;
        # NORMAL keeps durability at near-OFF cost for this
        # write pattern (many small commits per tick/observe).
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("PRAGMA cache_size=-8000")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        _acols = [r[1] for r in self.db.execute(
            "PRAGMA table_info(agents)")]
        if "scope" not in _acols:
            # Agent key scope: legacy rows were owner-issued
            # in practice, so they keep trusted 'agent' scope;
            # new unauthenticated local connects are minted
            # 'pending' and cannot open write routes.
            self.db.execute(
                "ALTER TABLE agents ADD COLUMN scope "
                "TEXT DEFAULT 'agent'")
        cols = [r[1] for r in self.db.execute("PRAGMA table_info(nodes)")]
        if "last_used" not in cols:
            self.db.execute("ALTER TABLE nodes ADD COLUMN last_used REAL")
        if "support" not in cols:
            # Episodes a word was actually lived in, kept on the node
            # so grounding checks never rescan episode history.
            self.db.execute(
                "ALTER TABLE nodes ADD COLUMN support INTEGER DEFAULT 0")
            from collections import Counter
            support = Counter()
            for r in self.db.execute("SELECT words FROM episodes"):
                for w in set(json.loads(r["words"] or "[]")):
                    support[w] += 1
            self.db.executemany(
                "UPDATE nodes SET support=? WHERE name=?",
                [(n, w) for w, n in support.items()])
        if "lived_support" not in cols:
            # Episodes actually lived, kept apart from support:
            # corpus ingest raises support to 2 for every book
            # word, which grounded obscure leaves as if lived.
            self.db.execute(
                "ALTER TABLE nodes ADD COLUMN "
                "lived_support INTEGER DEFAULT 0")
            from collections import Counter
            lived = Counter()
            for r in self.db.execute("SELECT words FROM episodes"):
                for w in set(json.loads(r["words"] or "[]")):
                    lived[w] += 1
            self.db.executemany(
                "UPDATE nodes SET lived_support=? WHERE name=?",
                [(n, w) for w, n in lived.items()])
        ecols=[r[1] for r in self.db.execute("PRAGMA table_info(episodes)")]
        if "fragile" not in ecols:
            self.db.execute("ALTER TABLE episodes ADD COLUMN fragile INTEGER DEFAULT 1")
        if "replays" not in ecols:
            self.db.execute("ALTER TABLE episodes ADD COLUMN replays INTEGER DEFAULT 0")
        if "emotion" not in ecols:
            # Emotional tag of the lived moment (the feeling state
            # when it was encoded); recall is mood-congruent, so
            # the tag must be stored with the episode, not guessed
            # from its words later. Old episodes stay NULL.
            self.db.execute("ALTER TABLE episodes ADD COLUMN emotion TEXT")
        # Sleep/forgetting state, additive: stability is the
        # episode's forgetting time-constant in days, utility
        # its sleep-measured usefulness, gist_words the meaning
        # trace that outlasts the verbatim episode, faded the
        # honest-forgetting flag (row/provenance kept, recall
        # no longer surfaces it). Legacy rows stay NULL and
        # retrievability() derives a conservative stability.
        _ecols = [r[1] for r in
                  self.db.execute("PRAGMA table_info(episodes)")]
        for _col, _type in (("stability", "REAL"),
                            ("utility", "REAL"),
                            ("gist_words", "TEXT"),
                            ("faded", "INTEGER DEFAULT 0"),
                            ("recalls", "INTEGER DEFAULT 0"),
                            ("future_relevance", "REAL"),
                            ("last_access", "REAL"),
                            # selective-encoding outcome and the
                            # 8 signals behind it (observability),
                            # plus sources merged into this
                            # episode by dedup (provenance kept,
                            # original row never overwritten)
                            ("encoding", "TEXT"),
                            ("keep_score", "REAL"),
                            ("signals", "TEXT"),
                            ("also_sources", "TEXT")):
            if _col not in _ecols:
                self.db.execute(
                    f"ALTER TABLE episodes ADD COLUMN "
                    f"{_col} {_type}")
        _xcols = [r[1] for r in
                  self.db.execute("PRAGMA table_info(edges)")]
        if "faded" not in _xcols:
            self.db.execute(
                "ALTER TABLE edges ADD COLUMN "
                "faded INTEGER DEFAULT 0")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS embeddings(
          word TEXT PRIMARY KEY, vector TEXT, updated REAL);
        CREATE TABLE IF NOT EXISTS relations(
          a TEXT, rel TEXT, b TEXT, weight REAL DEFAULT 1.0,
          evidence TEXT, PRIMARY KEY(a,rel,b));
        CREATE TABLE IF NOT EXISTS provenance(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, agent TEXT,
          task TEXT, candidate TEXT, words TEXT, links TEXT,
          relations TEXT);
        CREATE TABLE IF NOT EXISTS feedback_records(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
          agent TEXT, thought TEXT, worked INTEGER,
          provenance_id INTEGER, confidence REAL,
          features TEXT, result TEXT);
        """)
        pcols=[r[1] for r in
               self.db.execute("PRAGMA table_info(provenance)")]
        if "confidence" not in pcols:
            # Calibration: the confidence reported for this
            # candidate and the features behind it, persisted
            # so feedback is worked against the prediction
            # that was actually made, not reconstructed later.
            self.db.execute(
                "ALTER TABLE provenance ADD COLUMN "
                "confidence REAL")
            self.db.execute(
                "ALTER TABLE provenance ADD COLUMN "
                "features TEXT")
        if "agent_id" not in pcols:
            # Provenance is bound to the earning agent's id,
            # never its display name (Mahnoor F3): a second
            # agent connecting under the same name must not
            # inherit the first agent's provenance rows.
            self.db.execute(
                "ALTER TABLE provenance ADD COLUMN "
                "agent_id INTEGER")
        ncols=[r[1] for r in self.db.execute("PRAGMA table_info(nodes)")]
        if "source" not in ncols:
            # Provenance: 'lived' (sensed/task) vs book knowledge
            # ('conceptnet'/'wordnet' corpus). Corpus nodes are
            # known, not lived; the distinction must stay visible.
            self.db.execute("ALTER TABLE nodes ADD COLUMN "
                            "source TEXT DEFAULT 'lived'")
        ecols2=[r[1] for r in self.db.execute("PRAGMA table_info(edges)")]
        if "lived" not in ecols2:
            # Corpus links must not be dream-downscaled/pruned like
            # lived links, and a lived reinforcement promotes a
            # corpus link to lived (see link()).
            self.db.execute("ALTER TABLE edges ADD COLUMN "
                            "lived INTEGER DEFAULT 1")
        # Belief versioning, additive on both belief tables: a
        # deliberate adjustment (feedback, belief revision, a
        # failed intervention) keeps the version it superseded
        # -- previous strength/evidence, the tick it was
        # superseded at, and a capped JSON history list -- in
        # exactly the shape deep_mind.belief_versions reads.
        # Old DBs/snapshots gain NULL columns; rows without a
        # recorded revision carry no history, never a fabricated
        # one. Corpus ingest names its columns, so it is
        # untouched by the extra ones.
        for _table in ("edges", "relations"):
            _cols = [r[1] for r in self.db.execute(
                f"PRAGMA table_info({_table})")]
            for _col, _type in (("previous_weight", "REAL"),
                                ("previous_evidence", "TEXT"),
                                ("weakened_tick", "INTEGER"),
                                ("history", "TEXT")):
                if _col not in _cols:
                    self.db.execute(
                        f"ALTER TABLE {_table} ADD COLUMN "
                        f"{_col} {_type}")
        # updated_ts stamps lived graph learning so the
        # persistence journal can carry graph/fact/provenance
        # rows changed since the base snapshot instead of
        # losing up to a fold window of learning on redeploy.
        # Book/corpus rows stay NULL and are never journaled.
        for _table in ("nodes", "edges", "relations"):
            _cols = [r[1] for r in self.db.execute(
                f"PRAGMA table_info({_table})")]
            if "updated_ts" not in _cols:
                self.db.execute(
                    f"ALTER TABLE {_table} ADD COLUMN "
                    f"updated_ts REAL")
        # mechanism-pool fidelity (Zoya, 2026-12-30):
        # typed relations retain the specific verb,
        # third argument, preposition, polarity,
        # connective and source kind, not only the
        # collapsed rel class; additive, old rows NULL
        _rcols = [r[1] for r in self.db.execute(
            "PRAGMA table_info(relations)")]
        for _col, _type in (("verb", "TEXT"),
                            ("arg3", "TEXT"),
                            ("prep", "TEXT"),
                            ("polarity", "INTEGER"),
                            ("connective", "TEXT"),
                            ("source_kind", "TEXT")):
            if _col not in _rcols:
                self.db.execute(
                    f"ALTER TABLE relations ADD COLUMN "
                    f"{_col} {_type}")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_relations_a "
                        "ON relations(a)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_relations_b "
                        "ON relations(b)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_nodes_visits "
                        "ON nodes(visits DESC)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_nodes_created "
                        "ON nodes(created DESC)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_edges_lived "
                        "ON edges(weight DESC) WHERE lived=1")
        self.db.execute("""CREATE TABLE IF NOT EXISTS somatic_markers(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, thought TEXT,
          chain TEXT, need TEXT, outcome REAL)""")
        # Whole facts, not co-occurring words: a fact is a statement
        # with a typed relation and a problem-structure signature
        # (goal class, constraint kinds, mechanism) so retrieval can
        # match structure across domains, not just word overlap.
        self.db.execute("""CREATE TABLE IF NOT EXISTS facts(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT,
          text TEXT, subject TEXT, rel TEXT, object TEXT,
          goal TEXT, constraints TEXT, mechanism TEXT,
          emotion TEXT, words TEXT, strength REAL DEFAULT 1.0)""")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_facts_goal "
                        "ON facts(goal)")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_facts_subject "
                        "ON facts(subject)")
        self.db.execute("CREATE INDEX IF NOT EXISTS "
                        "idx_episodes_source_id "
                        "ON episodes(source, id DESC)")
        # Procedural memory (blueprint 4D) and reflection
        # records (section 10): structured slots, supporting
        # memory ids, provenance. Originals are never
        # overwritten; reflections supersede by link only.
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS procedures(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
          updated REAL, name TEXT, preconditions TEXT,
          steps TEXT, expected_results TEXT,
          limitations TEXT, failure_cases TEXT,
          validation_method TEXT, support_ids TEXT,
          success_count INTEGER DEFAULT 0,
          failure_count INTEGER DEFAULT 0,
          confidence REAL DEFAULT 0.5, provenance TEXT,
          words TEXT);
        CREATE TABLE IF NOT EXISTS reflections(
          id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL,
          claim_entities TEXT, claim_relations TEXT,
          evidence_ids TEXT, confidence REAL,
          derived_from TEXT, scope_words TEXT,
          contradicts_ids TEXT, superseded_by INTEGER);
        -- Curiosity gaps (blueprint section 7) and agent
        -- dispatches (sections 9/11/12): JagMind proposes,
        -- the calling agent executes and reports back. A gap
        -- signature dedups re-asking; a dispatch signature
        -- makes repeating a failed/denied action unchanged
        -- structurally refused, not merely discouraged.
        CREATE TABLE IF NOT EXISTS cognitive_gaps(
          signature TEXT PRIMARY KEY, gap_type TEXT,
          entities TEXT, unknowns TEXT, components TEXT,
          priority REAL, status TEXT DEFAULT 'open',
          attempts INTEGER DEFAULT 0,
          refractory_until REAL DEFAULT 0,
          support_ids TEXT, created REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS dispatches(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          signature TEXT, kind TEXT, status TEXT,
          payload TEXT, budget_units REAL DEFAULT 1.0,
          requires_approval INTEGER DEFAULT 0,
          approved INTEGER DEFAULT 0,
          simulated INTEGER, created REAL, deadline REAL,
          reported_at REAL, outcome TEXT);
        CREATE INDEX IF NOT EXISTS idx_dispatch_sig
          ON dispatches(signature, status);
        CREATE TABLE IF NOT EXISTS world_models(
          model_id TEXT PRIMARY KEY, objective TEXT,
          record TEXT, simulated INTEGER DEFAULT 0,
          created REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS sim_traces(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          model_id TEXT, scenario TEXT, record TEXT,
          simulated INTEGER DEFAULT 1, created REAL);
        CREATE INDEX IF NOT EXISTS idx_sim_traces_model
          ON sim_traces(model_id, id DESC);
        CREATE TABLE IF NOT EXISTS hypotheses(
          hypothesis_id TEXT PRIMARY KEY, grp TEXT,
          record TEXT, confidence REAL, status TEXT,
          simulated INTEGER DEFAULT 0,
          created REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS model_predictions(
          prediction_id TEXT PRIMARY KEY, model_id TEXT,
          record TEXT, confidence REAL, status TEXT,
          simulated INTEGER DEFAULT 0,
          created REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS problem_workspaces(
          workspace_id TEXT PRIMARY KEY, objective TEXT,
          record TEXT, created REAL, updated REAL);
        """)
        # Dispatch ownership (Mahnoor F3): a dispatch is
        # bound to the principal whose task created it;
        # only that agent (or the owner) may report it
        # back. Legacy rows stay NULL = unbound, which the
        # report path treats as owner-only when auth is on.
        _dcols = [r[1] for r in self.db.execute(
            "PRAGMA table_info(dispatches)")]
        for _col, _type in (("owner_kind", "TEXT"),
                            ("owner_agent_id", "INTEGER"),
                            ("owner_name", "TEXT")):
            if _col not in _dcols:
                self.db.execute(
                    f"ALTER TABLE dispatches ADD COLUMN "
                    f"{_col} {_type}")
        self.db.commit()

    # ---- belief versioning ----
    _VERSION_COLS = ("previous_weight", "previous_evidence",
                     "weakened_tick", "history")

    def _belief_tick(self, tick=None):
        """Tick a revision happened at: the caller's lived tick
        when given, else the persisted tick_count, else None
        (unknown stays unknown, never invented)."""
        if tick is not None:
            try:
                return int(tick)
            except (TypeError, ValueError):
                return None
        try:
            stored = self.get_state("tick_count")
            return int(stored) if stored is not None else None
        except Exception:
            return None

    @staticmethod
    def _version_entry(strength, evidence, tick, reason=None):
        entry = {"strength": round(float(strength), 4)}
        if evidence:
            entry["evidence"] = str(evidence)[:240]
        if tick is not None:
            entry["tick"] = tick
        if reason:
            entry["reason"] = str(reason)[:240]
        entry["ts"] = round(time.time(), 3)
        return entry

    @staticmethod
    def _append_history(existing, entry, cap=8):
        """Capped JSON history list, oldest versions dropped
        first; a corrupt/legacy value starts fresh rather than
        blocking the revision being recorded."""
        try:
            hist = json.loads(existing or "[]")
            if not isinstance(hist, list):
                hist = []
        except Exception:
            hist = []
        hist = [h for h in hist if isinstance(h, dict)]
        return json.dumps((hist + [entry])[-cap:])

    @classmethod
    def _row_with_versions(cls, row):
        """Decode a belief row for readers: history JSON becomes
        the list deep_mind.belief_versions walks, and empty
        version fields are dropped so unrevised rows keep their
        exact old shape (payload-lean, additive only)."""
        out = dict(row)
        hist = out.get("history")
        if isinstance(hist, str):
            try:
                hist = json.loads(hist or "[]")
            except Exception:
                hist = []
        if hist:
            out["history"] = [dict(h) for h in hist
                              if isinstance(h, dict)]
        else:
            out.pop("history", None)
        for col in cls._VERSION_COLS[:3]:
            if out.get(col) is None:
                out.pop(col, None)
        return out

    # ---- graph ----
    @_locked
    def add_node(self, name, field="general", novelty=0.5):
        name = name.strip().lower()
        if not name:
            return name
        # One ingestion gate: function words (EN + Hinglish) are
        # grammar, never nodes -- enforced here so no caller
        # (observe, corpus, phrases, tasks) can pollute the graph.
        from predict import STOP
        if name in STOP:
            return name
        self.db.execute(
            "INSERT INTO nodes(name,field,novelty,created,"
            "updated_ts) VALUES(?,?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET "
            "novelty=MAX(novelty,excluded.novelty), "
            # general upgrades to any real field; the weak sensed
            # default education also yields to a known/strong field
            # (insurance must not stay education forever), and a
            # corpus-guessed field yields while the word is still
            # barely lived (welcome="mind" from the book must not
            # freeze against lived shop context), but a strong
            # lived field is never overwritten.
            "field=CASE WHEN (field='general' "
            "AND excluded.field<>'general') OR (field='education' "
            "AND excluded.field NOT IN ('general','education')) "
            "OR (source IN ('conceptnet','wordnet') "
            "AND lived_support<2 AND excluded.field NOT IN "
            "('general','world','name','chunk','coined')) "
            "THEN excluded.field ELSE field END, "
            "updated_ts=excluded.updated_ts",
            (name, field, novelty, time.time(), time.time()))
        self.db.commit()
        return name

    @_locked
    def repair_fields(self, seed_fields=None):
        """One idempotent sweep for memory learned before field
        inference existed: seed/lexicon words stuck at "general"
        (trust/care/life on the live DB) take their known field, and
        other general concepts take a field only when >=2 neighbours
        of one field dominate their links (>=60% of vote weight).
        Strong fields (world/name/learned) are never overwritten;
        the weak sensed default "education" yields to a known field
        (live "life" was education-tagged), and
        glue verbs stay general. Field alone never grounds a word."""
        from meaning import FIELD_LEXICON, is_concept
        known = dict(FIELD_LEXICON)
        known.update(seed_fields or {})  # seed wins over lexicon
        fixed = 0
        for word, field in known.items():
            cur = self.db.execute(
                "UPDATE nodes SET field=? WHERE name=? AND "
                "((field IN ('general','education') "
                "OR field IS NULL OR field='') "
                "OR (source IN ('conceptnet','wordnet') "
                "AND lived_support<2)) AND field IS NOT ?",
                (field, word, field))
            fixed += cur.rowcount
        names = self.repair_names(seed_fields)
        # Propagation scans every edge; at corpus scale that is a
        # startup tax on every cold boot. Run it until it has
        # converged once on a large graph, then only the cheap
        # lexicon/name sweeps above run per start.
        total = self.db.execute(
            "SELECT COUNT(*) FROM nodes").fetchone()[0]
        if total > 5000 and self.get_state("field_propagation_done"):
            self.db.commit()
            return {"known": fixed, "propagated": 0, "names": names}
        # neighbour propagation from a snapshot (no in-sweep cascade)
        fields = {r["name"]: r["field"] for r in
                  self.db.execute("SELECT name, field FROM nodes")}
        votes = {}
        for r in self.db.execute(
                "SELECT a, b, weight FROM edges WHERE a<b "
                "AND COALESCE(faded,0)=0"):
            for word, other in ((r["a"], r["b"]), (r["b"], r["a"])):
                if fields.get(word) not in ("general", None, ""):
                    continue
                if not is_concept(word):
                    continue
                f = fields.get(other)
                if f in (None, "", "general", "world", "name",
                          "chunk", "coined"):
                    continue
                v = votes.setdefault(word, {})
                cnt, wt = v.get(f, (0, 0.0))
                v[f] = (cnt + 1, wt + min(r["weight"] or 0.0, 2.0))
        propagated = 0
        for word, v in votes.items():
            ranked = sorted(v.items(), key=lambda kv: -kv[1][1])
            (top_f, (top_n, top_w)), total = ranked[0], \
                sum(w for _, w in v.values())
            second = ranked[1][1][1] if len(ranked) > 1 else 0.0
            if top_n >= 2 and top_w >= 1.0 and top_w > second \
                    and total and top_w / total >= 0.6:
                self.db.execute(
                    "UPDATE nodes SET field=? WHERE name=? AND "
                    "field='general'", (top_f, word))
                propagated += 1
        if total > 5000:
            self.set_state("field_propagation_done", "1")
        self.db.commit()
        return {"known": fixed, "propagated": propagated,
                "names": names}

    @_locked
    def repair_names(self, seed_fields=None, words=None):
        """Coined/proper names are not concepts, however often lived.

        Episodes keep their original case, so aggregate orthographic
        evidence over lived text decides: a word capitalised as a
        name at least twice and in >=34% of its mentions is demoted
        to the junk "name" field (a live team name had become an
        education associate); a "name" word later written lowercase
        in >=3 mentions with capital share <34% is rehabilitated to
        general, so one emphatic capital cannot exile a common noun
        forever. Lexicon/seed words are never demoted."""
        from collections import Counter
        from meaning import FIELD_LEXICON, proper_evidence
        protected = set(FIELD_LEXICON) | set(seed_fields or {})
        cap, lower = Counter(), Counter()
        for r in self.db.execute(
                "SELECT text FROM episodes ORDER BY id DESC "
                "LIMIT 2000"):
            c, l = proper_evidence(r["text"])
            cap.update(c); lower.update(l)
        changed = 0
        for word in (words if words is not None
                     else set(cap) | set(lower)):
            if word in protected:
                continue
            node = self.node(word)
            if not node:
                continue
            c, l = cap.get(word, 0), lower.get(word, 0)
            share = c / (c + l) if c + l else 0
            if node["field"] != "name" and c >= 2 and share >= 0.34:
                self.db.execute(
                    "UPDATE nodes SET field='name' WHERE name=?",
                    (word,))
                changed += 1
            elif node["field"] == "name" and l >= 3 and share < 0.34:
                self.db.execute(
                    "UPDATE nodes SET field='general' WHERE name=?",
                    (word,))
                changed += 1
        self.db.commit()
        return changed

    @_locked
    def repair_request_edges(self):
        """Decay lived edges whose only evidence is adjacency inside
        request episodes (ingredient lists an asker juxtaposed).
        Edges also seen in lived/sensed episodes, typed relations,
        or book knowledge keep their strength; the decayed edge
        stays as a faint trace, not erased memory. Idempotent."""
        from meaning import REQUEST_SOURCES, pair_compatible
        req_pairs, lived_pairs = set(), set()
        for r in self.db.execute(
                "SELECT source, words FROM episodes "
                "ORDER BY id DESC LIMIT 2000"):
            ws = json.loads(r["words"] or "[]")
            pairs = {frozenset((a, b)) for a, b in zip(ws, ws[1:])
                     if a != b}
            if r["source"] in REQUEST_SOURCES:
                req_pairs |= pairs
            else:
                lived_pairs |= pairs
        # co_observed rows label adjacency itself; they are
        # not typed-relation evidence and must not exempt a
        # request-only weld from decay
        rel_pairs = {frozenset((r["a"], r["b"])) for r in
                     self.db.execute(
                         "SELECT a, b FROM relations "
                         "WHERE rel<>'co_observed'")}
        book = {r["name"] for r in self.db.execute(
            "SELECT name FROM nodes WHERE source IN "
            "('conceptnet','wordnet') AND NOT lived_support")}
        field = {r["name"]: r["field"] for r in self.db.execute(
            "SELECT name, field FROM nodes")}
        decayed = 0
        _tick = self._belief_tick()
        for r in self.db.execute(
                "SELECT a, b, weight, history FROM edges "
                "WHERE lived=1 AND weight>0.2").fetchall():
            pair = frozenset((r["a"], r["b"]))
            if (pair in req_pairs and pair not in lived_pairs
                    and pair not in rel_pairs
                    and not pair_compatible(
                        field.get(r["a"], "general"),
                        field.get(r["b"], "general"))
                    and r["a"] not in book and r["b"] not in book):
                # the decay is a belief revision too: the
                # pre-repair strength stays reachable
                _ev = ("request-only adjacency: no lived "
                       "episode, typed relation or book "
                       "evidence held this link")
                self.db.execute(
                    "UPDATE edges SET weight=0.2, "
                    "previous_weight=?, previous_evidence=?, "
                    "weakened_tick=?, history=? "
                    "WHERE a=? AND b=?",
                    (r["weight"], _ev, _tick,
                     self._append_history(
                         r["history"],
                         self._version_entry(
                             r["weight"], _ev, _tick,
                             reason="request-edge repair")),
                     r["a"], r["b"]))
                decayed += 1
        self.db.commit()
        return decayed

    @_locked
    def link(self, a, b, w=1.0):
        a, b = a.strip().lower(), b.strip().lower()
        from predict import STOP
        if a == b or not a or not b or a in STOP or b in STOP:
            return
        for x, y in ((a, b), (b, a)):
            self.db.execute(
                "INSERT INTO edges(a,b,weight,lived,updated_ts) "
                "VALUES(?,?,?,1,?) "
                "ON CONFLICT(a,b) DO UPDATE SET "
                "weight=weight+excluded.weight, lived=1, faded=0, "
                "updated_ts=excluded.updated_ts",
                (x, y, w, time.time()))
        self.db.commit()


    def _cached_read(self, key, builder, ttl=2.0):
        """Read cache keyed on the commit generation: graph_path
        BFS asked neighbours() ~1,400x per tick and coherence
        re-asked edge_weight/episode_pair per candidate pair, each
        a SQL round trip on the shared connection. Entries die on
        the next committed write (generation bump in _LockedConn),
        so a read is never served across a write. Graph reads
        pass a long ttl: with the 2s default every spaced live
        ask rebuilt the whole typed frontier cold (5-13s asks),
        while the generation check already guards correctness."""
        gen = self._commit_gen
        hit = self._read_cache.get(key)
        if hit and hit[0] == gen and time.time() - hit[1] < ttl:
            return hit[2]
        value = builder()
        if len(self._read_cache) > 4096:
            self._read_cache.clear()
        # a write may have committed while building: only cache
        # when the generation is still the one we read under
        if self._commit_gen == gen:
            self._read_cache[key] = (gen, time.time(), value)
        return value

    @staticmethod
    def _copy_rows(rows):
        """Copy cached belief rows out, history entries included,
        so a caller mutating its row cannot rewrite the cache."""
        out = []
        for r in rows:
            d = dict(r)
            if isinstance(d.get("history"), list):
                d["history"] = [dict(h) for h in d["history"]]
            out.append(d)
        return out

    def neighbours(self, name, limit=30):
        # Lived links first: corpus edge weights saturate near the
        # cap (22 of water's 28 links at ~1.57), so weight-only
        # ordering truncated the mind's own lived neighbours out
        # of the pool and book cliques answered every task.
        def build():
            rows = self.db.execute(
                "SELECT e.b AS name, e.weight, e.lived, n.field, "
                "n.novelty, n.visits, n.support, "
                "e.previous_weight, e.previous_evidence, "
                "e.weakened_tick, e.history "
                "FROM edges e JOIN nodes n ON n.name=e.b WHERE e.a=? "
                "AND COALESCE(e.faded,0)=0 "
                "ORDER BY e.lived DESC, e.weight DESC LIMIT ?",
                (name.lower(), limit * 2)).fetchall()
            from predict import STOP
            return [self._row_with_versions(r) for r in rows
                    if r["name"] not in STOP][:limit]
        return self._copy_rows(self._cached_read(
            ("neighbours", name.lower(), limit), build, ttl=120))

    def neighbours_light(self, name, limit=30):
        """Name+weight only, no nodes JOIN: graph_path BFS asked
        neighbours() ~850x/tick and used nothing else. Same
        ordering, STOP filter and commit-generation cache."""
        def build():
            rows = self.db.execute(
                "SELECT b AS name, weight FROM edges WHERE a=? "
                "AND COALESCE(faded,0)=0 "
                "ORDER BY lived DESC, weight DESC LIMIT ?",
                (name.lower(), limit * 2)).fetchall()
            from predict import STOP
            return [dict(r) for r in rows
                    if r["name"] not in STOP][:limit]
        return [dict(r) for r in self._cached_read(
            ("neighbours_light", name.lower(), limit), build,
            ttl=120)]

    def degrees(self, names):
        """Real graph degree per word (fan effect). The 300-node
        dashboard window reports 0 connections for corpus words,
        which gave hub words like fish/ocean no damping at all."""
        names = [n.lower() for n in dict.fromkeys(names) if n]
        if not names:
            return {}
        q = ",".join("?" * len(names))
        return {r["a"]: r["c"] for r in self.db.execute(
            f"SELECT a, COUNT(*) c FROM edges WHERE a IN ({q}) "
            "GROUP BY a", names)}

    def node(self, name):
        def build():
            r = self.db.execute(
                "SELECT * FROM nodes WHERE name=?",
                (name.lower(),)).fetchone()
            return dict(r) if r else None
        hit = self._cached_read(("node", name.lower()), build,
                                ttl=120)
        return dict(hit) if hit else None

    def node_fields(self, names):
        """Batch field lookup: an ask frontier checks junk/
        name/chunk for hundreds of hop endpoints; one query
        for the batch instead of a node() round trip each."""
        names = [n.lower() for n in dict.fromkeys(names) if n]
        if not names:
            return {}
        q = ",".join("?" * len(names))
        return {r["name"]: r["field"] for r in self.db.execute(
            f"SELECT name, field FROM nodes WHERE name IN ({q})",
            names)}

    @_locked
    def visit(self, name):
        self.db.execute("UPDATE nodes SET visits=visits+1, last_used=?, "
                        "novelty=MAX(0.05, novelty*0.92) WHERE name=?",
                        (time.time(), name.lower()))
        self.db.commit()
        # Keep the 60s graph cache honest in place: fill fatigue
        # reads visits from that snapshot, so a burst of tasks
        # inside one cache window saw visits frozen and returned
        # identical seed tails however steep fatigue was. Mirror
        # the update into the cached node instead of dropping
        # the cache (rebuilding it per task is a corpus tax).
        cache = getattr(self, "_graph_cache", None)
        if cache:
            for n in cache[2].get("nodes", []):
                if n["name"] == name.lower():
                    n["visits"] = n.get("visits", 0) + 1
                    n["novelty"] = max(0.05,
                                       n.get("novelty", 0.5) * 0.92)
                    break

    def visit_many(self, names):
        """Batched visit: one UPDATE + one commit for a whole
        task's words (latency L2). Per-word visit() committed
        ~16 times mid-request and each commit invalidated the
        read caches the same request still needed. Behaviour
        per word is identical to visit(): visits+1, novelty
        decay, graph-cache mirror updated in place."""
        uniq=[n.lower() for n in dict.fromkeys(names or [])
              if n]
        if not uniq:
            return 0
        now=time.time()
        self.db.executemany(
            "UPDATE nodes SET visits=visits+1, last_used=?, "
            "novelty=MAX(0.05, novelty*0.92) WHERE name=?",
            [(now,n) for n in uniq])
        self.db.commit()
        cache=getattr(self,"_graph_cache",None)
        if cache:
            wanted=set(uniq)
            for n in cache[2].get("nodes",[]):
                if n["name"] in wanted:
                    n["visits"]=n.get("visits",0)+1
                    n["novelty"]=max(0.05,
                                     n.get("novelty",0.5)*0.92)
        return len(uniq)

    def random_nodes(self, field=None, limit=20):
        # Rowid jump: ORDER BY RANDOM() sorts the whole table,
        # which stops being cheap once book knowledge lands.
        rows = []
        for _ in range(3):
            q = ("SELECT * FROM nodes WHERE rowid >= "
                 "(SELECT ABS(RANDOM()) % MAX(1, MAX(rowid)) FROM nodes)")
            args = []
            if field:
                q += " AND field=?"
                args.append(field)
            q += " LIMIT ?"
            args.append(limit)
            rows = [dict(r) for r in self.db.execute(q, args).fetchall()]
            if len(rows) >= limit:
                break
        return rows[:limit]

    def counts(self):
        # Display totals at corpus scale (65k nodes / 390k edge
        # rows): cache 10s so /status never pays three full
        # COUNT(*) scans per poll. Counts may lag writes by
        # <=10s; nothing decision-grade reads them.
        now = time.time()
        cached = getattr(self, "_counts_cache", None)
        if cached and now - cached[0] < 10:
            return dict(cached[1])
        n = self.db.execute("SELECT COUNT(*) c FROM nodes").fetchone()["c"]
        e = self.db.execute("SELECT COUNT(*) c FROM edges").fetchone()["c"]
        t = self.db.execute("SELECT COUNT(*) c FROM thoughts").fetchone()["c"]
        out = {"nodes": n, "edges": e // 2, "thoughts": t}
        self._counts_cache = (now, out)
        return dict(out)

    # ---- thoughts ----
    @_locked
    def save_thought(self, kind, text, score, chain):
        cur = self.db.execute(
            "INSERT INTO thoughts(ts,kind,text,score,chain) VALUES(?,?,?,?,?)",
            (time.time(), kind, text, score, json.dumps(chain)))
        self.db.commit()
        return cur.lastrowid

    def recent_thoughts(self, limit=15):
        # Whitelisted columns only: /status is public, and a
        # future thoughts column must not leak by SELECT *.
        # Thought text/chain is the mind's own output; raw
        # episode/memory text never rides along here.
        rows = self.db.execute(
            "SELECT id, ts, kind, text, score, chain FROM thoughts "
            "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["chain"] = json.loads(d["chain"] or "[]")
            out.append(d)
        return out

    # ---- state / mood ----
    def get_state(self, key, default=None):
        r = self.db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    @_locked
    def set_state(self, key, value):
        self.db.execute("INSERT INTO state(key,value) VALUES(?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, json.dumps(value)))
        self.db.commit()

    # ---- agents & people ----
    @staticmethod
    def _key_hash(api_key):
        return "sha256:" + hashlib.sha256(
            str(api_key).encode()).hexdigest()

    @_locked
    def add_agent(self, name, role, field, character, api_key,
                  scope="agent"):
        # only the hash is stored: a leaked snapshot/DB must not
        # hand out working keys. Plaintext is returned once by
        # /connect and never persisted.
        cur = self.db.execute(
            "INSERT INTO agents(name,role,field,character,api_key,scope) "
            "VALUES(?,?,?,?,?,?)",
            (name, role, field, character,
             self._key_hash(api_key),
             scope if scope in ("agent", "pending")
             else "pending"))
        self.db.commit()
        return cur.lastrowid

    def agent(self, agent_id):
        r = self.db.execute("SELECT * FROM agents WHERE id=?", (agent_id,)).fetchone()
        return dict(r) if r else None

    @_locked
    def agent_by_key(self, api_key):
        """The agent record a presented key belongs to
        ({id,name,scope}) or None. Legacy plaintext rows
        (pre-hashing) upgrade in place on first successful
        use, so old keys keep working once."""
        if not api_key:
            return None
        want = self._key_hash(api_key)
        rows = self.db.execute(
            "SELECT id,name,api_key,scope FROM agents "
            "WHERE api_key IS NOT NULL").fetchall()
        for aid, name, stored, scope in rows:
            if hmac.compare_digest(str(stored), want):
                return {"id": aid, "name": name,
                        "scope": scope or "agent"}
            if not str(stored).startswith("sha256:") and \
                    hmac.compare_digest(str(stored),
                                        str(api_key)):
                self.db.execute(
                    "UPDATE agents SET api_key=? WHERE id=?",
                    (want, aid))
                self.db.commit()
                return {"id": aid, "name": name,
                        "scope": scope or "agent"}
        return None

    def verify_agent_key(self, api_key):
        """True iff api_key belongs to a connected agent
        (any scope; write-route scope checks use
        agent_by_key)."""
        return self.agent_by_key(api_key) is not None

    @_locked
    def set_character(self, agent_id, character):
        self.db.execute("UPDATE agents SET character=? WHERE id=?",
                        (character, agent_id))
        self.db.commit()

    @_locked
    def touch_person(self, name, d_affection=0.0, d_trust=0.0):
        self.db.execute(
            "INSERT INTO people(name,affection,trust,interactions,last_seen) "
            "VALUES(?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET "
            "affection=MIN(1,MAX(0,affection+?)), trust=MIN(1,MAX(0,trust+?)), "
            "interactions=interactions+1, last_seen=?",
            (name, 0.5 + d_affection, 0.5 + d_trust, 1, time.time(),
             d_affection, d_trust, time.time()))
        self.db.commit()
        r = self.db.execute("SELECT * FROM people WHERE name=?", (name,)).fetchone()
        return dict(r)

    def people_list(self, limit=20):
        """Known people, most-interacted first, with how many
        episodes each actually lived in -- affection/trust alone
        cannot tell a close person from a name mentioned once."""
        rows = self.db.execute(
            "SELECT p.*, COUNT(e.id) AS episodes FROM people p "
            "LEFT JOIN episodes e ON e.person=p.name "
            "GROUP BY p.name ORDER BY p.interactions DESC, "
            "p.last_seen DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def person_episodes(self, name, limit=5):
        """Most recent episodes lived with one person, newest
        first. Case-insensitive: the same person arrives as
        "Ismail" from one agent and "ismail" from another."""
        rows = self.db.execute(
            "SELECT * FROM episodes WHERE lower(person)=lower(?) "
            "ORDER BY id DESC LIMIT ?", (name, limit)).fetchall()
        return [{**dict(r), "words": json.loads(r["words"] or "[]")}
                for r in rows]

    # ---- graph export for the neural dashboard ----
    def graph(self, limit=220):
        cache = getattr(self, "_graph_cache", None)
        if cache and cache[0] == limit and time.time() - cache[1] < 60:
            return cache[2]
        # Most-visited concepts plus the most recently learned ones:
        # visits alone froze the window on old seed words, so newly
        # learned domain words could never surface as associates.
        recent_n = max(1, limit // 3)
        rows = {}
        # Lived first in both windows: corpus nodes share
        # created=0/visits=0, so plain ordering filled the window
        # with alphabetical book words (abridge, abolish, abbot)
        # which then filled association slates as "grounded
        # memory" purely on their ingest support=2.
        for q, n in (("ORDER BY visits DESC, "
                      "(source='lived') DESC, created ASC",
                      limit - recent_n),
                     ("ORDER BY (source='lived') DESC, created DESC",
                      recent_n)):
            for r in self.db.execute(
                    "SELECT name, field, novelty, visits, created, "
                    f"last_used, support, lived_support, source FROM nodes {q} "
                    "LIMIT ?", (n * 2,)):
                from predict import STOP
                if r["name"] in STOP or r["field"] == "junk":
                    continue
                rows[r["name"]] = dict(r)
                if len(rows) >= limit:
                    break
        nodes = list(rows.values())
        names = {n["name"] for n in nodes}
        edges = []
        if names:
            name_list = list(names)
            for i in range(0, len(name_list), 400):
                chunk = name_list[i:i + 400]
                q = ",".join("?" * len(chunk))
                for r in self.db.execute(
                        f"SELECT a,b,weight FROM edges WHERE a<b "
                        f"AND COALESCE(faded,0)=0 AND a IN ({q})", chunk):
                    if r["b"] in names:
                        edges.append({"a": r["a"], "b": r["b"],
                                      "weight": round(r["weight"], 2)})
        from collections import Counter
        deg = Counter()
        for e in edges:
            deg[e["a"]] += 1; deg[e["b"]] += 1
        for n in nodes:
            n["connections"] = deg.get(n["name"], 0)
        # Totals are display numbers; counting 200k edges on every
        # task/dashboard poll is a corpus-scale tax. Cache 20s.
        now = time.time()
        cached = getattr(self, "_totals_cache", None)
        if cached and now - cached[0] < 20:
            total_nodes, total_edges = cached[1], cached[2]
        else:
            total_nodes = self.db.execute(
                "SELECT COUNT(*) FROM nodes").fetchone()[0]
            total_edges = self.db.execute(
                "SELECT COUNT(*) FROM edges WHERE a<b").fetchone()[0]
            self._totals_cache = (now, total_nodes, total_edges)
        result = {"nodes": nodes, "edges": edges,
                  "total_nodes": total_nodes, "total_edges": total_edges}
        self._graph_cache = (limit, time.time(), result)
        return result

    def graph_full(self):
        """Every word and link, compact arrays for the 3D mind.

        The dashboard draws one real sphere per word, so it needs
        the whole graph, not the windowed /graph sample. Names and
        per-node numbers travel as parallel arrays and edges as a
        flat [i, j, weight*10, ...] list; with gzip this stays
        around a megabyte at corpus scale. Cached 60s: building it
        scans 65k nodes / 194k links.
        """
        cache = getattr(self, "_graph_full_cache", None)
        if cache and time.time() - cache[0] < 60:
            return cache[1]
        # Snapshot rows under the lock (one consistent read),
        # build the arrays outside it: holding the store lock for
        # the whole 71k-node/220k-edge build stalled every writer
        # and stream behind a dashboard poll.
        with self.lock:
            from predict import STOP
            rows = [tuple(r) for r in self.db.execute(
                "SELECT name, field, visits, lived_support "
                "FROM nodes ORDER BY name").fetchall()
                if r["name"] not in STOP and r["field"] != "junk"]
            edge_rows = [tuple(r) for r in self.db.execute(
                "SELECT a, b, weight FROM edges WHERE a<b "
                "AND COALESCE(faded,0)=0")]
        if True:
            rows = [{"name": r[0], "field": r[1], "visits": r[2],
                     "lived_support": r[3]} for r in rows]
            names = [r["name"] for r in rows]
            index = {n: i for i, n in enumerate(names)}
            fields = sorted({(r["field"] or "general") for r in rows})
            fidx = {f: i for i, f in enumerate(fields)}
            field_idx = [fidx[r["field"] or "general"] for r in rows]
            visits = [int(r["visits"] or 0) for r in rows]
            lived = [int(r["lived_support"] or 0) for r in rows]
            degree = [0] * len(names)
            edges = []
            for a_name, b_name, weight in edge_rows:
                i, j = index.get(a_name), index.get(b_name)
                if i is None or j is None:
                    continue
                degree[i] += 1; degree[j] += 1
                edges += [i, j, max(1, min(99,
                                           round((weight or 0) * 10)))]
            result = {"names": names, "fields": fields,
                      "field_idx": field_idx, "visits": visits,
                      "lived": lived, "degree": degree,
                      "edges": edges,
                      "total_nodes": len(names),
                      "total_edges": len(edges) // 3}
            self._graph_full_cache = (time.time(), result)
            return result

    def word_grounding(self, words):
        """Field/support/visits/connections for specific words, even
        when they fall outside the graph window. Per-word cache
        keyed on the commit generation (same contract as
        _cached_read): a task asks grounding for overlapping
        word lists ~7 times, each paying a correlated edge
        COUNT per word; within one generation repeats are free
        and no read is ever served across a committed write."""
        words = [w.lower() for w in dict.fromkeys(words) if w]
        if not words:
            return {}
        gen = self._commit_gen
        cache = getattr(self, "_ground_cache", None)
        if cache is None or cache[0] != gen:
            cache = (gen, {})
            self._ground_cache = cache
        out = {w: dict(cache[1][w]) for w in words
               if w in cache[1]}
        missing = [w for w in words if w not in out]
        if missing:
            q = ",".join("?" * len(missing))
            for r in self.db.execute(
                    "SELECT name, field, visits, support, "
                    "lived_support, source, novelty, "
                    "(SELECT COUNT(*) FROM edges "
                    "WHERE a=nodes.name) AS connections "
                    f"FROM nodes WHERE name IN ({q})", missing):
                row = dict(r)
                if self._commit_gen == gen:
                    cache[1][row["name"]] = row
                out[row["name"]] = dict(row)
        return out

    def word_detail(self, name):
        node = self.node(name)
        if not node:
            return None
        links = sorted(self.neighbours(name), key=lambda x: -x["weight"])
        thoughts = []
        for t in self.recent_thoughts(200):
            if name.lower() in t["chain"]:
                thoughts.append({"ts": t["ts"], "kind": t["kind"],
                                 "text": t["text"][:160], "score": t["score"]})
            if len(thoughts) >= 8:
                break
        return {"word": node, "connections": links,
                "connection_count": len(links),
                "recent_thoughts_with_it": thoughts}


    # ---- episodic memory: what was seen, where, from which source ----
    @_locked
    def save_episode(self, source, text, words, person=None,
                     emotion=None, encoding=None,
                     keep_score=None, signals=None):
        from predict import STOP
        words = [w for w in (words or []) if w not in STOP]
        tag = str(emotion).strip().lower() if emotion else None
        # Encoding strength sets the forgetting time-constant:
        # a lived declarative episode starts near a 12-day
        # stability, a request ingredient list (someone else's
        # juxtaposition) near 2-4 days, an emotionally tagged
        # moment lasts longer. Sleep/replay then moves it by
        # measured utility, never by a fixed schedule alone.
        try:
            from meaning import REQUEST_SOURCES, request_weight
            _escale = (request_weight(words)
                       if source in REQUEST_SOURCES else 1.0)
        except Exception:
            _escale = 1.0
        _stability = 2.0 + 10.0 * _escale + (3.0 if tag else 0.0)
        cur = self.db.execute(
            "INSERT INTO episodes(ts,source,person,text,words,"
            "emotion,stability,encoding,keep_score,signals) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (time.time(), source, person, text[:600],
             json.dumps(words), tag or None, _stability,
             encoding, keep_score,
             json.dumps(signals) if signals is not None
             else None))
        for w in set(words):
            self.db.execute(
                "UPDATE nodes SET support=support+1, "
                "lived_support=lived_support+1, updated_ts=? "
                "WHERE name=?", (time.time(), w))
        self.db.commit()
        cache = getattr(self, "_recall_cache", None)
        if cache:
            cache.clear()
        return cur.lastrowid

    def find_duplicate_episode(self, words, text=None,
                               threshold=0.85, source=None):
        """Near-duplicate episode for selective-encoding dedup.

        Same normalised text, or word-set Jaccard >= threshold
        against an episode sharing at least one word (LIKE
        prefilter, capped). Returns {id, source, similarity,
        words} or None. Request episodes only duplicate other
        requests and lived only lived: an ask echoing a lived
        memory is corroboration-shaped, not a duplicate row to
        merge away, and a lived sighting of what was only asked
        is new evidence."""
        want = {str(w).lower() for w in (words or []) if w}
        if len(want) < 3:
            return None
        from meaning import REQUEST_SOURCES
        safe = [w for w in sorted(want)
                if all(c.isalnum() or c == "-" for c in w)][:12]
        if not safe:
            return None
        where = " OR ".join("words LIKE ?" for _ in safe)
        rows = self.db.execute(
            f"SELECT id, source, text, words FROM episodes "
            f"WHERE ({where}) AND COALESCE(faded,0)=0 "
            f"ORDER BY id DESC LIMIT 1000",
            [f'%"{w}"%' for w in safe]).fetchall()
        norm = " ".join(str(text or "").lower().split())
        import re as _re_pol
        _neg = r"\b(not|never|no|cannot|can't|doesn't|don't|isn't|aren't|fails?|failed|without)\b"
        def _polarity(t):
            return len(_re_pol.findall(
                _neg, str(t or "").lower())) % 2
        best = None; best_conflict = None
        for r in rows:
            if source is not None and \
                    (r["source"] in REQUEST_SOURCES) != \
                    (source in REQUEST_SOURCES):
                continue
            theirs = {str(w).lower() for w in
                      json.loads(r["words"] or "[]")}
            if not theirs:
                continue
            sim = len(want & theirs) / len(want | theirs)
            same_text = bool(norm) and norm == " ".join(
                str(r["text"] or "").lower().split())
            if same_text:
                sim = max(sim, 1.0)
            # polarity guard: word sets drop negation
            # markers, so a near-identical NEGATED
            # observation scored as a duplicate and the
            # contradiction was merged away. Opposite
            # polarity is not a duplicate at any
            # similarity: it is a contradiction candidate
            # (shared entities >=3, sim >=0.55) the caller
            # stores beside the original, linked, with a
            # raised keep score.
            _conf = bool(norm) and \
                _polarity(norm) != _polarity(r["text"])
            if _conf:
                if sim >= 0.55 and \
                        len(want & theirs) >= 3 and \
                        (best_conflict is None or
                         sim > best_conflict[0]):
                    best_conflict = (sim, r)
                continue
            if sim >= threshold and (best is None
                                     or sim > best[0]):
                best = (sim, r)
                if sim >= 1.0:
                    break
        if best is None and best_conflict is not None:
            sim, r = best_conflict
            return {"id": r["id"], "source": r["source"],
                    "similarity": round(sim, 4),
                    "polarity_conflict": True,
                    "text": r["text"],
                    "words": json.loads(r["words"] or "[]")}
        if best is None:
            return None
        sim, r = best
        _conflict = False
        return {"id": r["id"], "source": r["source"],
                "similarity": round(sim, 4),
                "polarity_conflict": _conflict,
                "text": r["text"],
                "words": json.loads(r["words"] or "[]")}

    @_locked
    def reinforce_episode(self, episode_id, source=None):
        """Dedup merge: a near-duplicate observation reinforces
        the stored episode instead of adding a duplicate row.
        Stability grows modestly, access refreshes, and the
        merging source is appended to also_sources so
        provenance of every sighting survives. Node support
        grows as it would for a fresh save: repetition is
        reinforcement evidence for the words (associates
        gating reads lived_support), just not a second
        episode row."""
        r = self.db.execute(
            "SELECT stability, also_sources, source, words "
            "FROM episodes WHERE id=?", (episode_id,)).fetchone()
        if r is None:
            return None
        stab = r["stability"] or 12.0
        also = []
        try:
            also = json.loads(r["also_sources"] or "[]")
        except Exception:
            also = []
        if source and source != r["source"] \
                and source not in also:
            also.append(source)
        self.db.execute(
            "UPDATE episodes SET stability=?, last_access=?, "
            "recalls=COALESCE(recalls,0)+1, also_sources=? "
            "WHERE id=?",
            (min(365.0, stab * 1.15 + 0.5), time.time(),
             json.dumps(also), episode_id))
        try:
            for w in set(json.loads(r["words"] or "[]")):
                self.db.execute(
                    "UPDATE nodes SET support=support+1, "
                    "lived_support=lived_support+1, "
                    "updated_ts=? WHERE name=?",
                    (time.time(), w))
        except Exception:
            pass
        self.db.commit()
        cache = getattr(self, "_recall_cache", None)
        if cache:
            cache.clear()
        return {"episode_id": episode_id,
                "stability_after": round(
                    min(365.0, stab * 1.15 + 0.5), 3),
                "also_sources": also}

    def contradictions_for(self, rels):
        """Stored relations that a newly extracted relation
        contradicts: same endpoints, opposed relation type
        (cause vs opposite, similar vs opposite), or the
        reverse causal arrow. Contradiction is evidence to
        keep both sides linked, never to overwrite either."""
        opposed = {("cause", "opposite"), ("opposite", "cause"),
                   ("similar", "opposite"),
                   ("opposite", "similar"),
                   ("used-for", "opposite"),
                   ("opposite", "used-for")}
        out = []
        for a, rel, b, _ev in (rels or []):
            rows = self.db.execute(
                "SELECT a, rel, b, weight, evidence FROM "
                "relations WHERE (a=? AND b=?) OR "
                "(a=? AND b=?)", (a, b, b, a)).fetchall()
            for r in rows:
                if r["a"] == a and r["b"] == b and \
                        (rel, r["rel"]) in opposed:
                    out.append({"new": [a, rel, b],
                                "stored": [r["a"], r["rel"],
                                           r["b"]],
                                "weight": r["weight"],
                                "evidence": r["evidence"]})
                elif r["a"] == b and r["b"] == a and \
                        rel == "cause" and r["rel"] == "cause":
                    out.append({"new": [a, rel, b],
                                "stored": [r["a"], r["rel"],
                                           r["b"]],
                                "weight": r["weight"],
                                "evidence": r["evidence"],
                                "reverse_arrow": True})
        return out

    # ---- corrections: superseded beliefs ----
    def corrections(self):
        """Stated corrections, oldest first. Each record
        carries the corrected assertion, the negated
        fragment, the prior episode texts it supersedes
        (provenance + time), and its anchors -- so headline
        generation can consult the contradiction store
        before a stale assertion headlines."""
        try:
            rows = self.get_state("corrections_v1", []) or []
        except Exception:
            rows = []
        return rows if isinstance(rows, list) else []

    def _out_sets(self):
        # cached on commit generation: typed_relations asks
        # per row, corrections() is a state read + parse
        gen = self._commit_gen
        hit = getattr(self, "_out_cache", None)
        if hit and hit[0] == gen:
            return hit[1], hit[2]
        ids, texts = set(), set()
        for corr in self.corrections():
            for s in corr.get("superseded") or []:
                # a question asserts nothing: legacy rows
                # that marked one OUT never vote as stale.
                # Indirect forms count too ("tell me
                # whether...", "I wonder if...") -- they
                # carry no question mark (Mahnoor F8)
                from meaning import is_question_text
                if is_question_text(s.get("text")):
                    continue
                if s.get("episode_id") is not None:
                    ids.add(s["episode_id"])
                txt = " ".join(
                    str(s.get("text") or "").lower().split())
                if txt:
                    texts.add(txt)
        self._out_cache = (gen, ids, texts)
        return ids, texts

    def out_episode_ids(self):
        """JTMS-lite: episode ids a stated correction has
        labelled OUT. They stay stored and auditable; they
        stop voting in retrieval/composition."""
        return set(self._out_sets()[0])

    def out_evidence_texts(self):
        """Normalised superseded episode texts: typed
        relations whose evidence is one of these are OUT
        downstream of the corrected premise."""
        return set(self._out_sets()[1])

    def _evidence_is_out(self, evidence):
        ev = " ".join(str(evidence or "").lower().split())
        if not ev:
            return False
        for txt in self.out_evidence_texts():
            if ev == txt or ev.startswith(txt[:120]) \
                    or txt.startswith(ev[:120]):
                return True
        return False

    @_locked
    def record_correction(self, assertion, negated=""):
        """Record a correction and the prior beliefs it
        supersedes: earlier episodes sharing >=2 content
        anchors with the corrected claim (or naming the
        negated fragment) are marked superseded by it.
        Both sides stay stored; supersession is provenance,
        not deletion."""
        from predict import STOP as _STOP_C
        def content(t):
            return {w[:-1] if w.endswith("s") and len(w) > 4
                    else w
                    for w in re.findall(r"[a-z][a-z-]{2,}",
                                        str(t or "").lower())
                    if w not in _STOP_C}
        anchors = content(assertion) | content(negated)
        if len(anchors) < 2:
            return None
        superseded = []
        truncated = False
        try:
            rows = self.db.execute(
                "SELECT id, ts, text, source FROM episodes "
                "ORDER BY id DESC LIMIT 1000").fetchall()
        except Exception:
            rows = []
        for r in rows:
            txt = str(r["text"] or "")
            if txt.lower().startswith("correction"):
                continue
            # Question/request episodes assert no belief,
            # so a correction cannot supersede them: they
            # are never OUT candidates (provenance hygiene)
            if str(r["source"] or "") in (
                    "agent-ask", "agent-task", "request"):
                continue
            _t = txt.strip()
            from meaning import is_question_text
            if is_question_text(_t):
                continue
            shared = anchors & content(txt)
            neg_hit = bool(negated) and bool(
                content(negated) & content(txt))
            if len(shared) >= 2 or neg_hit:
                if len(superseded) >= 12:
                    truncated = True
                    break
                superseded.append({
                    "episode_id": r["id"], "ts": r["ts"],
                    "text": txt[:240],
                    "status": "out",
                    "shared_anchors": sorted(shared)})
        # causal replacement: the correction's own typed
        # relations, so applied composition leads with the
        # replacement mechanism, not a bare negation
        # (continued-influence: alternative causal account)
        causal = []
        try:
            from meaning import extract_relations as _xr_c
            causal = [[a, rel, b] for a, rel, b, _e
                      in _xr_c(str(assertion))][:6]
        except Exception:
            causal = []
        record = {
            "assertion": str(assertion)[:300],
            "negated": str(negated or "")[:160],
            "anchors": sorted(anchors),
            "superseded": superseded,
            "superseded_truncated": truncated,
            "kind": "revision",
            "status": "in",
            "causal_replacement": causal,
            "ts": time.time()}
        rows = self.corrections()
        # an identical correction re-stated refreshes its
        # timestamp instead of stacking duplicates
        rows = [r for r in rows
                if r.get("assertion") != record["assertion"]]
        # correction of correction: an earlier correction
        # on the same anchors goes OUT (latest explicit
        # correction wins; both stay in the ledger)
        for r in rows:
            if len(anchors & set(
                    r.get("anchors") or [])) >= 3:
                r["status"] = "out"
                r["superseded_by_ts"] = record["ts"]
                # its assertion joins the stale set so a
                # headline restating it is caught
                if not any(
                        s.get("text") == r.get("assertion")
                        for s in record["superseded"]):
                    record["superseded"].append({
                        "episode_id": None,
                        "ts": r.get("ts"),
                        "text": str(
                            r.get("assertion") or "")[:240],
                        "status": "out",
                        "shared_anchors": sorted(
                            anchors & set(
                                r.get("anchors") or []))})
        rows.append(record)
        self.set_state("corrections_v1", rows[-50:])
        return record

    def recent_episodes(self, limit=60):
        try:
            rows = self.db.execute(
                "SELECT id, ts, source, text FROM episodes "
                "ORDER BY id DESC LIMIT ?",
                (int(limit),)).fetchall()
        except Exception:
            return []
        return [dict(r) for r in rows]

    @_locked
    def link_co_observed(self, a, b, w=0.1, evidence=""):
        """Co-occurrence link, explicitly typed and low
        confidence: the graph edge exists for association, but
        the relations row labels it co_observed (not a semantic
        relation) so no reader can mistake adjacency for
        meaning. Weight in relations stays low and grows
        slowly with repetition."""
        a, b = a.strip().lower(), b.strip().lower()
        from predict import STOP
        if a == b or not a or not b or a in STOP or b in STOP:
            return
        self.link(a, b, w)
        ev = "co_observed:" + str(evidence or "")[:180]
        for x, y in ((a, b), (b, a)):
            self.db.execute(
                "INSERT INTO relations(a,rel,b,weight,evidence,"
                "updated_ts) VALUES(?,'co_observed',?,0.2,?,?) "
                "ON CONFLICT(a,rel,b) DO UPDATE SET "
                "weight=MIN(0.6, weight+0.05), "
                "evidence=excluded.evidence, "
                "updated_ts=excluded.updated_ts",
                (x, y, ev, time.time()))
        self.db.commit()

    def seen_episode(self, source, text):
        """True if this exact (normalised) episode was already lived,
        so a retried task cannot inflate its own words' support.
        Unknown/non-lexicon tokens are ignored on both sides:
        ingestion scrubs them from stored episode text, and a
        retry naming the same unknown word is the same ask."""
        import re as _re
        from meaning import is_lexicon_word
        from predict import STOP

        def norm(t):
            return " ".join(
                w for w in _re.findall(r"[a-z][a-z-]*",
                                       (t or "").lower())
                if w in STOP or is_lexicon_word(w))
        target = norm(text)
        if not target:
            return False
        # normalised forms of stored episodes are cached by id:
        # re-normalising up to 300 episode texts through the
        # lexicon gate on every task was a per-request corpus
        # tax. Episode text never changes once saved; corpus
        # ingest clears the cache (lexicon may have changed).
        cache = getattr(self, "_seen_norm_cache", None)
        if cache is None:
            cache = self._seen_norm_cache = {}
        if len(cache) > 4000:
            cache.clear()
        for r in self.db.execute(
                "SELECT id, text FROM episodes WHERE source=? "
                "ORDER BY id DESC LIMIT 300", (source,)):
            known = cache.get(r["id"])
            if known is None:
                known = cache[r["id"]] = norm(r["text"])
            if known == target:
                return True
        return False

    def corroborating_sources(self, words, exclude_source,
                              limit=300):
        """Independent channels that already carried much of
        this same content. Perception integrates cues by
        reliability: the same signal arriving through a
        second, independent channel is stronger evidence
        than the same channel repeating itself, so only
        other sources count, and a request (someone asking)
        never corroborates a sensed/lived signal."""
        from meaning import REQUEST_SOURCES
        want = {w for w in (words or []) if w}
        if len(want) < 2:
            return []
        found = {}
        for r in self.db.execute(
                "SELECT source, words FROM episodes "
                "WHERE source != ? ORDER BY id DESC LIMIT ?",
                (exclude_source, limit)):
            src = r["source"]
            if src in REQUEST_SOURCES or src in found:
                continue
            try:
                theirs = set(json.loads(r["words"] or "[]"))
            except Exception:
                continue
            overlap = len(want & theirs)
            if overlap >= 2 and overlap >= 0.3 * min(
                    len(want), max(1, len(theirs))):
                found[src] = overlap
        return sorted(found, key=lambda k: -found[k])

    def recent_episodes(self, limit=30):
        rows = self.db.execute(
            "SELECT * FROM episodes ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
        return [{**dict(r), "words": json.loads(r["words"] or "[]")}
                for r in rows]

    def episode_companions(self, anchors, limit=40):
        """Words that repeatedly lived beside the anchor words.

        Cue-based episodic recall: adjacency edges only link
        neighbouring words and the 300-node graph window drops
        old low-visit domain words, so welcome/regulars -- lived
        beside shop/customers in earlier episodes -- could no
        longer reach a tea-shop slate at all, and generic seeds
        filled it. A companion earns recall by repetition (score
        >= ~1.5: two episodes beside one anchor, or one episode
        beside two anchors); a single co-occurrence is stray
        juxtaposition (card/invoice frequency) and scores 1.
        Request episodes weigh by coherence, as elsewhere: an
        ingredient list teaches almost nothing about companions.
        Returns [{name, score, episodes, anchors}] best first."""
        roots = {}
        for a in anchors:
            a = a.lower()
            roots[a] = a
            roots[a + "s"] = a
            roots[a.rstrip("s")] = a
        if not roots:
            return []
        from meaning import REQUEST_SOURCES, request_weight
        # Anchor lookup in SQL over ALL episodes, not a recent
        # window: sensing adds episodes constantly, so a recent
        # scan silently expires old domain memory (welcome lived
        # beside shop in the evening, unreachable by morning
        # under sensed volume) while seed fill never expires.
        forms = sorted({f for f in roots if f.isalpha()})
        if not forms:
            return []
        where = " OR ".join("words LIKE ?" for _ in forms)
        rows = self.db.execute(
            f"SELECT source, words FROM episodes WHERE {where} "
            "ORDER BY id DESC LIMIT 3000",
            [f'%"{f}"%' for f in forms]).fetchall()
        agg = {}
        for r in rows:
            e = {"source": r["source"],
                 "words": json.loads(r["words"] or "[]")}
            ws = e.get("words") or []
            present = {roots[w] for w in ws if w in roots}
            if not present:
                continue
            weight = (request_weight(ws)
                      if e.get("source") in REQUEST_SOURCES else 1.0)
            gain = weight * (1.0 + 0.5 * (len(present) - 1))
            for w in set(ws):
                if w in roots or len(w) <= 3:
                    continue
                slot = agg.setdefault(
                    w, {"name": w, "score": 0.0, "episodes": 0,
                        "anchors": set()})
                slot["score"] += gain
                slot["episodes"] += 1
                slot["anchors"] |= present
        out = [{**s, "score": round(s["score"], 3),
                "anchors": sorted(s["anchors"])}
               for s in agg.values()]
        out.sort(key=lambda s: (-s["score"], -s["episodes"],
                                s["name"]))
        return out[:limit]

    def episode_pair(self, a, b):
        """True when a lived episode holds both words: direct
        episodic support for a connection, stronger than a weak
        adjacency edge weight alone suggests."""
        def build():
            row = self.db.execute(
                "SELECT 1 FROM episodes WHERE words LIKE ? "
                "AND words LIKE ? LIMIT 1",
                (f'%"{a}"%', f'%"{b}"%')).fetchone()
            return bool(row)
        try:
            # generation-guarded like the graph reads: the 2s
            # default expired between spaced ticks and every
            # coherence pair paid a fresh episode LIKE scan
            return self._cached_read(
                ("episode_pair", a, b), build, ttl=120)
        except Exception:
            return False

    def _episode_pairs(self, pairs):
        """Batch episode_pair: which of these (a, b) pairs a
        lived episode holds together, in ONE episode scan.
        relations_for asked per book row (up to 40 full LIKE
        scans for pairs no episode holds); the batch asks the
        same question once and answers identically."""
        want = {(a, b) for a, b in pairs if a and b}
        if not want:
            return set()
        words = sorted({w for pair in want for w in pair})
        where = " OR ".join("words LIKE ? ESCAPE '\\'"
                             for _ in words)
        found = set()
        for r in self.db.execute(
                f"SELECT words FROM episodes WHERE {where}",
                ['%"' + w.replace("\\", "\\\\")
                 .replace("%", "\\%").replace("_", "\\_")
                 + '"%' for w in words]):
            ws = set(json.loads(r["words"] or "[]"))
            for pair in want - found:
                if pair[0] in ws and pair[1] in ws:
                    found.add(pair)
            if found == want:
                break
        return found

    def edge_weight(self, a, b):
        def build():
            row = self.db.execute(
                "SELECT weight, lived, previous_weight, "
                "previous_evidence, weakened_tick, history "
                "FROM edges WHERE a=? AND b=? "
                "AND COALESCE(faded,0)=0",
                (a.lower(), b.lower())).fetchone()
            return self._row_with_versions(row) if row else None
        hit = self._cached_read(
            ("edge", a.lower(), b.lower()), build, ttl=120)
        return self._copy_rows([hit])[0] if hit else None

    def recall(self, query, limit=8, context_words=None,
               emotion=None, now=None, include_faded=False):
        """Recall episodes matching a query: seen where, and when.

        Ranking is multiplicative with floors, the way episodic
        recall actually behaves. The cue side is not raw
        overlap: each matched term is weighted by its
        diagnosticity (how few candidate episodes it points to,
        Nairne's cue-diagnosticity correction to encoding
        specificity) and by whether the term was encoded with
        the episode's words or merely appears in its text
        (Tulving & Thomson 1973: a cue works because it was
        part of the encoded event, not because it is generally
        associated). A substring of a longer word is not a cue
        at all. Near-identical lure episodes then compete:
        pattern separation (Yassa & Stark 2011) means a hit
        whose nearest neighbour shares most of its words and
        the cue cannot distinguish them is penalised and
        flagged lure-prone, while a distinguishing cue term
        separates it. Recency (30-day half-life), mood
        congruence and workspace match modulate as before;
        unspecified emotion/context is neutral (match 0.5,
        factor 1.0). Each hit carries recall_score, its
        score_parts, and the completed episode words a partial
        cue reinstated (pattern completion), source attached.

        Semantic expansion (Stage 2): cue terms expand through
        PPMI meaning neighbours and graph neighbours BEFORE the
        lexical pool is fetched, so a paraphrased cue sharing
        no content words with the stored wording can still
        retrieve it. Expansion matches weigh less than direct
        encoded cues and are labelled in score_parts; direct
        ranking is unchanged. Score components expose the
        relevance/recency/importance triad explicitly."""
        import re as _re
        terms = list(dict.fromkeys(
            t for t in _re.findall(r"[a-z][a-z-]*",
                                   (query or "").lower())
            if len(t) > 2))[:8]
        if not terms:
            return []
        limit = max(1, min(int(limit or 8), 50))
        cache_key = (tuple(terms), limit, bool(include_faded),
                     None if now is None else int(now // 3600),
                     tuple(sorted(str(w).lower()
                                  for w in (context_words or [])
                                  if w)),
                     str(emotion).strip().lower() if emotion
                     else None)
        cached = getattr(self, "_recall_cache", None)
        if cached is None:
            cached = self._recall_cache = {}
        hit = cached.get(cache_key)
        if hit and time.time() - hit[0] < 30:
            return [dict(h) for h in hit[1]]
        # Semantic expansion of cue terms: PPMI neighbours
        # (shared contexts -- paraphrase/synonym shape) plus
        # graph neighbours (direct association), strongest
        # first, capped. Embeddings are rebuilt once when a
        # small lived store has none yet; at corpus scale the
        # task/dream paths keep them fresh and recall never
        # pays a rebuild.
        expansion = {}  # word -> (cue, strength, via)
        try:
            _emb_n = self.db.execute(
                "SELECT COUNT(*) c FROM embeddings"
            ).fetchone()["c"]
            if not _emb_n and 0 < self.episode_count() <= 2000:
                self.rebuild_embeddings()
        except Exception:
            pass
        try:
            from meaning import is_meta
            for t in terms:
                cand = {}
                try:
                    for nb in self.semantic_neighbours(t, 6):
                        cand[nb["name"]] = max(
                            cand.get(nb["name"], 0.0),
                            float(nb["similarity"]))
                except Exception:
                    pass
                try:
                    for nb in self.neighbours_light(t, 8):
                        cand[nb["name"]] = max(
                            cand.get(nb["name"], 0.0),
                            min(1.0, float(
                                nb["weight"] or 0) / 3.0)
                            * 0.8)
                except Exception:
                    pass
                for w, strength in cand.items():
                    w = str(w).lower()
                    if (w in terms or len(w) <= 2
                            or " " in w or is_meta(w)
                            or strength < 0.05):
                        continue
                    if w not in expansion or \
                            strength > expansion[w][1]:
                        expansion[w] = (t, round(strength, 4),
                                        "ppmi/graph")
            if len(expansion) > 24:
                expansion = dict(sorted(
                    expansion.items(),
                    key=lambda kv: -kv[1][1])[:24])
        except Exception:
            expansion = {}
        # SQL pre-filter over ALL episodes, not a recent window:
        # a floor in the formula cannot surface an old episode
        # the fetch already dropped.
        safe = [t for t in terms
                if all(c.isalnum() or c == "-" for c in t)]
        if safe:
            # Overlap-ordered cap: SQLite ranks by how many terms
            # an episode holds before the cap, so an old
            # high-overlap episode survives the cut that a pure
            # recency window (LIMIT 3000 by id) would drop, while
            # Python only scores <=1000 rows. Measured at 30k
            # episodes: trigram FTS was slower for common terms
            # (row materialisation dominates), so no FTS table.
            where = " OR ".join("text LIKE ?" for _ in safe)
            if len(safe) == 1:
                # single term: overlap is constant, recency order
                # lets SQLite stop at the cap
                rows = self.db.execute(
                    f"SELECT * FROM episodes WHERE {where} "
                    "ORDER BY id DESC LIMIT 1000",
                    [f"%{safe[0]}%"]).fetchall()
            else:
                overlap_sql = " + ".join(
                    "(text LIKE ?)" for _ in safe)
                rows = self.db.execute(
                    f"SELECT * FROM episodes WHERE {where} "
                    f"ORDER BY ({overlap_sql}) DESC, id DESC "
                    "LIMIT 1000",
                    [f"%{t}%" for t in safe] * 2).fetchall()
        else:
            rows = self.db.execute(
                "SELECT * FROM episodes ORDER BY id DESC "
                "LIMIT 1000").fetchall()
        if expansion:
            _exp_terms = [w for w in expansion
                          if all(c.isalnum() or c == "-"
                                 for c in w)]
            if _exp_terms:
                _where = " OR ".join(
                    "text LIKE ?" for _ in _exp_terms)
                _overlap = " + ".join(
                    "(text LIKE ?)" for _ in _exp_terms)
                _seen_ids = {r["id"] for r in rows}
                for r in self.db.execute(
                        f"SELECT * FROM episodes WHERE {_where} "
                        f"ORDER BY ({_overlap}) DESC, id DESC "
                        f"LIMIT 300",
                        [f"%{t}%" for t in _exp_terms] * 2):
                    if r["id"] not in _seen_ids:
                        rows.append(r)
                        _seen_ids.add(r["id"])
        context = {str(w).lower() for w in (context_words or [])
                   if w}
        want_emotion = (str(emotion).strip().lower()
                        if emotion else None)
        now = time.time() if now is None else float(now)
        # First pass: what each candidate actually encoded.
        # matched = cue present as a whole word; encoded = cue
        # was stored with the episode's words at encoding time.
        def _forms(t):
            return {t, t + "s", t.rstrip("s")}
        cands = []
        for r in rows:
            if r["faded"] and not include_faded:
                continue
            ep_list = [str(w).lower() for w in
                       json.loads(r["words"] or "[]")]
            ep_words = set(ep_list)
            text_words = set(_re.findall(
                r"[a-z][a-z-]*", (r["text"] or "").lower()))
            encoded, text_only = [], []
            for t in terms:
                if _forms(t) & ep_words:
                    encoded.append(t)
                elif t in text_words and not ep_words:
                    # legacy episode with no encoded word list:
                    # its text is all that was stored
                    encoded.append(t)
                elif t in text_words:
                    text_only.append(t)
            # expansion match: a neighbour word was encoded
            # with the episode. Only for episodes with NO
            # direct cue match: direct candidates keep their
            # exact pre-expansion scores/ranking, expansion
            # surfaces paraphrase-only episodes below them.
            exp_match = {}
            for w, (cue, strength, via) in expansion.items():
                if encoded or text_only:
                    break
                if cue in encoded or cue in text_only:
                    continue
                if _forms(w) & ep_words or w in text_words:
                    if cue not in exp_match or \
                            strength > exp_match[cue][1]:
                        exp_match[cue] = (w, strength, via)
            if encoded or text_only or exp_match:
                cands.append((r, ep_list, ep_words,
                              encoded, text_only, exp_match))
        # Cue diagnosticity over the candidate set: a term in
        # nearly every candidate points nowhere in particular;
        # a term in one candidate is a sharp handle.
        n_cand = max(1, len(cands))
        # diagnosticity over direct candidates only, so
        # expansion-only episodes cannot move direct scores
        _df = {t: sum(1 for c in cands
                       if t in c[3] or t in c[4]) for t in terms}
        _n_direct = max(1, sum(1 for c in cands
                               if c[3] or c[4]))
        _diag = {t: (math.log((_n_direct + 2.0)
                              / (_df[t] + 1.0))
                     / math.log(_n_direct + 2.0))
                 if _df[t] else 0.0 for t in terms}
        hits = []
        for (r, ep_list, ep_words, encoded, text_only,
             exp_match) in cands:
            matched = encoded + text_only
            overlap = len(matched)
            if r["ts"]:
                age_days = max(0.0, (now - r["ts"]) / 86400.0)
                recency = 0.5 ** (age_days / 30.0)
            else:
                recency = 0.5
            if want_emotion is None:
                emotion_match = 0.5
            else:
                emotion_match = (1.0 if (r["emotion"] or "")
                                 == want_emotion else 0.0)
            if not context:
                workspace_match = 0.5
            else:
                workspace_match = (
                    len(context & ep_words) / len(context))
            retr = self.retrievability(r, now)
            gist = json.loads(r["gist_words"] or "[]") \
                if "gist_words" in r.keys() else []
            gist_hit = bool(set(gist) & set(matched))
            # fuzzy trace: the gist (meaning) trace decays on a
            # ~3x slower clock than the verbatim episode, so a
            # consolidated meaning can surface after its exact
            # wording has faded
            r_eff = max(retr, self.retrievability(
                r, now, gist=True) if gist_hit else 0.0)
            # diagnostic, encoding-specific cue weight: an
            # encoded sharp cue counts most, a common cue
            # little, a text-only cue half (it was not part of
            # the encoded event)
            cue_weight = (
                sum(0.35 + 0.65 * _diag[t] for t in encoded)
                + 0.5 * sum(0.35 + 0.65 * _diag[t]
                            for t in text_only)
                # expansion cues weigh by neighbour strength
                # and below any direct cue: paraphrase retrieves,
                # verbatim still wins
                + 0.55 * sum(
                    strength * (0.35 + 0.65 * _diag[cue])
                    for cue, (_w, strength, _via)
                    in exp_match.items()))
            diag_mean = (sum(_diag[t] for t in matched)
                         / overlap) if overlap else 0.0
            _importance = r["utility"]
            if _importance is None:
                _importance = min(
                    1.0, (r["stability"] or 12.0) / 30.0)
            _importance = round(max(0.0, min(1.0,
                0.7 * float(_importance)
                + 0.3 * float(r["future_relevance"] or 0.0)
                if "future_relevance" in r.keys()
                else float(_importance))), 4)
            score = (cue_weight * (0.35 + 0.65 * r_eff)
                     * (0.7 + 0.6 * emotion_match)
                     * (0.7 + 0.6 * workspace_match))
            hits.append([round(score, 4), r["ts"] or 0, r,
                         matched, overlap, recency,
                         emotion_match, workspace_match,
                         retr, r_eff, gist, ep_list, ep_words,
                         encoded, text_only, diag_mean, 0.0, [],
                         "low", 1.0, exp_match, _importance,
                         round(cue_weight, 4)])
        hits.sort(key=lambda h: (-h[0], -h[1]))
        # Pattern separation against the nearest lure among
        # the leading candidates (separation only penalises,
        # so candidates below this window cannot rise into
        # the returned limit on separation alone).
        for i, h in enumerate(hits[:120]):
            lure_sim, lure = 0.0, None
            for j, o in enumerate(hits[:120]):
                if i == j or not h[12] or not o[12]:
                    continue
                sim = (len(h[12] & o[12])
                       / len(h[12] | o[12]))
                if sim > lure_sim:
                    lure_sim, lure = sim, o
            distinguishing = [t for t in h[3]
                              if lure is None
                              or t not in lure[3]]
            separation = 1.0 - lure_sim
            if distinguishing and lure_sim >= 0.35:
                separation = max(separation, 0.75)
            h[16] = round(lure_sim, 4)
            h[17] = distinguishing
            # a distinguishing cue is recollection rejection
            # succeeding: the lure was considered and refused
            h[18] = ("high" if lure_sim >= 0.5
                     and not distinguishing
                     else "medium" if lure_sim >= 0.35
                     and not distinguishing
                     else "low")
            h[19] = round(separation, 4)
            h[0] = round(h[0] * (0.82 + 0.18 * separation), 4)
        hits.sort(key=lambda h: (-h[0], -h[1]))
        out = [{**dict(r),
                "words": ep_list,
                "matched_terms": matched,
                "expansion_matched_terms": [
                    {"cue": cue, "via_word": w,
                     "strength": strength, "via": via}
                    for cue, (w, strength, via)
                    in sorted(exp_match.items())],
                "recall_score": score,
                "score_parts": {
                    "overlap": overlap,
                    "cue_diagnosticity": round(diag_mean, 4),
                    "encoded_terms": encoded,
                    "text_only_terms": text_only,
                    "lure_similarity": lure_sim,
                    "distinguishing_terms": distinguishing,
                    "lure_risk": lure_risk,
                    "separation": separation,
                    "completed_words": [
                        w for w in ep_list
                        if w not in matched
                        and w.rstrip("s") not in matched][:12],
                    "source": r["source"],
                    "recency": round(recency, 4),
                    "emotion_match": emotion_match,
                    "workspace_match": round(workspace_match, 4),
                    "retrievability": round(retr, 4),
                    "gist_retrievability": round(r_eff, 4),
                    "utility": r["utility"],
                    "stability_days": r["stability"],
                    "gist_words": gist,
                    "expansion_terms": [
                        {"cue": cue, "via_word": w,
                         "strength": strength, "via": via}
                        for cue, (w, strength, via)
                        in sorted(exp_match.items())],
                    "components": {
                        "relevance": round(
                            cue_weight / max(1, len(terms)),
                            4),
                        "recency": round(recency, 4),
                        "importance": importance},
                    "faded": bool(r["faded"])}}
               for (score, _ts, r, matched, overlap, recency,
                    emotion_match, workspace_match, retr,
                    r_eff, gist, ep_list, _ep_words,
                    encoded, text_only, diag_mean, lure_sim,
                    distinguishing, lure_risk, separation,
                    exp_match, importance, cue_weight)
               in hits[:limit]]
        if len(cached) > 128:
            cached.clear()
        cached[cache_key] = (time.time(), [dict(h) for h in out])
        return out

    @staticmethod
    def retrievability(row, now=None, gist=False):
        """Forgetting curve R = exp(-age / stability).

        Age runs from the last retrieval/replay (last_access)
        when there is one, else from encoding. Stability is
        the episode's own time-constant in days: sleep grows
        it for useful material, so the same age forgets junk
        and keeps what earned replay. Legacy rows without a
        measured stability derive a conservative one from
        their replay count rather than fading on deploy.
        gist=True reads the slower meaning trace (~3x)."""
        now = time.time() if now is None else float(now)
        keys = row.keys() if hasattr(row, "keys") else row
        stab = row["stability"] if "stability" in keys else None
        if not stab:
            replays = (row["replays"] or 0) \
                if "replays" in keys else 0
            stab = 21.0 + 7.0 * replays
        anchor = None
        if "last_access" in keys:
            anchor = row["last_access"]
        anchor = anchor or row["ts"] or now
        age_days = max(0.0, (now - anchor) / 86400.0)
        return math.exp(-age_days / (stab * (3.0 if gist else 1.0)))

    @_locked
    def reconsolidate(self, episode_id, prediction_error,
                      now=None):
        """Retrieval makes a memory labile; what happens next
        decides whether it restabilises stronger.

        A moderate prediction error on recall (the cue partly
        matched, partly surprised) is the updating signal:
        stability grows with the error and the episode's
        measured utility, and a faded trace can revive. No
        error (exact repetition) teaches almost nothing; a
        near-total mismatch is not this memory being updated
        but a different one, so it does not overwrite it."""
        now = time.time() if now is None else float(now)
        r = self.db.execute(
            "SELECT * FROM episodes WHERE id=?",
            (episode_id,)).fetchone()
        if r is None:
            return None
        pe = max(0.0, min(1.0, float(prediction_error or 0.0)))
        gain = 4.0 * pe * (1.0 - pe)  # inverted-U, peak at .5
        utility = r["utility"]
        utility = 0.4 if utility is None else float(utility)
        stab = r["stability"] or (21.0 + 7.0 * (r["replays"] or 0))
        new_stab = min(365.0, stab * (1.0 + 0.6 * gain * utility))
        revived = bool(r["faded"]) and gain > 0.25
        self.db.execute(
            "UPDATE episodes SET stability=?, last_access=?, "
            "recalls=COALESCE(recalls,0)+1, "
            "faded=CASE WHEN ? THEN 0 ELSE faded END "
            "WHERE id=?",
            (new_stab, now, 1 if revived else 0, episode_id))
        self.db.commit()
        cache = getattr(self, "_recall_cache", None)
        if cache:
            cache.clear()
        return {"episode_id": episode_id,
                "prediction_error": round(pe, 4),
                "gain": round(gain, 4),
                "stability_before": round(stab, 3),
                "stability_after": round(new_stab, 3),
                "revived": revived}

    # Prospective markers: words in the episode's own text
    # stating it will be needed again. Evidence in the
    # record, not a seeded example.
    _FUTURE_MARKERS = (
        "tomorrow", "later", "remind", "remember", "deadline",
        "appointment", "exam", "interview", "scheduled",
        "schedule", "planned", "upcoming", "prospective",
        "next week", "next month", "will need",
        "must not forget", "do not forget")

    @classmethod
    def future_relevance_of(cls, e):
        """How strongly this episode is tagged for future use.

        Two measured sources: prospective language in its own
        text (an explicit statement it will be needed again)
        and its recall history (material actually retrieved
        before predicts retrieval again). The sleep benefit
        of expected retrieval is contested in humans (Wilhelm
        et al. 2011 vs later failed replications), so the
        weight this tag carries in consolidation is small.
        """
        text = (e.get("text") or "").lower()
        hits = sum(1 for m in cls._FUTURE_MARKERS if m in text)
        stated = min(1.0, 0.5 + 0.5 * (hits - 1)) if hits else 0.0
        recalled = min(1.0, (e.get("recalls") or 0) / 2.0) * 0.6
        return round(max(stated, recalled), 4)

    def consolidate(self, limit=30, now=None, cue_words=None):
        with self.lock:
            return self._consolidate(limit, now=now,
                                     cue_words=cue_words)
    def _consolidate(self, limit=30, now=None, cue_words=None):
        """Sleep: selective consolidation, not uniform decay.

        Replay is chosen and weighted by measured utility --
        corroboration across distinct episodes, source
        evidence quality, typed relations among its words,
        field coherence, and lived outcome -- and by spacing:
        a partly-forgotten useful episode gains most from
        replay, an already-fresh one almost nothing, so
        replay cannot amplify junk or run away. Gist words
        (words corroborated across episodes) are extracted
        and their links strengthened; no arbitrary pair is
        ever welded. Lived edges downscale selectively
        (weak edges fade fast, strong ones barely move) and
        renormalise above a soft cap; edges/episodes that
        fade are flagged, never deleted, so provenance
        survives forgetting.

        Sleep also needs pressure: consolidation dose scales
        with wake learning since the last sleep (new
        episodes) and elapsed time, and a repeat call with
        neither is refractory -- a no-op, not another round
        of downscaling. Replay selectivity adds a small
        future-relevance tag and, when cue words are given,
        targeted reactivation: cued episodes replay stronger
        in this NREM-like phase, competitors sharing their
        words but not the cue replay weaker. REM-like
        recombination afterwards pairs corroborated gist
        words across different episodes into incubation
        candidates; it welds no edge and ignores the cue
        (targeted reactivation is an NREM effect)."""
        now = time.time() if now is None else float(now)
        cue = {str(w).strip().lower() for w in (cue_words or [])
               if str(w).strip()}
        _max_row = self.db.execute(
            "SELECT MAX(id) AS m FROM episodes").fetchone()
        max_ep_id = int(_max_row["m"] or 0) if _max_row else 0
        _sleep = self.get_state("sleep_consolidation", None)
        if _sleep:
            new_eps = max(0, max_ep_id - int(
                _sleep.get("episode_watermark") or 0))
            elapsed_h = max(0.0, (now - float(
                _sleep.get("last_ts") or now)) / 3600.0)
            dose = max(min(1.0, new_eps / 12.0),
                       min(1.0, elapsed_h / 20.0))
        else:
            new_eps, elapsed_h, dose = max_ep_id, None, 1.0
        pressure = {"dose": round(dose, 4),
                    "new_episodes": new_eps,
                    "elapsed_hours": (round(elapsed_h, 3)
                                      if elapsed_h is not None
                                      else None),
                    "sleeps": int((_sleep or {}).get("count")
                                  or 0)}
        if dose < 0.15:
            # No wake learning and no time since the last
            # sleep: nothing new to consolidate, and repeated
            # calls must not keep fading lived edges.
            return {"replayed_episodes": 0, "replayed_links": 0,
                    "downscale": "none: refractory, no sleep "
                                 "pressure",
                    "pruned": 0, "faded_edges": 0,
                    "faded_episodes": 0, "gist_links": [],
                    "rem_recombinations": [], "rem_detail": [],
                    "mean_utility": None, "junk_demoted": 0,
                    "rare_demoted": 0, "refractory": True,
                    "sleep_pressure": pressure,
                    "future_tagged": 0,
                    "mean_future_relevance": None,
                    "cue_words": sorted(cue), "cued_episodes": 0,
                    "competitor_episodes": 0,
                    "reflections_written": [],
                    "procedures_written": []}
        from meaning import (REQUEST_SOURCES, request_weight,
                             pair_compatible)
        # bounded corroboration scan: pair/word counts over
        # distinct recent episodes (the evidence utility is
        # measured from, not assumed)
        scan = [dict(r) for r in self.db.execute(
            "SELECT id, source, words FROM episodes "
            "ORDER BY id DESC LIMIT 1000")]
        pair_eps, word_eps = {}, {}
        pair_ep_ids = {}
        cooccur_eps, cooccur_ids = {}, {}
        for e in scan:
            if e["source"] in REQUEST_SOURCES:
                # an asker's ingredient list corroborates
                # nothing: repetition there is juxtaposition,
                # not lived evidence
                continue
            ws = json.loads(e["words"] or "[]")
            for w in set(ws):
                word_eps[w] = word_eps.get(w, 0) + 1
            for a, b in zip(ws, ws[1:]):
                if a != b:
                    k = frozenset((a, b))
                    pair_eps[k] = pair_eps.get(k, 0) + 1
                    pair_ep_ids.setdefault(k, []).append(e["id"])
            # reflection pattern: co-occurrence anywhere in the
            # episode, not only adjacency -- the same company
            # in different word order is the same pattern
            uniq = list(dict.fromkeys(ws))[:14]
            for i, a in enumerate(uniq):
                for b in uniq[i + 1:]:
                    k = frozenset((a, b))
                    cooccur_eps[k] = cooccur_eps.get(k, 0) + 1
                    cooccur_ids.setdefault(k, []).append(e["id"])
        markers = []
        try:
            for r in self.db.execute(
                    "SELECT chain, outcome FROM somatic_markers "
                    "ORDER BY id DESC LIMIT 200"):
                markers.append(
                    (set(json.loads(r["chain"] or "[]")),
                     float(r["outcome"] or 0.0)))
        except Exception:
            pass
        recent = self.recent_episodes(max(10, limit - 10))
        seen = {e["id"] for e in recent}
        older = [dict(r) for r in self.db.execute(
            "SELECT * FROM episodes WHERE id >= "
            "(SELECT ABS(RANDOM()) % MAX(1, MAX(id)) "
            "FROM episodes) LIMIT ?", (limit,))]
        if len(older) < 10:
            older += [dict(r) for r in self.db.execute(
                "SELECT * FROM episodes ORDER BY id DESC "
                "LIMIT ?", (limit,))]
        for e in older:
            e["words"] = json.loads(e["words"] or "[]")
        eps = list(reversed(recent)) + [e for e in older
                                        if e["id"] not in seen][:10]
        # typed relations among candidate words, one query
        union = sorted({w for e in eps
                        for w in (e.get("words") or [])})
        rel_pairs = set()
        if union:
            q = ",".join("?" * len(union))
            rel_pairs = {frozenset((r["a"], r["b"]))
                         for r in self.db.execute(
                             f"SELECT a, b FROM relations "
                             f"WHERE a IN ({q}) LIMIT 5000",
                             union)}
        fields = self.node_fields(union) if union else {}

        def utility_of(e):
            ws = e.get("words") or []
            pairs = [frozenset((a, b))
                     for a, b in zip(ws, ws[1:]) if a != b]
            corrob = (sum(min(1.0, (pair_eps.get(k, 1) - 1) / 2.0)
                          for k in pairs) / len(pairs)
                      if pairs else 0.0)
            escale = (request_weight(ws)
                      if e.get("source") in REQUEST_SOURCES
                      else 1.0)
            rel = (sum(1 for k in pairs if k in rel_pairs)
                   / len(pairs) if pairs else 0.0)
            coh = (sum(1.0 if pair_compatible(
                        fields.get(a, "general"),
                        fields.get(b, "general")) else 0.0
                       for a, b in zip(ws, ws[1:]))
                   / len(pairs) if pairs else 0.5)
            outs = [o for chain, o in markers
                    if len(chain & set(ws)) >= 2]
            outcome = (max(0.0, min(1.0, 0.5 + sum(outs)
                                    / len(outs)))
                       if outs else 0.5)
            return max(0.0, min(1.0,
                                0.50 * corrob + 0.20 * escale
                                + 0.10 * rel + 0.10 * coh
                                + 0.10 * outcome))

        # selective downscale + renormalisation first, so
        # replay below is measured against the slept graph:
        # weak lived edges lose ~4%/sleep, strong ones ~0;
        # weights above the soft cap halve their excess, so
        # no link can sit at 96 while meaning 8
        self.db.execute(
            "UPDATE edges SET weight=weight*"
            "(1-?*exp(-weight)) "
            "WHERE lived=1 AND COALESCE(faded,0)=0",
            (0.04 * dose,))
        self.db.execute(
            "UPDATE edges SET weight=8+(weight-8)*0.5 "
            "WHERE lived=1 AND weight>8")
        tick = self._belief_tick()
        if dose >= 0.34:
            cur = self.db.execute(
                "UPDATE edges SET faded=1, "
                "previous_weight=weight, "
                "previous_evidence='faded in sleep: "
                "downscaled below retrievability without "
                "corroborating replay', weakened_tick=? "
                "WHERE weight<0.08 AND lived=1 "
                "AND COALESCE(faded,0)=0", (tick,))
            faded_edges = cur.rowcount
        else:
            faded_edges = 0
        self.db.commit()

        replayed = 0; gist_links = []; faded_eps = 0
        utilities = []; futures = []
        future_tagged = 0; cued_eps = 0; competitor_eps = 0
        replayed_gist = []  # (episode_id, gist words)
        # targeted reactivation targets, decided before replay:
        # an episode holding a cue word is cued; one sharing
        # words with a cued episode but holding no cue itself
        # is its competitor
        cued_ids = {e["id"] for e in eps
                    if cue & set(e.get("words") or [])}
        cued_words = set()
        for e in eps:
            if e["id"] in cued_ids:
                cued_words |= set(e.get("words") or [])
        for e in eps:
            ws = e.get("words") or []
            if not ws:
                continue
            future = self.future_relevance_of(e)
            futures.append(future)
            if future >= 0.5:
                future_tagged += 1
            # small, contested-effect weight: the tag nudges
            # selectivity, it never overrides corroboration
            utility = utility_of(e)
            utility = min(1.0, utility
                          + 0.10 * future * (1.0 - utility))
            utilities.append(utility)
            retr = self.retrievability(e, now)
            spacing = 1.0 - retr
            # gist: words this episode shares with other lived
            # episodes -- the meaning that survives verbatim
            gist = [w for w in dict.fromkeys(ws)
                    if word_eps.get(w, 0) >= 2]
            stab = e.get("stability") or \
                (21.0 + 7.0 * (e.get("replays") or 0))
            if utility < 0.4 and retr < 0.03:
                # weak, uncorroborated and already below
                # retrievability: fade it honestly. The row,
                # source and text stay; recall stops
                # surfacing it and generation stops quoting it
                self.db.execute(
                    "UPDATE episodes SET faded=1, utility=?, "
                    "gist_words=?, future_relevance=? "
                    "WHERE id=?",
                    (utility, json.dumps(gist), future,
                     e["id"]))
                if not e.get("faded"):
                    faded_eps += 1
                continue
            if utility < 0.4 and retr <= 0.5:
                # aged and uncorroborated: sleep does not
                # rehearse it back to freshness; it keeps
                # decaying on its own curve (a fresh fragile
                # episode still gets its first replay above
                # retrievability 0.5, whatever its utility)
                self.db.execute(
                    "UPDATE episodes SET utility=?, "
                    "gist_words=?, future_relevance=? "
                    "WHERE id=?",
                    (utility, json.dumps(gist), future,
                     e["id"]))
                continue
            # replay gain: utility^2 (junk barely moves) x
            # spacing (fresh memories gain ~nothing, so
            # repeated sleep cannot run away) x diminishing
            # returns on the link's current weight
            # first consolidation of a fresh episode still
            # counts (the night after learning); after that,
            # only real spacing earns more stability, so
            # repeated sleep at one instant cannot inflate it
            spacing_eff = max(
                spacing, 0.3 if not e.get("replays") else 0.0)
            gain = utility * utility * spacing_eff
            # targeted reactivation, NREM phase only: a cue
            # bound to this episode strengthens its replay by
            # a capped, meta-analytic-scale amount; a
            # competitor sharing its words without the cue
            # replays weaker, so cueing sharpens rather than
            # merely amplifies
            if e["id"] in cued_ids:
                gain *= 1.30
                cued_eps += 1
            elif cue and cued_words & set(ws):
                gain *= 0.80
                competitor_eps += 1
            if gist:
                replayed_gist.append((e["id"], gist))
            new_stab = min(365.0, stab * (1.0 + 1.2 * gain))
            rc = (e.get("replays") or 0) + 1
            self.db.execute(
                "UPDATE episodes SET fragile=0, replays=?, "
                "stability=?, utility=?, gist_words=?, "
                "future_relevance=?, "
                "last_access=? WHERE id=?",
                (rc, new_stab, utility, json.dumps(gist),
                 future,
                 now if gain > 0.05 else e.get("last_access"),
                 e["id"]))
            pairs = list(zip(ws, ws[1:]))
            gist_pairs = [(a, b) for i, a in enumerate(gist)
                          for b in gist[i + 1:]]
            for a, b in pairs + gist_pairs:
                if a == b:
                    continue
                row = self.db.execute(
                    "SELECT weight FROM edges WHERE a=? AND b=?",
                    (a, b)).fetchone()
                w = row["weight"] if row else 0.0
                delta = 0.35 * gain / (1.0 + max(0.0, w))
                if delta < 0.001:
                    continue
                self.link(a, b, delta)
                replayed += 1
                if (a, b) in gist_pairs and a not in ws[:0]:
                    gist_links.append([a, b])
        self.db.commit()
        try:
            junk_demoted = self.demote_function_words()
        except Exception:
            junk_demoted = 0
        try:
            rare_demoted = self.demote_rare_name_nodes()
        except Exception:
            rare_demoted = 0
        # REM-like recombination, distinct from gist replay:
        # corroborated gist words from DIFFERENT episodes,
        # field-compatible, not already linked, paired as
        # incubation candidates. No edge is welded -- a
        # recombination is a candidate for waking thought to
        # test, not a memory. The cue plays no part here:
        # targeted reactivation is an NREM effect, and the
        # emotional tag of the source episodes is stripped,
        # only the gist words carry over.
        gist_set = {tuple(sorted(x)) for x in gist_links}
        rem_candidates = []
        for i, (id_a, gist_a) in enumerate(replayed_gist):
            for id_b, gist_b in replayed_gist[i + 1:]:
                for a in gist_a:
                    for b in gist_b:
                        if a == b or a in gist_b or b in gist_a:
                            continue
                        pair = tuple(sorted((a, b)))
                        if pair in gist_set:
                            continue
                        if not pair_compatible(
                                fields.get(a, "general"),
                                fields.get(b, "general")):
                            continue
                        row = self.db.execute(
                            "SELECT weight FROM edges "
                            "WHERE a=? AND b=?",
                            (a, b)).fetchone()
                        if row and row["weight"]:
                            continue
                        score = (word_eps.get(a, 0)
                                 * word_eps.get(b, 0))
                        rem_candidates.append(
                            (score, pair, (id_a, id_b)))
        rem_candidates.sort(key=lambda x: (-x[0], x[1]))
        rem_detail, rem_seen = [], set()
        for score, pair, ep_ids in rem_candidates:
            if pair in rem_seen:
                continue
            rem_seen.add(pair)
            rem_detail.append(
                {"pair": list(pair),
                 "from_episodes": list(ep_ids),
                 "corroboration": score})
            if len(rem_detail) >= 6:
                break
        if rem_detail:
            self.set_state("rem_recombinations",
                           {"ts": now, "pairs": rem_detail})
        # Reflection records (blueprint section 10): a word
        # pair corroborated across >=3 distinct lived episodes
        # becomes a structured co_observed claim with the
        # supporting episode ids. The claim is exactly what
        # the evidence entails -- repeated company, not a
        # semantic relation -- and originals stay untouched.
        reflections_written = []
        try:
            _pairs_ranked = sorted(
                ((c, tuple(sorted(k))) for k, c in
                 cooccur_eps.items() if c >= 3),
                key=lambda x: (-x[0], x[1]))
            for _count, (_a, _b) in _pairs_ranked[:3]:
                _rid = self.save_reflection(
                    claim_entities=[_a, _b],
                    claim_relations=[{
                        "a": _a, "rel": "co_observed",
                        "b": _b, "episodes": _count}],
                    evidence_ids=sorted(set(
                        cooccur_ids.get(
                            frozenset((_a, _b)), [])))[:20],
                    confidence=min(0.85,
                                   0.4 + 0.12 * _count),
                    derived_from="consolidation",
                    scope_words=[_a, _b])
                reflections_written.append(_rid)
        except Exception:
            reflections_written = []
        # Procedural records from repeated successful outcome
        # markers: the same thought chain paying off at least
        # twice is a reusable method with evidence, not a
        # one-off. Failure markers for the same chain count
        # against it in the same record.
        procedures_written = []
        try:
            from collections import Counter as _Counter
            _chains = {}
            for r in self.db.execute(
                    "SELECT chain, outcome FROM "
                    "somatic_markers ORDER BY id DESC "
                    "LIMIT 200"):
                _chain = tuple(json.loads(
                    r["chain"] or "[]")[:6])
                if len(_chain) < 3:
                    continue
                slot = _chains.setdefault(
                    _chain, {"success": 0, "failure": 0})
                if float(r["outcome"] or 0) > 0:
                    slot["success"] += 1
                elif float(r["outcome"] or 0) < 0:
                    slot["failure"] += 1
            _ranked_chains = sorted(
                ((v["success"], k, v) for k, v in
                 _chains.items() if v["success"] >= 2),
                key=lambda x: (-x[0], x[1]))
            for _succ, _chain, _v in _ranked_chains[:2]:
                _pid = self.save_procedure(
                    name="chain:" + "-".join(_chain[:3]),
                    preconditions=list(_chain[:2]),
                    steps=[{"chain": list(_chain)}],
                    expected_results="positive outcome marker",
                    failure_cases=(
                        ["negative outcome marker"]
                        if _v["failure"] else []),
                    validation_method=(
                        "somatic marker outcomes in "
                        "consolidation"),
                    success=0, failure=0,
                    confidence=min(0.85, 0.4 + 0.15 * _succ),
                    provenance="consolidation",
                    words=list(_chain))
                # counts set from evidence, not incremented
                # per sleep: repeated consolidation must not
                # inflate the outcome record
                self.db.execute(
                    "UPDATE procedures SET success_count=?, "
                    "failure_count=?, confidence=? WHERE id=?",
                    (_v["success"], _v["failure"],
                     (_v["success"] + 1.0)
                     / (_v["success"] + _v["failure"] + 2.0),
                     _pid))
                self.db.commit()
                procedures_written.append(_pid)
        except Exception:
            procedures_written = []
        self.set_state("sleep_consolidation",
                       {"last_ts": now,
                        "episode_watermark": max_ep_id,
                        "count": pressure["sleeps"] + 1})
        cache = getattr(self, "_recall_cache", None)
        if cache:
            cache.clear()
        return {"replayed_episodes": len(eps),
                "replayed_links": replayed,
                "downscale": "selective: 1-"
                             f"{0.04 * dose:.4f}*exp(-weight)",
                "pruned": 0,
                "faded_edges": faded_edges,
                "faded_episodes": faded_eps,
                "gist_links": [list(x) for x in
                               dict.fromkeys(map(tuple,
                                                 gist_links))][:12],
                "rem_recombinations": [d["pair"]
                                       for d in rem_detail],
                "rem_detail": rem_detail,
                "mean_utility": round(
                    sum(utilities) / len(utilities), 4)
                if utilities else None,
                "junk_demoted": junk_demoted,
                "rare_demoted": rare_demoted,
                "refractory": False,
                "sleep_pressure": pressure,
                "future_tagged": future_tagged,
                "mean_future_relevance": round(
                    sum(futures) / len(futures), 4)
                if futures else None,
                "cue_words": sorted(cue),
                "cued_episodes": cued_eps,
                "competitor_episodes": competitor_eps,
                "reflections_written": reflections_written,
                "procedures_written": procedures_written}
    @_locked
    def add_marker(self,thought,chain,need,outcome):
        self.db.execute("INSERT INTO somatic_markers(ts,thought,chain,need,outcome) VALUES(?,?,?,?,?)",
                        (time.time(),thought,json.dumps(chain),need,outcome)); self.db.commit()
    @staticmethod
    def _marker_relevance(chain, ws, anchor):
        """Earned relevance of a marker chain to a query.

        Shared by failure recall and somatic bias so both judge
        relevance the same way: a specific anchor word counts 2,
        a specific associate 1, seed hub words half that, and a
        lone match inside a long chain is diluted away."""
        from meaning import SEED_WORDS
        matched = sorted(set(chain) & ws)
        score = 0.0
        for w in matched:
            base = 2.0 if w in anchor else 1.0
            if w in SEED_WORDS:
                base *= 0.5
            score += base
        if len(matched) == 1 and len(set(chain)) > 3:
            score *= 3.0 / len(set(chain))
        return matched, score
    def _marker_rows(self, negative=False):
        """Parsed somatic markers, cached on the newest marker
        id: _bids asked marker_bias six times per tick and each
        call re-fetched and re-parsed 200 JSON chains. Markers
        are append-only, so max(id) is an exact version; a new
        marker (tick LEARN, feedback) invalidates by moving it.
        The negative window keeps its own newest-100 shape."""
        top = self.db.execute(
            "SELECT MAX(id) m FROM somatic_markers").fetchone()
        version = top["m"] if top else None
        cache = getattr(self, "_marker_cache", None) or {}
        hit = cache.get(negative)
        if hit and hit[0] == version:
            return hit[1]
        if negative:
            rows = self.db.execute(
                "SELECT thought,chain,outcome "
                "FROM somatic_markers WHERE outcome<0 "
                "ORDER BY id DESC LIMIT 100").fetchall()
        else:
            rows = self.db.execute(
                "SELECT thought,chain,need,outcome "
                "FROM somatic_markers "
                "ORDER BY id DESC LIMIT 200").fetchall()
        parsed = [{**dict(r),
                   "chain": [str(w).lower() for w in
                             json.loads(r["chain"] or "[]")]}
                  for r in rows]
        cache[negative] = (version, parsed)
        self._marker_cache = cache
        return parsed

    def marker_bias(self, words, need=None):
        """Somatic steering from past outcomes, relevance-weighted.

        Any-overlap matching let one hub word (trust/care) or one
        stray word in a long chain bias every bid equally, and the
        need that drove the original thought was stored but never
        read -- so the bias was a constant added to all activities
        and steered nothing. Now a marker counts by earned
        relevance (quadratically, so strays fade), and a marker
        earned under a different need generalises only partly:
        failing while seeking safety is weaker evidence about
        exploring than failing while exploring."""
        rows = self._marker_rows()
        ws = {str(w).lower() for w in words}
        total = weight_sum = 0.0
        for r in rows:
            chain = r["chain"]
            _, score = self._marker_relevance(chain, ws, ws)
            if score <= 0:
                continue
            weight = min(1.0, score / 2.0) ** 2
            if need is not None and r["need"] != need:
                weight *= 0.35
            total += r["outcome"] * weight
            weight_sum += weight
        if not weight_sum:
            return 0.0
        # denominator floor: one weak marker is weak evidence,
        # not a full-strength average of itself
        return round(max(-.2, min(.2,
                     total / max(1.0, weight_sum) * .2)), 3)
    def negative_markers(self, words, limit=3, anchor_words=None):
        """Past failures relevant to this task, domain-anchored.

        Any-overlap matching let a marker surface on one stray chain
        word: an unrelated failed thought was quoted as this task's
        failure memory because a single associate (or one hub word
        in a long chain) happened to match. Relevance is earned:
        a specific task word counts 2, a specific associate 1, seed
        hub words half that, and a lone match inside a long chain
        is diluted away. Score >= 2 to qualify; best first."""
        ws = {str(w).lower() for w in words}
        anchor = ({str(w).lower() for w in anchor_words}
                  if anchor_words is not None else ws)
        rows = self._marker_rows(negative=True)
        scored = []
        for r in rows:
            chain = r["chain"]
            matched, score = self._marker_relevance(chain, ws, anchor)
            if score < 2.0:
                continue
            d = {**r, "chain": json.dumps(chain)}
            d["matched_words"] = matched
            d["relevance"] = round(score, 3)
            scored.append(d)
        scored.sort(key=lambda d: (-d["relevance"], d["outcome"]))
        return scored[:limit]
    def episode_count(self):
        return self.db.execute("SELECT COUNT(*) c FROM episodes").fetchone()["c"]


    # ---- background work queue ----
    @_locked
    def add_task(self, text):
        cur = self.db.execute(
            "INSERT INTO tasks(ts,text) VALUES(?,?)", (time.time(), text))
        self.db.commit()
        return cur.lastrowid

    @_locked
    def next_task(self):
        row = self.db.execute(
            "SELECT * FROM tasks WHERE status='pending' ORDER BY id "
            "LIMIT 1").fetchone()
        if not row:
            return None
        self.db.execute("UPDATE tasks SET status='working' WHERE id=?",
                        (row["id"],))
        self.db.commit()
        return dict(row)

    @_locked
    def finish_task(self, task_id, result):
        self.db.execute(
            "UPDATE tasks SET status='done', result=?, done_ts=? WHERE id=?",
            (result, time.time(), task_id))
        self.db.commit()

    def tasks(self, limit=15):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM tasks ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()]


    # ---- meaning: embeddings, relations, provenance ----
    def rebuild_embeddings(self, limit=600):
        """PPMI rebuild: snapshot inputs under the lock, compute
        outside it, write back under it. The old @_locked build
        held the store lock for the whole computation (task path
        triggers this whenever episodes move), stalling streams
        and requests behind it; concurrent rebuilds now coalesce
        instead of piling up."""
        if not self._rebuild_guard.acquire(blocking=False):
            return getattr(self, "_last_embedding_count", 0)
        try:
            from meaning import (build_ppmi, REQUEST_SOURCES,
                                 request_weight)
            with self.lock:
                # a duplicate-merged episode carries its
                # repetitions in recalls: PPMI must see
                # repeated lived evidence as stronger than a
                # single juxtaposition, or dedup silently
                # flattens evidence-weighted association
                eps = [((e.get("words") or []),
                        (request_weight(e.get("words") or [])
                         if e.get("source") in REQUEST_SOURCES
                         else 1.0)
                        * min(3.0, 1.0 + 0.7 * math.log1p(
                            e.get("recalls") or 0)))
                       for e in self.recent_episodes(limit)]
                edges = [(r["a"], r["b"], min(r["weight"] or 0, 3.0))
                         for r in self.db.execute(
                             "SELECT a,b,weight FROM edges "
                             "WHERE a<b AND COALESCE(faded,0)=0 "
                             "ORDER BY weight DESC "
                             "LIMIT 6000")]
                ep_count = self.episode_count()
            vectors = build_ppmi(eps, edges)
            now = time.time()
            with self.lock:
                self.db.executemany(
                    "INSERT INTO embeddings(word,vector,updated) "
                    "VALUES(?,?,?) ON CONFLICT(word) DO UPDATE SET "
                    "vector=excluded.vector,"
                    "updated=excluded.updated",
                    [(w, json.dumps(v), now)
                     for w, v in vectors.items()])
                self.db.commit()
                self.set_state("embeddings_episodes", ep_count)
                self.set_state("embeddings_version", 5)
            self._last_embedding_count = len(vectors)
            return len(vectors)
        finally:
            self._rebuild_guard.release()

    def embedding(self, word):
        r = self.db.execute("SELECT vector FROM embeddings WHERE word=?",
                            (word.lower(),)).fetchone()
        return json.loads(r["vector"]) if r else {}

    def _embedding_cache(self):
        key = (self.get_state("embeddings_episodes", 0),
               self.get_state("embeddings_version", 0),
               self.episode_count() // 25)
        cached = getattr(self, "_emb_cache", None)
        if cached and cached[0] == key:
            return cached[1]
        # one builder at a time: concurrent tasks used to each
        # reload every embedding vector when the key rolled
        with self._emb_guard:
            cached = getattr(self, "_emb_cache", None)
            if cached and cached[0] == key:
                return cached[1]
            return self._build_embedding_cache(key)

    def _build_embedding_cache(self, key):
        vectors, inverted = {}, {}
        for r in self.db.execute("SELECT word,vector FROM embeddings"):
            vec = json.loads(r["vector"])
            vectors[r["word"]] = vec
            for ctx in vec:
                inverted.setdefault(ctx, []).append(r["word"])
        from meaning import REQUEST_SOURCES, request_weight
        # repetition weight matches rebuild_embeddings: a
        # duplicate-merged episode's recalls are its repeated
        # lived evidence for pair/thin factors below
        ep_words = [(set(json.loads(r["words"] or "[]")),
                     (request_weight(json.loads(r["words"] or "[]"))
                      if r["source"] in REQUEST_SOURCES else 1.0)
                     * min(3.0, 1.0 + 0.7 * math.log1p(
                         r["recalls"] or 0)))
                    for r in self.db.execute(
                        "SELECT words, source, recalls FROM "
                        "episodes ORDER BY id DESC LIMIT 600")]
        from collections import Counter
        ep_count = Counter()
        for ws, ew in ep_words:
            for w in ws:
                ep_count[w] += ew
        data = (vectors, inverted, ep_words, ep_count)
        self._emb_cache = (key, data)
        return data

    def semantic_neighbours(self, word, k=8):
        """Blend second-order similarity (PPMI cosine: shared contexts)
        with first-order association (direct PPMI of the pair).
        Cosine alone misses direct associates whose contexts differ
        (rain->water); direct alone misses true synonyms."""
        from meaning import is_meta
        import math
        vectors, inverted, ep_words, ep_count = \
            self._embedding_cache()
        w0 = word.lower()
        # result cache on the embedding-cache key: the same
        # seed words (farmer/shop/exam) recur across tasks and
        # each call rescanned 600 episodes + candidate vectors;
        # the key rolls with embeddings/episode bucket, so a
        # cached slate is never older than the vectors it
        # was computed from
        _emb_key = (getattr(self, "_emb_cache", (None,))[0],
                    w0, k)
        _sem = getattr(self, "_sem_cache", None)
        if _sem is not None and _emb_key in _sem:
            return [dict(r) for r in _sem[_emb_key]]
        base = vectors.get(w0) or {}
        if not base:
            return []
        peak = max(base.values()) or 1.0
        base_norm = math.sqrt(sum(v * v for v in base.values())) or 1.0
        # Pair evidence: episodes where word and candidate actually
        # co-occurred, damped so one shared episode cannot equal
        # fifty ("farmer" -> "musician" from one sensed story).
        from collections import Counter
        pair = Counter()
        for ws, ew in ep_words:
            if w0 in ws or w0 + "s" in ws:
                for w in ws:
                    pair[w] += ew
        base_eps = max(ep_count.get(w0, 0), ep_count.get(w0 + "s", 0))
        # Only candidates sharing a context (or directly associated)
        # can score; scanning/parsing every vector per seed word
        # was 71% of task latency at corpus scale.
        cand_words = set(base)
        for ctx in base:
            cand_words.update(inverted.get(ctx, ()))
        scored = []
        for cand in cand_words:
            if cand == w0 or is_meta(cand):
                continue
            vec = vectors.get(cand) or {}
            shared_keys = [c for c in base if c in vec]
            shared = len(shared_keys)
            if shared:
                dot = sum(base[c] * vec[c] for c in shared_keys)
                norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
                sim = (dot / (base_norm * norm)
                       * shared / (shared + 1.5))
            else:
                sim = 0.0
            seen = max(pair.get(cand, 0), pair.get(cand + "s", 0))
            direct = (base.get(cand, 0.0) / peak
                      * seen / (seen + 2.0))
            thin = min(base_eps, max(ep_count.get(cand, 0),
                                     ep_count.get(cand + "s", 0)))
            score = (0.6 * sim + 0.4 * direct) * thin / (thin + 1.5)
            if score > 0.05:
                scored.append((round(score, 3), cand))
        scored.sort(reverse=True)
        result = [{"name": w, "similarity": s}
                  for s, w in scored[:k]]
        if _sem is None or len(_sem) > 512:
            _sem = {}
            self._sem_cache = _sem
        _sem[_emb_key] = [dict(r) for r in result]
        return result

    @_locked
    def add_relations(self, rels):
        n = 0
        from predict import STOP
        for _r in rels:
            if isinstance(_r, dict):
                a, rel, b = _r["a"], _r["rel"], _r["b"]
                ev = _r.get("evidence") or ""
                _verb = _r.get("verb")
                _arg3 = _r.get("arg3")
                _prep = _r.get("prep")
                _pol = _r.get("polarity")
                _conn = _r.get("connective")
                _sk = _r.get("source_kind")
            else:
                a, rel, b, ev = _r
                _verb = _arg3 = _prep = _conn = _sk = None
                _pol = None
            if a in STOP or b in STOP:
                continue
            if _verb is None and ev:
                # fidelity enrichment from the evidence
                # clause itself: the specific verb
                # between the endpoints and the
                # prepositional third argument survive
                # storage instead of collapsing to rel
                try:
                    import re as _re_fid
                    from meaning import VERB_LEMMAS \
                        as _vl_fid
                    _toks = _re_fid.findall(
                        r"[a-z][a-z-]*",
                        str(ev).lower())
                    _ai = next((i for i, t in
                                enumerate(_toks)
                                if t.rstrip("s") ==
                                str(a).rstrip("s")),
                               0)
                    _bi = next((i for i, t in
                                enumerate(_toks)
                                if i > _ai and
                                t.rstrip("s") ==
                                str(b).rstrip("s")),
                               len(_toks))
                    for _i, _t in enumerate(_toks):
                        if not (_ai < _i < _bi or
                                _bi <= _ai):
                            continue
                        _lem = _t[:-1] if _t.endswith(
                            "s") and len(_t) > 3 else _t
                        if _lem in _vl_fid and _t not in (
                                a, b) and _lem not in (
                                a, b):
                            _verb = _lem
                            for _j in range(
                                    _i + 1,
                                    min(len(_toks),
                                        _i + 6)):
                                if _toks[_j] in (
                                        "through", "into",
                                        "from", "to",
                                        "for", "with",
                                        "against",
                                        "between",
                                        "over", "under"):
                                    _prep = _toks[_j]
                                    _rest = [
                                        x for x in
                                        _toks[_j + 1:]
                                        if x not in (
                                            "the", "a",
                                            "an")]
                                    _cut = next(
                                        (i for i, x in
                                         enumerate(_rest)
                                         if x in (
                                             "so", "when",
                                             "because",
                                             "and")),
                                        len(_rest))
                                    _rest = _rest[:_cut]
                                    if _rest:
                                        _arg3 = _rest[-1]
                                    break
                            break
                except Exception:
                    pass
            if ev:
                _evl = str(ev).lower()
                if _pol is None:
                    _pol = -1 if any(
                        w in _evl.split() for w in (
                            "not", "no", "never",
                            "cannot", "n't")) else 1
                if _conn is None:
                    for _cw in ("because", "so",
                                "when", "until",
                                "then", "but"):
                        if (" " + _cw + " ") in \
                                (" " + _evl + " "):
                            _conn = _cw
                            break
            # Request-asserted arrows weigh less and never
            # overwrite lived/book evidence; a lived sighting
            # upgrades a request-tagged row's evidence.
            self.db.execute(
                "INSERT INTO relations(a,rel,b,weight,evidence,"
                "updated_ts,verb,arg3,prep,polarity,"
                "connective,source_kind) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(a,rel,b) DO UPDATE SET "
                "weight=weight+CASE WHEN excluded.evidence "
                "LIKE 'request:%' THEN 0.1 ELSE 0.3 END, "
                "evidence=CASE WHEN excluded.evidence "
                "LIKE 'request:%' AND relations.evidence "
                "NOT LIKE 'request:%' THEN relations.evidence "
                "ELSE excluded.evidence END, "
                "verb=COALESCE(excluded.verb, relations.verb), "
                "arg3=COALESCE(excluded.arg3, relations.arg3), "
                "prep=COALESCE(excluded.prep, relations.prep), "
                "polarity=COALESCE(excluded.polarity, "
                "relations.polarity), "
                "connective=COALESCE(excluded.connective, "
                "relations.connective), "
                "source_kind=COALESCE(excluded.source_kind, "
                "relations.source_kind), "
                "updated_ts=excluded.updated_ts",
                (a, rel, b, 1.0, ev, time.time(),
                 _verb, _arg3, _prep, _pol, _conn, _sk))
            n += 1
        self.db.commit()
        return n

    @_locked
    def repair_relations(self):
        """Re-extract stored relations from their own evidence.

        The old extractor stored "A because B" as A-->B (arrow
        backwards) and preference "customers like tea" as similar;
        those rows live in the snapshot DB and would keep teaching
        skeletons wrong structure after the extractor fix. Evidence
        is the sentence the relation came from, so re-extraction is
        the audit: rows the current extractor does not reproduce
        from untruncated evidence are deleted, reproduced-missing
        rows are inserted. Idempotent; feedback weights on kept
        rows are untouched."""
        from meaning import extract_relations, REQUEST_SOURCES
        rows = self.db.execute(
            "SELECT a, rel, b, evidence FROM relations WHERE "
            "evidence NOT LIKE 'conceptnet:%' AND "
            "evidence NOT LIKE 'wordnet:%' AND "
            # intervention arrows are earned by a deliberate act
            # and its outcome, not extracted from a sentence;
            # their tag evidence re-extracts to nothing and the
            # audit must never delete them
            "evidence NOT LIKE 'intervention:%' AND "
            # co_observed rows label adjacency, they are not
            # extracted arrows and re-extract to nothing
            "evidence NOT LIKE 'co_observed:%'").fetchall()
        # Arrows extracted from request episodes before source
        # tagging claim lived evidence they never had; retag
        # them (question-evidence rows are deleted below by
        # re-extraction, which now yields no arrows for them).
        req_texts, lived_texts = set(), set()
        for e in self.db.execute(
                "SELECT source, text FROM episodes "
                "ORDER BY id DESC LIMIT 5000"):
            (req_texts if e["source"] in REQUEST_SOURCES
             else lived_texts).add((e["text"] or "")[:200])
        have = {(r["a"], r["rel"], r["b"]) for r in rows}
        want, removed, added, retagged = set(), 0, 0, 0
        for r in rows:
            ev = r["evidence"] or ""
            if not ev.startswith("request:") \
                    and ev in req_texts and ev not in lived_texts:
                self.db.execute(
                    "UPDATE relations SET evidence=? WHERE a=? "
                    "AND rel=? AND b=? AND evidence=?",
                    ("request:" + ev, r["a"], r["rel"], r["b"], ev))
                ev = "request:" + ev; retagged += 1
            body = ev[len("request:"):] \
                if ev.startswith("request:") else ev
            if len(body) >= 200:
                want.add((r["a"], r["rel"], r["b"]))  # truncated: keep
                continue
            for a, rel, b, _ in extract_relations(
                    body, from_request=ev.startswith("request:")):
                want.add((a, rel, b))
                if (a, rel, b) not in have:
                    self.db.execute(
                        "INSERT OR IGNORE INTO relations"
                        "(a,rel,b,weight,evidence) VALUES(?,?,?,1.0,?)",
                        (a, rel, b, ev))
                    have.add((a, rel, b)); added += 1
        # corpus rows are not in `have`, so they can never be
        # deleted by this lived-evidence audit
        for a, rel, b in have - want:
            cur = self.db.execute(
                "DELETE FROM relations WHERE a=? AND rel=? AND b=?",
                (a, rel, b))
            removed += cur.rowcount
        self.db.commit()
        return {"removed": removed, "added": added,
                "retagged": retagged}

    def relations_for(self, words, limit=10, core=(),
                      include_co_observed=False):
        if not words:
            return []
        q = ",".join("?" * len(words))
        # co_observed adjacency rows label company-keeping,
        # not meaning: excluded from the arrow slate unless a
        # caller explicitly asks to inspect them
        _co = "" if include_co_observed else \
            "AND rel<>'co_observed' "
        # Pool must be wide: book weights tie near 0.89/0.71, so a
        # narrow weight-ordered pool is an arbitrary slice of the
        # vague majority and specific arrows (hunger
        # --causes-desire--> eat) never enter it.
        rows = self.db.execute(
            f"SELECT a,rel,b,weight,evidence,previous_weight,"
            f"previous_evidence,weakened_tick,history "
            f"FROM relations "
            f"WHERE (a IN ({q}) OR b IN ({q})) {_co}"
            f"ORDER BY weight DESC "
            f"LIMIT ?", list(words) + list(words)
            + [max(limit * 60, 600)]).fetchall()
        # A relation joining two lit concepts is evidence; a
        # high-weight relation from one generic word to anywhere
        # (automobile -> garage on a tea-shop task) is noise.
        # Relations touching the task's own words outrank
        # associate-to-associate ones (coffee --has--> caffeine
        # headed a tea-shop slate), and a relation the mind lived
        # outranks book knowledge of the same shape.
        ws = set(words)
        core = set(core) or ws
        def tier(r):
            # lived/sensed first, asker-stated next (specific
            # but un-lived), book next, co_observed adjacency
            # last: it is company-keeping, not meaning
            ev = r["evidence"] or ""
            if r["rel"] == "co_observed" or \
                    ev.startswith("co_observed:"):
                return 3
            if ev.startswith("request:"):
                return 1
            return 2 if ev.startswith(
                ("conceptnet:", "wordnet:")) else 0
        from meaning import REL_SPECIFICITY
        ranked = sorted(
            (self._row_with_versions(r) for r in rows),
            key=lambda r: (-((r["a"] in core) + (r["b"] in core)),
                           -((r["a"] in ws) + (r["b"] in ws)),
                           tier(r),
                           REL_SPECIFICITY.get(r["rel"], 6),
                           -r["weight"]))
        # Spread across words: core-touching rows filled the whole
        # fetch (shop/tea rows only), so associates arrived with
        # no relations and every skeleton fell back to the weak
        # field prior while structure sat unfetched in the DB.
        # Cap touches per requested word first (2: a skeleton
        # transfers at most two arrows per word anyway), then
        # fill any remaining slots by rank.
        out, touches = [], {}
        for r in ranked:
            if len(out) >= limit:
                break
            ends = [x for x in (r["a"], r["b"]) if x in ws]
            if any(touches.get(x, 0) >= 2 for x in ends):
                continue
            out.append(r)
            for x in ends:
                touches[x] = touches.get(x, 0) + 1
        if len(out) < limit:
            seen = {(r["a"], r["rel"], r["b"]) for r in out}
            for r in ranked:
                if len(out) >= limit:
                    break
                if (r["a"], r["rel"], r["b"]) not in seen:
                    out.append(r)
        # Provenance + corroboration on every arrow: book rows
        # (conceptnet/wordnet evidence) may only drive a thought
        # when a lived episode holds both endpoints; lived rows
        # are corroborated by their evidence. Asker-stated rows
        # are NOT corroborated: the request asserting an arrow
        # is not the mind having lived or verified it, and
        # marking it corroborated let invented request arrows
        # (clinic --opposite--> patients) drive done answers.
        # Corroboration is one batched episode scan for the
        # whole slate, not a LIKE scan per book row.
        _book_pairs = [(r["a"], r["b"]) for r in out
                       if str(r.get("evidence") or "").startswith(
                           ("conceptnet:", "wordnet:"))]
        _held = self._episode_pairs(_book_pairs) \
            if _book_pairs else set()
        for r in out:
            ev = str(r.get("evidence") or "")
            if ev.startswith(("conceptnet:", "wordnet:")):
                r["source"] = "book"
                r["corroborated"] = (r["a"], r["b"]) in _held
            elif ev.startswith("request:"):
                r["source"] = "request"; r["corroborated"] = False
            elif ev.startswith("intervention:"):
                r["source"] = "intervention"; r["corroborated"] = True
            elif r.get("rel") == "co_observed" or \
                    ev.startswith("co_observed:"):
                r["source"] = "co_observed"
                r["corroborated"] = False
            else:
                r["source"] = "lived"; r["corroborated"] = True
        return out

    def typed_relations(self, words, limit=None,
                        include_co_observed=False):
        """Every typed relation row touching any of `words`, raw.

        relations_for ranks and caps for task slates and pays an
        episode_pair lookup per book row; a multi-hop ask chain
        instead walks the typed graph itself and needs the whole
        frontier of one node at a time, provenance included, with
        no ranking opinion baked in. Indexed on both endpoints;
        commit-generation cached like the other graph reads."""
        words = [w.lower() for w in dict.fromkeys(words) if w]
        if not words:
            return []
        def build():
            q = ",".join("?" * len(words))
            _co = "" if include_co_observed else \
                "AND rel<>'co_observed'"
            sql = (f"SELECT a,rel,b,weight,evidence,"
                   f"previous_weight,previous_evidence,"
                   f"weakened_tick,history,verb,arg3,prep,"
                   f"polarity,connective,source_kind "
                   f"FROM relations "
                   f"WHERE (a IN ({q}) OR b IN ({q})) {_co}")
            args = words + words
            if limit:
                # bounded frontier for property binding:
                # strongest arrows first, latency-capped
                sql += " ORDER BY weight DESC LIMIT ?"
                args = args + [int(limit)]
            rows = self.db.execute(sql, args).fetchall()
            # JTMS-lite: relations justified only by a
            # superseded episode are OUT, not retrieval
            # material (provenance view keeps the ledger)
            return [self._row_with_versions(r) for r in rows
                    if not self._evidence_is_out(
                        r["evidence"])]
        return self._copy_rows(self._cached_read(
            ("typed_relations", tuple(words), limit,
             bool(include_co_observed)),
            build, ttl=120))

    def relation_systems(self, limit=16):
        """Lived typed-relation systems grouped by their
        evidence sentence, most recent first (Zoya mechanism
        retrieval): one episode's stated relations are one
        connected system with provenance, so analogical
        retrieval can notice a distant source by relational
        shape with zero surface overlap. Book rows, request
        assertions and co_observed adjacency are excluded --
        a prior ask is not lived mechanism material, and
        speculation never becomes fact here. Bounded scan;
        systems with <2 relations are not mechanisms."""
        rows = self.db.execute(
            "SELECT a,rel,b,weight,evidence,updated_ts,"
            "verb,arg3,prep,polarity,connective "
            "FROM relations WHERE rel<>'co_observed' "
            "AND evidence NOT LIKE 'conceptnet:%' "
            "AND evidence NOT LIKE 'wordnet:%' "
            "AND evidence NOT LIKE 'co_observed:%' "
            "AND evidence NOT LIKE 'request:%' "
            "AND evidence NOT LIKE 'phrase:%' "
            "ORDER BY updated_ts DESC LIMIT 600").fetchall()
        systems, order = {}, []
        for r in rows:
            if self._evidence_is_out(r["evidence"]):
                continue
            ev = r["evidence"] or ""
            if ev not in systems:
                systems[ev] = []
                order.append(ev)
            systems[ev].append({
                "a": r["a"], "rel": r["rel"], "b": r["b"],
                "evidence": ev[:200], "source": "lived",
                "weight": r["weight"],
                "verb": r["verb"], "arg3": r["arg3"],
                "prep": r["prep"],
                "polarity": r["polarity"],
                "connective": r["connective"]})
        # Merge evidence groups that share an endpoint:
        # givens seeded across several observations in one
        # session ("a lighthouse rotates its beam...";
        # "ships trust it because the beam returns...")
        # are ONE connected system, but grouping by
        # evidence sentence alone left each single-relation
        # seed too thin to ever form a source. Merging is
        # capped (<=8 relations) and generic endpoints do
        # not weld unrelated systems together.
        _generic = {"people", "person", "thing", "time",
                    "way", "part", "place", "day", "work",
                    "life", "world", "home"}
        merged, used = [], set()
        for ev in order:
            if ev in used:
                continue
            group = [ev]
            used.add(ev)
            rels = list(systems[ev])
            ends = {r["a"] for r in rels} | {
                r["b"] for r in rels}
            def _ev_words(evs):
                return {w for e in evs for w in
                        re.findall(r"[a-z][a-z-]{4,}",
                                   e.lower())
                        if w not in _generic}
            grew = True
            while grew and len(rels) < 8:
                grew = False
                for ev2 in order:
                    if ev2 in used:
                        continue
                    ends2 = {r["a"] for r in systems[ev2]} \
                        | {r["b"] for r in systems[ev2]}
                    # shared endpoint, or a distinctive
                    # word both evidence sentences name
                    # (lighthouse in both seeds, though the
                    # extracted endpoints differ)
                    if ((ends & ends2) - _generic
                            or _ev_words(group)
                            & _ev_words([ev2])) and \
                            len(rels) + len(
                                systems[ev2]) <= 8:
                        group.append(ev2)
                        used.add(ev2)
                        rels.extend(systems[ev2])
                        ends |= ends2
                        grew = True
            merged.append((group, rels))
        out = []
        for group, rels in merged:
            if len(rels) < 2:
                continue
            ends = {}
            for r in rels:
                ends[r["a"]] = ends.get(r["a"], 0) + 1
                ends[r["b"]] = ends.get(r["b"], 0) + 1
            # connected via a shared endpoint, or via a
            # distinctive hub word both evidence sentences
            # name (the extracted endpoints may differ
            # while the system is plainly one)
            _hub = set()
            if len(group) > 1:
                _sets = [{w for w in re.findall(
                    r"[a-z][a-z-]{4,}", e.lower())
                    if w not in _generic} for e in group]
                _hub = set.intersection(*_sets) \
                    if _sets else set()
            if not any(v >= 2 for v in ends.values()) \
                    and not _hub:
                continue
            # provenance: the episodes whose text carries
            # these evidence sentences are the memory ids
            # -- an untraceable lived system must not
            # headline downstream (Mahnoor fix 4)
            _ids = []
            for ev in group:
                if not ev.strip():
                    continue
                try:
                    _row = self.db.execute(
                        "SELECT id FROM episodes WHERE "
                        "instr(text, ?) > 0 ORDER BY id "
                        "DESC LIMIT 1",
                        (ev.strip()[:160],)).fetchone()
                    if _row and _row["id"] not in _ids:
                        _ids.append(_row["id"])
                except Exception:
                    pass
            out.append({"evidence": group[0][:200],
                        "relations": rels,
                        "memory_ids": _ids})
            if len(out) >= int(limit):
                break
        return out

    def relation_degrees(self, words):
        """Typed-relation count per word: which spelling of a
        concept the corpus actually wired up (flower carries the
        arrows, flowers is a near-empty plural shell)."""
        words = [w.lower() for w in dict.fromkeys(words) if w]
        if not words:
            return {}
        q = ",".join("?" * len(words))
        out = {w: 0 for w in words}
        for r in self.db.execute(
                f"SELECT a AS w, COUNT(*) c FROM relations "
                f"WHERE a IN ({q}) AND rel<>'co_observed' "
                f"GROUP BY a", words):
            out[r["w"]] += r["c"]
        for r in self.db.execute(
                f"SELECT b AS w, COUNT(*) c FROM relations "
                f"WHERE b IN ({q}) AND rel<>'co_observed' "
                f"GROUP BY b", words):
            out[r["w"]] += r["c"]
        return out

    def category_twins(self, words, forms):
        """Words joined to a task form by isa/kind/similar only.

        Echo detection must not ride on relations_for: its
        per-word touch cap and specificity ranking (isa last)
        dropped drugstore --isa--> shop from the fetch, so a
        kind-of-shop slated as a remote associate and headed a
        live tea-shop answer ("borrow what works for pharmacy
        to move drugstore"). A category link to the task is a
        fact to look up directly, not structure to rank."""
        words = [w.lower() for w in dict.fromkeys(words) if w]
        forms = [f.lower() for f in dict.fromkeys(forms) if f]
        if not words or not forms:
            return set()
        qw = ",".join("?" * len(words))
        qf = ",".join("?" * len(forms))
        rows = self.db.execute(
            "SELECT a, b FROM relations WHERE rel IN "
            "('isa','kind','similar') AND "
            f"((a IN ({qw}) AND b IN ({qf})) OR "
            f"(b IN ({qw}) AND a IN ({qf})))",
            words + forms + words + forms).fetchall()
        form_set = set(forms)
        return {(r["b"] if r["a"] in form_set else r["a"])
                for r in rows} - form_set

    # ---- semantic memory: graded typicality ----------------
    # Categories are not flat sets with a defining feature
    # each member either has or lacks. A member is typical to
    # the degree its features are shared with other members
    # and not shared outside the category (family resemblance
    # / total cue validity, Rosch & Mervis 1975). Semantic
    # control is the separate top-down half: context amplifies
    # a weak but context-fitting association instead of letting
    # the dominant association win by default (controlled
    # semantic cognition, Lambon Ralph et al. 2017). Both are
    # computed from held typed relations only; an item with no
    # held features has unknown typicality, never zero-by-
    # default dressed as a verdict.
    _FEATURE_RELS = ("has", "has-part", "capable", "property",
                     "used-for", "location", "desires", "goal",
                     "requires", "cause", "causes", "prevents")

    def _feature_rows(self, words):
        words = [w.lower() for w in dict.fromkeys(words) if w]
        if not words:
            return {}
        q = ",".join("?" * len(words))
        rels = ",".join("?" * len(self._FEATURE_RELS))
        out = {w: {} for w in words}
        for r in self.db.execute(
                f"SELECT a,rel,b,weight FROM relations WHERE "
                f"rel IN ({rels}) AND a IN ({q})",
                list(self._FEATURE_RELS) + words):
            out[r["a"]][(r["rel"], r["b"])] = max(
                out[r["a"]].get((r["rel"], r["b"]), 0.0),
                r["weight"] or 0.5)
        # a part pointing at the item is a feature of the item
        # (wings part-of bird), read in the item's direction
        for r in self.db.execute(
                f"SELECT a,rel,b,weight FROM relations WHERE "
                f"rel IN ('part','part-of') AND b IN ({q})",
                words):
            out[r["b"]][("has-part", r["a"])] = max(
                out[r["b"]].get(("has-part", r["a"]), 0.0),
                r["weight"] or 0.5)
        return out

    def category_members(self, category):
        cat = (category or "").lower()
        forms = [cat, cat + "s"]
        if cat.endswith("s"):
            forms.append(cat[:-1])
        q = ",".join("?" * len(forms))
        rows = self.db.execute(
            f"SELECT DISTINCT a FROM relations WHERE rel IN "
            f"('isa','kind') AND b IN ({q})", forms).fetchall()
        return sorted({r["a"] for r in rows} - set(forms))

    def typicality(self, item, category, members=None,
                   context=()):
        """Family-resemblance typicality of one item in one
        category, from held features only.

        Score is the mean over the item's features of
        (share of other members holding the feature) x
        (cue validity: members holding it / all holders),
        with context-fitting features amplified by
        semantic control and reported as such. Coverage and
        membership evidence travel with the score so a thin
        record cannot masquerade as a confident grade."""
        item = (item or "").lower()
        category = (category or "").lower()
        if members is None:
            members = self.category_members(category)
        members = [m for m in members if m != item]
        feats = self._feature_rows([item] + members)
        mine = feats.get(item, {})
        ctx = {c.lower() for c in context if c}
        # holders of each of my features, for cue validity
        holder_counts = {}
        if mine:
            ends = sorted({b for _rel, b in mine})
            q = ",".join("?" * len(ends))
            rels = ",".join("?" * len(self._FEATURE_RELS))
            for r in self.db.execute(
                    f"SELECT rel,b,COUNT(DISTINCT a) c FROM "
                    f"relations WHERE rel IN ({rels}) AND "
                    f"b IN ({q}) GROUP BY rel,b",
                    list(self._FEATURE_RELS) + ends):
                holder_counts[(r["rel"], r["b"])] = r["c"]
        member_set = set(members)
        shared, distinctive, total, weight_sum = [], [], 0.0, 0.0
        for (rel, end), w in sorted(mine.items()):
            holders = {m for m in members
                       if (rel, end) in feats.get(m, {})}
            within = (len(holders) / len(members)
                      if members else 0.0)
            all_holders = max(holder_counts.get((rel, end), 0),
                              len(holders) + 1)
            # +1 counts the item itself among the holders
            cue = min(1.0, (len(holders) + 1) / all_holders)
            amplified = end in ctx or rel in ctx
            contrib = within * cue
            total += contrib
            weight_sum += 1.0
            if amplified:
                # semantic control: top-down context raises a
                # weak but fitting feature's contribution to
                # retrieval; it never reweights the grade
                # down for carrying that feature at all
                total += 0.8 * contrib
            entry = {"rel": rel, "feature": end,
                     "shared_with": len(holders),
                     "within_share": round(within, 3),
                     "cue_validity": round(cue, 3),
                     "context_amplified": amplified}
            (shared if holders else distinctive).append(entry)
        shared.sort(key=lambda e: -(e["within_share"]
                                    * e["cue_validity"]))
        # membership evidence: held isa/kind/related to the
        # category, or being a derived member oneself
        forms = [category, category + "s"]
        q = ",".join("?" * len(forms))
        mem_rows = self.db.execute(
            f"SELECT rel FROM relations WHERE a=? AND "
            f"b IN ({q}) AND rel IN ('isa','kind','related',"
            f"'similar')", [item] + forms).fetchall()
        membership = sorted({r["rel"] for r in mem_rows})
        score = (total / weight_sum) if weight_sum else None
        return {"item": item, "category": category,
                "typicality": (round(score, 4)
                               if score is not None else None),
                "feature_count": len(mine),
                "member_count": len(members),
                "membership": membership,
                "shared_features": shared[:6],
                "distinctive_features": distinctive[:6],
                "context_amplified": [e["feature"] for e in
                                      shared + distinctive
                                      if e["context_amplified"]]}

    def compare_typicality(self, category, items, context=()):
        """Compare items' typicality in a category, or abstain.

        A verdict needs, per item, held membership evidence
        and at least two held features, at least four other
        members to resemble, and a real margin. Anything less
        is unknown typicality: the absence of features for one
        item is a gap in this mind's record, not evidence the
        item is atypical."""
        members = self.category_members(category)
        rows = [self.typicality(it, category, members=members,
                                context=context)
                for it in items]
        reasons = []
        if len(members) < 4:
            reasons.append(
                f"only {len(members)} held members of "
                f"{category} to resemble")
        for r in rows:
            if not r["membership"]:
                reasons.append(
                    f"no held link joins {r['item']} to "
                    f"{category}")
            if r["feature_count"] < 2:
                reasons.append(
                    f"{r['item']} carries "
                    f"{r['feature_count']} held feature(s), "
                    f"too few to grade")
        verdict, margin = None, None
        if not reasons and len(rows) >= 2:
            ranked = sorted(rows,
                            key=lambda r: -(r["typicality"]
                                            or 0.0))
            margin = round((ranked[0]["typicality"] or 0.0)
                           - (ranked[1]["typicality"] or 0.0), 4)
            if margin >= 0.05:
                verdict = ranked[0]["item"]
            else:
                reasons.append(
                    f"typicality margin {margin} is too "
                    f"small to call")
        return {"category": (category or "").lower(),
                "items": rows, "verdict": verdict,
                "margin": margin,
                "member_count": len(members),
                "abstain_reasons": reasons}

    def relation_count(self):
        # typed semantic relations only: co_observed rows label
        # adjacency/company-keeping and must not inflate the
        # relation-coverage measure or read as arrows
        return self.db.execute(
            "SELECT COUNT(*) c FROM relations "
            "WHERE rel<>'co_observed'").fetchone()["c"]

    @_locked
    def add_intervention(self, action, outcome, worked=True,
                         deliberate=True, prior=True, tick=None):
        """Directed causal edge from a deliberate act to its
        outcome: action-head --intervention--> outcome-head.

        Co-occurrence only says two words kept company; an
        intervention says "I did X on purpose, before Y, and Y
        followed" -- the one observation that licenses a causal
        arrow. So the edge exists ONLY when the act was
        deliberate and prior to the outcome; anything else is
        correlation wearing causal clothes and returns [].
        A worked intervention starts at weight 2.5 (co-occurrence
        relations start at 1.0) and strengthens on repetition; a
        failed one is stored weak (0.4) and tagged failed, and a
        later failure decays an earlier success -- belief
        revision, not erasure: the superseded strength, its
        evidence and the tick are persisted on the row
        (previous_weight/previous_evidence/weakened_tick plus
        history) in the shape belief_versions reads. A first
        failure has no earlier version and invents none.
        Returns the created/updated [{a, rel, b, weight, ...}]
        with stored weights and any recorded history."""
        if not (deliberate and prior):
            return []
        from meaning import _concepts, _head, FIELD_LEXICON

        def heads(text, cap):
            found = list(dict.fromkeys(_concepts(
                (text or "").lower())))
            head = _head((text or "").lower())
            if head in found:  # head noun first, then the rest
                found.remove(head)
                found.insert(0, head)
            return found[:cap]

        action_heads = heads(action, 3)
        # A second outcome concept is usually time/place context
        # ("customers returned every morning" must not earn
        # samples-->morning); only a conjoined outcome ("sales
        # rose and trust grew") claims two results.
        outcome_heads = heads(
            outcome, 2 if " and " in (outcome or "").lower()
            else 1)
        if not action_heads or not outcome_heads:
            return []
        weight = 2.5 if worked else 0.4
        evidence = ("intervention:deliberate,prior" if worked
                    else "intervention:failed,deliberate,prior")
        created = []
        _tick = self._belief_tick(tick)
        for a in action_heads:
            for b in outcome_heads:
                if a == b or len(created) >= 4:
                    continue
                for w in (a, b):
                    self.add_node(w, FIELD_LEXICON.get(w, "general"))
                _old = self.db.execute(
                    "SELECT weight, evidence, history "
                    "FROM relations WHERE a=? AND "
                    "rel='intervention' AND b=?",
                    (a, b)).fetchone()
                if _old is None:
                    self.db.execute(
                        "INSERT INTO relations"
                        "(a,rel,b,weight,evidence,updated_ts) "
                        "VALUES(?,'intervention',?,?,?,?)",
                        (a, b, weight, evidence, time.time()))
                else:
                    _new_w = (max(0.05, _old["weight"] * 0.6)
                              if not worked else
                              max(_old["weight"], weight) + 0.3)
                    _reason = (
                        "intervention failed after "
                        f"{_old['evidence']}" if not worked
                        else "intervention worked again after "
                        f"{_old['evidence']}")
                    self.db.execute(
                        "UPDATE relations SET weight=?, "
                        "evidence=?, previous_weight=?, "
                        "previous_evidence=?, weakened_tick=?, "
                        "history=?, updated_ts=? WHERE a=? AND "
                        "rel='intervention' AND b=?",
                        (_new_w, evidence, _old["weight"],
                         _old["evidence"], _tick,
                         self._append_history(
                             _old["history"],
                             self._version_entry(
                                 _old["weight"],
                                 _old["evidence"], _tick,
                                 reason=_reason)),
                         time.time(), a, b))
                stored = self.db.execute(
                    "SELECT a, rel, b, weight, evidence, "
                    "previous_weight, previous_evidence, "
                    "weakened_tick, history FROM relations "
                    "WHERE a=? AND rel='intervention' AND b=?",
                    (a, b)).fetchone()
                row = self._row_with_versions(stored)
                row["weight"] = round(row["weight"], 3)
                created.append(row)
        self.db.commit()
        return created

    # ---- procedural + reflection records ----
    @staticmethod
    def _decode_record(row, json_cols):
        out = dict(row)
        for c in json_cols:
            try:
                out[c] = json.loads(out.get(c) or "[]")
            except Exception:
                out[c] = []
        return out

    @_locked
    def save_procedure(self, name, preconditions=None,
                       steps=None, expected_results="",
                       limitations=None, failure_cases=None,
                       validation_method="", support_ids=None,
                       success=0, failure=0, confidence=None,
                       provenance="", words=None):
        """Write/merge a procedure record. Same name+steps
        signature merges: support ids union, success/failure
        counts accumulate, failure cases append -- a procedure
        is refined by outcomes, never silently replaced."""
        name = str(name or "").strip()[:200] or "procedure"
        steps = steps or []
        sig = json.dumps(steps, sort_keys=True,
                         default=str)
        row = None
        for r in self.db.execute(
                "SELECT * FROM procedures WHERE name=?",
                (name,)):
            if json.dumps(json.loads(r["steps"] or "[]"),
                          sort_keys=True,
                          default=str) == sig:
                row = r
                break
        now = time.time()
        word_set = sorted({str(w).lower() for w in
                           (words or []) if w})
        if row is None:
            if confidence is not None:
                conf = max(0.0, min(1.0, float(confidence)))
            elif int(success) + int(failure) > 0:
                conf = ((int(success) + 1.0)
                        / (int(success) + int(failure) + 2.0))
            else:
                conf = 0.5
            cur = self.db.execute(
                "INSERT INTO procedures(ts,updated,name,"
                "preconditions,steps,expected_results,"
                "limitations,failure_cases,validation_method,"
                "support_ids,success_count,failure_count,"
                "confidence,provenance,words) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (now, now, name,
                 json.dumps(preconditions or []),
                 json.dumps(steps),
                 str(expected_results or "")[:600],
                 json.dumps(limitations or []),
                 json.dumps(failure_cases or []),
                 str(validation_method or "")[:300],
                 json.dumps(support_ids or []),
                 int(success), int(failure), conf,
                 str(provenance or "")[:100],
                 json.dumps(word_set)))
            self.db.commit()
            return cur.lastrowid
        support = sorted(set(json.loads(
            row["support_ids"] or "[]")) | set(support_ids or []))
        fails = json.loads(row["failure_cases"] or "[]")
        for f in (failure_cases or []):
            if f not in fails:
                fails.append(f)
        limits = json.loads(row["limitations"] or "[]")
        for f in (limitations or []):
            if f not in limits:
                limits.append(f)
        succ = int(row["success_count"] or 0) + int(success)
        fail = int(row["failure_count"] or 0) + int(failure)
        # confidence tracks the outcome record with a Laplace
        # prior; explicit confidence only seeds a new record
        conf = (succ + 1.0) / (succ + fail + 2.0)
        words_merged = sorted(set(json.loads(
            row["words"] or "[]")) | set(word_set))
        self.db.execute(
            "UPDATE procedures SET updated=?, support_ids=?, "
            "failure_cases=?, limitations=?, success_count=?, "
            "failure_count=?, confidence=?, words=?, "
            "expected_results=CASE WHEN ?<>'' THEN ? "
            "ELSE expected_results END WHERE id=?",
            (now, json.dumps(support), json.dumps(fails[-20:]),
             json.dumps(limits[-20:]), succ, fail, conf,
             json.dumps(words_merged),
             str(expected_results or ""),
             str(expected_results or "")[:600], row["id"]))
        self.db.commit()
        return row["id"]

    @_locked
    def record_procedure_outcome(self, procedure_id, worked,
                                 failure_case=None):
        """Outcome report against a procedure the agent used:
        counts and confidence move, failure case is kept."""
        row = self.db.execute(
            "SELECT * FROM procedures WHERE id=?",
            (procedure_id,)).fetchone()
        if row is None:
            return None
        return self.save_procedure(
            row["name"],
            steps=json.loads(row["steps"] or "[]"),
            failure_cases=([failure_case] if failure_case
                           and not worked else []),
            success=1 if worked else 0,
            failure=0 if worked else 1,
            provenance=row["provenance"] or "feedback")

    def _record_rows(self, table, json_fields, where="",
                     order="ts"):
        """Decoded record rows, cached on a cheap table stamp
        (count + max id + outcome sums). Candidate generation
        consults records per candidate; rescanning and
        JSON-decoding up to 500 rows each time is latency the
        ask path cannot afford at corpus scale."""
        stamp = self.db.execute(
            f"SELECT COUNT(*) c, COALESCE(MAX(id),0) m "
            f"FROM {table}").fetchone()
        key = (table, stamp["c"], stamp["m"])
        if table == "procedures":
            agg = self.db.execute(
                "SELECT COALESCE(SUM(success_count),0) s, "
                "COALESCE(SUM(failure_count),0) f "
                "FROM procedures").fetchone()
            key += (agg["s"], agg["f"])
        cache = getattr(self, "_record_cache", None)
        if cache is None:
            cache = self._record_cache = {}
        if key in cache:
            return cache[key]
        rows = [self._decode_record(r, json_fields)
                for r in self.db.execute(
                    f"SELECT * FROM {table} {where} "
                    f"ORDER BY {order} DESC LIMIT 500")]
        if len(cache) > 8:
            cache.clear()
        cache[key] = rows
        return rows

    def procedures_for(self, words, limit=5):
        """Procedures whose stored words overlap the cue,
        ranked by overlap x confidence. Read by candidate
        generation; a record nobody reads is decoration."""
        want = {str(w).lower() for w in (words or []) if w}
        if not want:
            return []
        out = []
        for rec0 in self._record_rows(
                "procedures",
                ("preconditions", "steps", "limitations",
                 "failure_cases", "support_ids", "words"),
                order="updated"):
            rec = dict(rec0)
            _sup = set(rec.get("support_ids") or [])
            if _sup and _sup <= self.out_episode_ids():
                continue  # OUT: justified only by stale belief
            overlap = len(want & set(rec["words"]))
            if overlap:
                rec["overlap"] = overlap
                rec["rank"] = round(
                    overlap * float(rec["confidence"] or 0.5),
                    4)
                out.append(rec)
        out.sort(key=lambda x: (-x["rank"], -x["overlap"],
                                x["id"]))
        return out[:limit]

    @_locked
    def save_reflection(self, claim_entities=None,
                        claim_relations=None,
                        evidence_ids=None, confidence=0.5,
                        derived_from="", scope_words=None,
                        contradicts_ids=None):
        """Write/merge a reflection: structured claim plus the
        memory ids that support it. Same claim signature
        merges evidence; originals are never touched."""
        entities = sorted({str(w).lower() for w in
                           (claim_entities or []) if w})
        relations = claim_relations or []
        sig = json.dumps([entities, relations],
                         sort_keys=True, default=str)
        row = None
        for r in self.db.execute(
                "SELECT * FROM reflections "
                "ORDER BY id DESC LIMIT 500"):
            other = json.dumps(
                [json.loads(r["claim_entities"] or "[]"),
                 json.loads(r["claim_relations"] or "[]")],
                sort_keys=True, default=str)
            if other == sig:
                row = r
                break
        now = time.time()
        scope = sorted({str(w).lower() for w in
                        (scope_words or entities) if w})
        if row is None:
            cur = self.db.execute(
                "INSERT INTO reflections(ts,claim_entities,"
                "claim_relations,evidence_ids,confidence,"
                "derived_from,scope_words,contradicts_ids) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (now, json.dumps(entities),
                 json.dumps(relations),
                 json.dumps(sorted(set(evidence_ids or []))),
                 max(0.0, min(1.0, float(confidence))),
                 str(derived_from or "")[:100],
                 json.dumps(scope),
                 json.dumps(sorted(set(
                     contradicts_ids or [])))))
            self.db.commit()
            return cur.lastrowid
        evidence = sorted(set(json.loads(
            row["evidence_ids"] or "[]"))
            | set(evidence_ids or []))
        contra = sorted(set(json.loads(
            row["contradicts_ids"] or "[]"))
            | set(contradicts_ids or []))
        conf = max(float(row["confidence"] or 0),
                   max(0.0, min(1.0, float(confidence))))
        if contra:
            conf = min(conf, 0.6)
        self.db.execute(
            "UPDATE reflections SET evidence_ids=?, "
            "confidence=?, contradicts_ids=? WHERE id=?",
            (json.dumps(evidence), conf, json.dumps(contra),
             row["id"]))
        self.db.commit()
        return row["id"]

    def reflections_for(self, words, limit=5):
        want = {str(w).lower() for w in (words or []) if w}
        if not want:
            return []
        out = []
        for rec0 in self._record_rows(
                "reflections",
                ("claim_entities", "claim_relations",
                 "evidence_ids", "scope_words",
                 "contradicts_ids"),
                where="WHERE superseded_by IS NULL"):
            rec = dict(rec0)
            _ev = set(rec.get("evidence_ids") or [])
            if _ev and _ev <= self.out_episode_ids():
                continue  # OUT: derived only from stale belief
            overlap = len(want & set(rec["scope_words"]))
            if overlap:
                rec["overlap"] = overlap
                rec["rank"] = round(
                    overlap * float(rec["confidence"] or 0.5),
                    4)
                out.append(rec)
        out.sort(key=lambda x: (-x["rank"], -x["overlap"],
                                x["id"]))
        return out[:limit]

    def recall_records(self, query, limit=5):
        """Typed-record recall beside episode recall:
        procedures and reflections matching the cue words."""
        import re as _re
        terms = [t for t in _re.findall(
            r"[a-z][a-z-]*", (query or "").lower())
            if len(t) > 2][:12]
        return {"procedures": self.procedures_for(terms, limit),
                "reflections": self.reflections_for(terms,
                                                    limit)}

    # ---- curiosity gaps + agent dispatches ----
    @_locked
    def upsert_gap(self, gap, now=None):
        """Insert/merge a structured knowledge gap. Same
        signature merges (priority keeps the max, support
        unions); a refractory or resolved gap is returned
        deduped and is NOT re-queued -- loop prevention is
        structural, not a prompt instruction."""
        now = float(now if now is not None else time.time())
        sig = str(gap.get("signature") or "")
        if not sig:
            return None
        row = self.db.execute(
            "SELECT * FROM cognitive_gaps WHERE signature=?",
            (sig,)).fetchone()
        if row is None:
            self.db.execute(
                "INSERT INTO cognitive_gaps(signature,"
                "gap_type,entities,unknowns,components,"
                "priority,status,attempts,refractory_until,"
                "support_ids,created,updated) "
                "VALUES(?,?,?,?,?,?,'open',0,0,?,?,?)",
                (sig, gap.get("gap_type"),
                 json.dumps(gap.get("entities") or []),
                 json.dumps(gap.get("unknowns") or []),
                 json.dumps(gap.get("components") or {}),
                 float(gap.get("priority") or 0.0),
                 json.dumps(gap.get("support_ids") or []),
                 now, now))
            self.db.commit()
            out = dict(gap); out["deduped"] = False
            out["status"] = "open"; out["attempts"] = 0
            return out
        support = sorted(set(json.loads(
            row["support_ids"] or "[]"))
            | set(gap.get("support_ids") or []))
        priority = max(float(row["priority"] or 0.0),
                       float(gap.get("priority") or 0.0))
        self.db.execute(
            "UPDATE cognitive_gaps SET priority=?, "
            "support_ids=?, updated=? WHERE signature=?",
            (priority, json.dumps(support), now, sig))
        self.db.commit()
        out = self._gap_row(row)
        out["priority"] = priority
        out["support_ids"] = support
        out["deduped"] = True
        out["refractory"] = bool(
            float(row["refractory_until"] or 0) > now)
        return out

    @staticmethod
    def _gap_row(row):
        out = dict(row)
        for c in ("entities", "unknowns", "components",
                  "support_ids"):
            try:
                out[c] = json.loads(out.get(c) or "[]")
            except Exception:
                out[c] = [] if c != "components" else {}
        return out

    def list_gaps(self, limit=20, now=None,
                  include_refractory=False):
        now = float(now if now is not None else time.time())
        rows = self.db.execute(
            "SELECT * FROM cognitive_gaps WHERE status='open' "
            "ORDER BY priority DESC, created ASC LIMIT ?",
            (int(limit) * 3,)).fetchall()
        out = []
        for r in rows:
            g = self._gap_row(r)
            g["refractory"] = bool(
                float(g.get("refractory_until") or 0) > now)
            if g["refractory"] and not include_refractory:
                continue
            out.append(g)
            if len(out) >= int(limit):
                break
        return out

    @_locked
    def mark_gap(self, signature, status=None,
                 refractory_s=0, attempt=False, now=None):
        now = float(now if now is not None else time.time())
        row = self.db.execute(
            "SELECT * FROM cognitive_gaps WHERE signature=?",
            (signature,)).fetchone()
        if row is None:
            return None
        self.db.execute(
            "UPDATE cognitive_gaps SET status=?, attempts=?, "
            "refractory_until=?, updated=? WHERE signature=?",
            (status or row["status"],
             int(row["attempts"] or 0) + (1 if attempt else 0),
             now + float(refractory_s) if refractory_s
             else float(row["refractory_until"] or 0),
             now, signature))
        self.db.commit()
        return self._gap_row(self.db.execute(
            "SELECT * FROM cognitive_gaps WHERE signature=?",
            (signature,)).fetchone())

    # Dispatch budgets: bounded open work, in budget units.
    DISPATCH_MAX_OPEN = 8
    DISPATCH_MAX_OPEN_UNITS = 20.0

    @_locked
    def create_dispatch(self, payload, now=None):
        """Persist an agent dispatch, or refuse with a reason.
        Refusals: same signature already open (duplicate),
        same signature previously failed/denied/expired past
        attempt cap (repeat unchanged -- hypothesis or
        approach must change, which changes the signature),
        open-work budget exhausted. A consequential dispatch
        without approval is stored awaiting_approval and is
        never executable until approved (section 15)."""
        now = float(now if now is not None else time.time())
        sig = str(payload.get("signature") or "")
        kind = str(payload.get("kind") or "research")
        units = float((payload.get("budget") or {})
                      .get("units") or 1.0)
        prior = self.db.execute(
            "SELECT * FROM dispatches WHERE signature=? "
            "ORDER BY id DESC", (sig,)).fetchall()
        for r in prior:
            if r["status"] in ("open", "awaiting_approval"):
                # another agent's open dispatch is not
                # this caller's to report: refuse without
                # handing over its id (Mahnoor F3)
                _own = payload.get("owner") or {}
                _rkind = r["owner_kind"] \
                    if "owner_kind" in r.keys() else None
                if _rkind == "agent" and not (
                        _own.get("kind") == "owner" or (
                            _own.get("kind") == "agent"
                            and _own.get("id")
                            == r["owner_agent_id"])):
                    return {"refused":
                            "duplicate_open_other_agent",
                            "signature": sig}
                return {"refused": "duplicate_open",
                        "dispatch_id": r["id"],
                        "signature": sig}
        failed = [r for r in prior
                  if r["status"] in ("failed", "denied")]
        if failed:
            return {"refused": "repeat_unchanged",
                    "dispatch_id": failed[0]["id"],
                    "signature": sig,
                    "detail": "same hypothesis/approach "
                              "already failed or was denied; "
                              "change it before re-dispatch"}
        expired = [r for r in prior
                   if r["status"] == "expired"]
        if len(expired) >= 2:
            return {"refused": "attempt_cap",
                    "signature": sig,
                    "detail": "unreported twice; gap stays "
                              "open but is not re-dispatched"}
        agg = self.db.execute(
            "SELECT COUNT(*) c, COALESCE(SUM(budget_units),0)"
            " u FROM dispatches WHERE status IN "
            "('open','awaiting_approval')").fetchone()
        if (agg["c"] >= self.DISPATCH_MAX_OPEN
                or float(agg["u"]) + units
                > self.DISPATCH_MAX_OPEN_UNITS):
            return {"refused": "budget_exhausted",
                    "open_dispatches": agg["c"],
                    "open_units": round(float(agg["u"]), 3),
                    "signature": sig}
        requires = bool(payload.get("requires_approval"))
        approved = bool(payload.get("approved"))
        status = ("awaiting_approval"
                  if requires and not approved else "open")
        # deadline_s=0 is a stated zero window, not a
        # missing value: the falsy-or silently granted a
        # day (Farhan audit §7)
        _window = payload.get("deadline_s")
        deadline = now + float(
            _window if _window is not None else 86400)
        _owner = payload.get("owner") or {}
        cur = self.db.execute(
            "INSERT INTO dispatches(signature,kind,status,"
            "payload,budget_units,requires_approval,approved,"
            "created,deadline,owner_kind,owner_agent_id,"
            "owner_name) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (sig, kind, status, json.dumps(payload), units,
             1 if requires else 0, 1 if approved else 0,
             now, deadline, _owner.get("kind"),
             _owner.get("id"), _owner.get("name")))
        self.db.commit()
        return {"dispatch_id": cur.lastrowid,
                "signature": sig, "status": status,
                "executable": status == "open",
                "deadline": deadline}

    def get_dispatch(self, dispatch_id):
        row = self.db.execute(
            "SELECT * FROM dispatches WHERE id=?",
            (int(dispatch_id),)).fetchone()
        if row is None:
            return None
        out = dict(row)
        for c in ("payload", "outcome"):
            try:
                out[c] = json.loads(out.get(c) or "null")
            except Exception:
                out[c] = None
        out["requires_approval"] = bool(
            out.get("requires_approval"))
        out["approved"] = bool(out.get("approved"))
        if out.get("simulated") is not None:
            out["simulated"] = bool(out["simulated"])
        return out

    def list_dispatches(self, limit=20, status=None):
        if status:
            rows = self.db.execute(
                "SELECT id FROM dispatches WHERE status=? "
                "ORDER BY id DESC LIMIT ?",
                (status, int(limit))).fetchall()
        else:
            rows = self.db.execute(
                "SELECT id FROM dispatches ORDER BY id DESC "
                "LIMIT ?", (int(limit),)).fetchall()
        return [self.get_dispatch(r["id"]) for r in rows]

    @_locked
    def close_dispatch(self, dispatch_id, outcome,
                       status="reported", simulated=False,
                       now=None):
        now = float(now if now is not None else time.time())
        row = self.db.execute(
            "SELECT status FROM dispatches WHERE id=?",
            (int(dispatch_id),)).fetchone()
        if row is None:
            return None
        if row["status"] not in ("open",
                                 "awaiting_approval"):
            return {"refused": "already_closed",
                    "status": row["status"],
                    "dispatch_id": int(dispatch_id)}
        self.db.execute(
            "UPDATE dispatches SET status=?, outcome=?, "
            "simulated=?, reported_at=? WHERE id=?",
            (status, json.dumps(outcome or {}),
             1 if simulated else 0, now, int(dispatch_id)))
        self.db.commit()
        return self.get_dispatch(dispatch_id)

    @_locked
    def approve_dispatch(self, dispatch_id, now=None):
        # approval starts the execution window: a dispatch
        # approved after its creation deadline must not
        # expire on the next sweep before any work could
        # run (Farhan audit §7). The original window is
        # re-applied from approval time.
        now = float(now if now is not None else time.time())
        row = self.db.execute(
            "SELECT status,created,deadline,payload "
            "FROM dispatches WHERE id=?",
            (int(dispatch_id),)).fetchone()
        if row is None or row["status"] != "awaiting_approval":
            return None
        try:
            _window = json.loads(
                row["payload"] or "{}").get("deadline_s")
        except Exception:
            _window = None
        if _window is None:
            _window = float(row["deadline"]) - float(
                row["created"])
        self.db.execute(
            "UPDATE dispatches SET status='open', approved=1,"
            " deadline=? WHERE id=?",
            (now + float(_window), int(dispatch_id)))
        self.db.commit()
        return self.get_dispatch(dispatch_id)

    @_locked
    def expire_dispatches(self, now=None):
        """Open dispatches past deadline expire; their gaps
        return to the queue refractory with attempts+1.
        Never silently assumed done."""
        now = float(now if now is not None else time.time())
        rows = self.db.execute(
            "SELECT id,payload FROM dispatches WHERE "
            "status='open' AND deadline<?", (now,)).fetchall()
        out = []
        for r in rows:
            self.db.execute(
                "UPDATE dispatches SET status='expired' "
                "WHERE id=?", (r["id"],))
            try:
                gap_sig = (json.loads(r["payload"] or "{}")
                           .get("gap_signature"))
            except Exception:
                gap_sig = None
            if gap_sig:
                self.mark_gap(gap_sig, refractory_s=3600,
                              attempt=True, now=now)
            out.append(r["id"])
        self.db.commit()
        return out

    # ---- memory inspection / correction (section 15) ----
    def inspect_memory(self, kind, memory_id):
        kind = str(kind or "").lower()
        table = {"episode": "episodes",
                 "procedure": "procedures",
                 "reflection": "reflections",
                 "dispatch": "dispatches"}.get(kind)
        if table is None:
            return None
        if kind == "dispatch":
            rec = self.get_dispatch(memory_id)
            return ({"kind": kind, **rec} if rec else None)
        row = self.db.execute(
            f"SELECT * FROM {table} WHERE id=?",
            (int(memory_id),)).fetchone()
        if row is None:
            return None
        out = dict(row)
        for c, v in list(out.items()):
            if isinstance(v, str) and v[:1] in "[{":
                try:
                    out[c] = json.loads(v)
                except Exception:
                    pass
        out["kind"] = kind
        # observation vs interpretation stays explicit
        out["record_class"] = (
            "observation" if kind == "episode"
            else "derived")
        return out

    @_locked
    def correct_memory(self, kind, memory_id,
                       claim_entities=None,
                       claim_relations=None, note=""):
        """Correction is a new derived record linked to the
        original, which is preserved byte-identical --
        never a silent overwrite (sections 15/16)."""
        original = self.inspect_memory(kind, memory_id)
        if original is None:
            return None
        entities = claim_entities or (
            original.get("words")
            or original.get("claim_entities") or [])
        cid = self.save_reflection(
            claim_entities=[str(w).lower()
                            for w in entities][:12],
            claim_relations=claim_relations or [
                {"rel": "corrects", "kind": kind,
                 "id": int(memory_id),
                 "note": str(note or "")[:300]}],
            evidence_ids=[int(memory_id)],
            confidence=0.7,
            derived_from="memory_correction",
            scope_words=[str(w).lower()
                         for w in entities][:12],
            contradicts_ids=[int(memory_id)])
        return {"correction_id": cid, "kind": kind,
                "memory_id": int(memory_id),
                "original_preserved": True}

    def directed_edges(self, words, limit=10):
        """Intervention arrows touching any of these words,
        strongest first: what the mind has actually done to
        these concepts, or what doing something did to them."""
        if isinstance(words, str):
            words = words.split()
        words = [w.lower() for w in dict.fromkeys(words or [])
                 if w]
        if not words:
            return []
        q = ",".join("?" * len(words))
        rows = self.db.execute(
            f"SELECT a,rel,b,weight,evidence,previous_weight,"
            f"previous_evidence,weakened_tick,history "
            f"FROM relations "
            f"WHERE rel='intervention' AND (a IN ({q}) OR "
            f"b IN ({q})) ORDER BY weight DESC LIMIT ?",
            words + words + [limit]).fetchall()
        return [self._row_with_versions(r) for r in rows]

    def contradicting_thoughts(self, chain, limit=3):
        """Recent thoughts that argue with this chain, for belief
        revision: a thought sharing a chain concept while
        negating it ("customers do not trust discounts" against
        a trust chain), or carrying the opposite end of an
        opposite relation to a chain word. Returns
        [{text, chain, why}], newest first."""
        if isinstance(chain, str):
            chain = chain.split()
        chain_words = {str(w).lower() for w in (chain or [])
                       if len(str(w)) > 2}
        if not chain_words:
            return []
        import re as _re
        negations = {"not", "no", "never", "without"}
        opposite_of = {}
        q = ",".join("?" * len(chain_words))
        for r in self.db.execute(
                f"SELECT a,b FROM relations WHERE rel='opposite' "
                f"AND (a IN ({q}) OR b IN ({q}))",
                list(chain_words) + list(chain_words)):
            for x, y in ((r["a"], r["b"]), (r["b"], r["a"])):
                if x in chain_words:
                    opposite_of.setdefault(y, x)
        out, seen = [], set()
        # Parsed recent-300 cache, keyed on the newest thought
        # id (thoughts are append-only here): a tick asked this
        # once per repeated candidate plus once for belief
        # revision, re-parsing 300 JSON chains and re-tokenising
        # 300 texts every time. Same window, same verdicts; a
        # newly saved thought moves the key and rebuilds.
        _top = self.db.execute(
            "SELECT MAX(id) m FROM thoughts").fetchone()
        _ver = _top["m"] if _top else None
        _cache = getattr(self, "_contra_cache", None)
        if _cache and _cache[0] == _ver:
            _recent = _cache[1]
        else:
            _recent = []
            for r in self.db.execute(
                    "SELECT text, chain, score FROM thoughts "
                    "ORDER BY id DESC LIMIT 300"):
                _text = r["text"] or ""
                _recent.append((
                    _text,
                    " ".join(_text.lower().split()),
                    [str(w).lower() for w in
                     json.loads(r["chain"] or "[]")],
                    _re.findall(r"[a-z][a-z-]*",
                                _text.lower()),
                    float(r["score"] or 0)))
            self._contra_cache = (_ver, _recent)
        for text, norm, t_chain, toks, _score in _recent:
            if norm in seen or text.startswith("Two beliefs compete"):
                continue
            shared = chain_words & (set(t_chain) | set(toks))
            why = None
            neg_at = [i for i, t in enumerate(toks)
                      if t in negations]
            if shared and neg_at:
                # explicit negation OF a shared concept only:
                # "not/no/never/without <shared>", "<shared> does
                # not", "not ... <shared>" within 2 tokens. A stray
                # "not neutral / does not follow" in a thought is
                # prose, not a contradicting belief.
                hit_word = None
                for i in neg_at:
                    # negation before the concept, or "<shared>
                    # does/is not" -- "care, not pressure" negates
                    # pressure, not care
                    after = toks[i + 1:i + 3]
                    w = next((t for t in after if t in shared), None)
                    if not w and i >= 2 and toks[i - 1] in (
                            "does", "do", "is", "are", "did"):
                        w = next((t for t in toks[max(0, i - 3):i - 1]
                                  if t in shared), None)
                    if w:
                        hit_word = w
                        break
                if hit_word:
                    why = (f"negates shared concept '{hit_word}'")
            if why is None and opposite_of:
                hit = next((w for w in t_chain + toks
                            if w in opposite_of), None)
                if hit:
                    why = (f"carries '{hit}', opposite of "
                           f"'{opposite_of[hit]}' in the chain")
            if why:
                seen.add(norm)
                out.append({"text": text,
                            "chain": list(t_chain),
                            "why": why, "score": _score})
                if len(out) >= limit:
                    break
        return out

    @_locked
    @_locked
    def save_fact(self, source, text, subject="", rel="", obj="",
                  goal="", constraints="", mechanism="",
                  emotion=None, words=None, strength=1.0):
        """Store one whole fact; identical statements reinforce."""
        text = (text or "").strip()[:600]
        if not text:
            return None
        row = self.db.execute(
            "SELECT id FROM facts WHERE text=? AND source=?",
            (text, source)).fetchone()
        if row:
            self.db.execute(
                "UPDATE facts SET strength=strength+0.2, ts=? "
                "WHERE id=?", (time.time(), row["id"]))
            self.db.commit()
            self._facts_cache = None
            return row["id"]
        cur = self.db.execute(
            "INSERT INTO facts(ts,source,text,subject,rel,object,"
            "goal,constraints,mechanism,emotion,words,strength) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (time.time(), source, text, subject, rel, obj, goal,
             constraints, mechanism, emotion,
             json.dumps(words or []), strength))
        self.db.commit()
        self._facts_cache = None
        return cur.lastrowid

    @_locked
    def demote_function_words(self):
        """Migration: existing function-word nodes (hai, than...)
        are grammar pollution. Low-visit general/world/name/chunk
        ones are deleted with their edges/relations; any other
        (corpus/strong-field) ones demote to junk so they never
        slate/focus/chain again. Seed/coined nodes and episodes
        are never touched. Idempotent, runs on startup."""
        from predict import STOP
        from seed import SEED
        deleted = 0
        # one batch lookup, not a query per stopword: this runs
        # on startup and inside every dream tick
        _words = [w for w in STOP if w not in SEED]
        _q = ",".join("?" * len(_words))
        _rows = {r["name"]: r for r in self.db.execute(
            f"SELECT name, field, visits FROM nodes "
            f"WHERE name IN ({_q})", _words)} if _words else {}
        for w in _words:
            row = _rows.get(w)
            if not row or row["field"] == "coined":
                continue
            if row["field"] in ("general", "world", "name",
                                "chunk") \
                    and (row["visits"] or 0) <= 5:
                self.db.execute(
                    "DELETE FROM edges WHERE a=? OR b=?", (w, w))
                self.db.execute(
                    "DELETE FROM relations WHERE a=? OR b=?",
                    (w, w))
                cur = self.db.execute(
                    "DELETE FROM nodes WHERE name=?", (w,))
                deleted += cur.rowcount
            elif row["field"] != "junk":
                self.db.execute(
                    "UPDATE nodes SET field='junk' WHERE name=?",
                    (w,))
        self.db.commit()
        return deleted

    @_locked
    def demote_rare_name_nodes(self, seed_fields=None):
        """Migration/dream demotion for polluted rare/name nodes.

        Live own thoughts headlined sensed labels (watthana/
        amphoe/sai, pallette/costello/helene, harlan/kenneth):
        non-everyday words, barely lived, low degree, yet
        visits/support inflated by repeatedly thinking with
        them -- circular familiarity masquerading as grounding.
        Such nodes demote to the junk field (never thought
        material, slate or graph window again) and their
        visits/support decay to what lived evidence earns, so
        familiarity bonuses stop resurrecting them. Episodes
        and edges stay: memory is demoted, not erased, and a
        word later lived three times or socially lived is
        exempt from then on. Seed, everyday-lexicon and
        socially lived (people table) names are never demoted;
        common hubs (degree >=24) and words lived >=3 times
        are real material. Idempotent: a decayed node no
        longer meets the pollution line. Returns nodes demoted
        or decayed."""
        from meaning import (FIELD_LEXICON, NON_CONCEPT,
                             SEED_WORDS, base_forms,
                             book_lexicon)
        from pos_lexicon import NON_NOUN, PROPER_ONLY
        # lexicon union built once (is_lexicon_word rebuilds
        # it per call; candidates here can number thousands)
        known = (set(FIELD_LEXICON) | SEED_WORDS | NON_CONCEPT
                 | NON_NOUN | PROPER_ONLY | book_lexicon())
        def _known(w):
            variants = {w, w + "s"} | set(base_forms(w))
            return bool(variants & known)
        protected = set(FIELD_LEXICON) | set(SEED_WORDS) \
            | set(seed_fields or {})
        try:
            for r in self.db.execute("SELECT name FROM people"):
                protected.update(
                    re.findall(r"[a-z]+",
                               str(r["name"] or "").lower()))
        except Exception:
            pass
        changed = 0
        # Prefilter on the pollution signal so corpus scale
        # (71k mostly-unvisited book nodes) costs one indexed
        # scan of visited/inflated rows, not a degree count
        # for every leaf in the book. Honest per-call budget:
        # the most-inflated 600 candidates first (each may pay
        # a degree count); a larger backlog converges over the
        # next dreams instead of stalling one tick/startup.
        rows = self.db.execute(
            "SELECT name, field, visits, support, lived_support,"
            " source FROM nodes WHERE lived_support<=2 AND"
            " (visits>=2 OR support>lived_support+2)"
            " ORDER BY visits DESC, support DESC"
            " LIMIT 600").fetchall()
        for r in rows:
            w = r["name"]
            if w in protected or " " in w:
                continue
            lived = r["lived_support"] or 0
            visits = r["visits"] or 0
            support = r["support"] or 0
            unknown = not _known(w)
            # name evidence beyond mere rarity, mirroring
            # generation: unknown word, rare book leaf, or
            # support inflated past lived+book allowance; a
            # known concept lived once (kelp) is not demoted
            # for being thought about a few times, but heavy
            # circular visiting (>=10) demotes any rare label
            polluted = (support >= lived + 4 or visits >= 10
                        or (visits >= 3 and (
                            unknown or r["source"] in
                            ("conceptnet", "wordnet")))
                        or (unknown and visits >= 2))
            if not polluted:
                continue
            degree = self.db.execute(
                "SELECT COUNT(*) FROM edges WHERE a=?",
                (w,)).fetchone()[0]
            if degree >= 24:
                continue
            # decay to earned levels: visits no more than the
            # episodes actually lived, support no more than
            # lived plus the two-source book allowance
            new_visits = min(visits, lived)
            new_support = min(
                support,
                lived + (2 if r["source"] in
                         ("conceptnet", "wordnet") else 1))
            if r["field"] == "junk" and new_visits == visits \
                    and new_support == support:
                continue
            self.db.execute(
                "UPDATE nodes SET field='junk', visits=?,"
                " support=?, novelty=MIN(novelty,0.25)"
                " WHERE name=?",
                (new_visits, new_support, w))
            changed += 1
        self.db.commit()
        return changed

    def facts_all(self, limit=400):
        """Top facts, cached until a fact write: build_evidence
        loaded and JSON-parsed 400 facts on every task while
        facts change only on observe/feedback, which invalidate
        via save_fact/adjust_fact. Copies out, cache stays clean."""
        cache = getattr(self, "_facts_cache", None)
        if cache and cache[0] >= limit:
            return [{**r, "words": list(r["words"])}
                    for r in cache[1][:limit]]
        rows = self.db.execute(
            "SELECT * FROM facts ORDER BY strength DESC, ts DESC "
            "LIMIT ?", (limit,)).fetchall()
        out = [{**dict(r), "words": json.loads(r["words"] or "[]")}
               for r in rows]
        self._facts_cache = (limit, out)
        return [{**r, "words": list(r["words"])} for r in out]

    @_locked
    def adjust_fact(self, fact_id, delta):
        self.db.execute(
            "UPDATE facts SET strength=MAX(0.05,strength+?) "
            "WHERE id=?", (delta, fact_id))
        self.db.commit()
        self._facts_cache = None

    def analogy_relations(self, rel, exclude, limit=8):
        """Same relation shape, other subjects: cross-domain cases.

        Deterministic spread (hash of subject) instead of pure
        weight order, which returned the same hub rows for every
        task. Book rows only here; lived facts come from facts."""
        # book rows are static between corpus ingests, but the
        # rel scan over ~159k relations ran up to 3x per task
        # (no rel index); cache the 400-row pool per relation
        # for 10 minutes, exclude/spread still per call
        cache = getattr(self, "_analogy_cache", None)
        if cache is None:
            cache = {}
            self._analogy_cache = cache
        hit = cache.get(rel)
        if hit and time.time() - hit[0] < 600:
            rows = hit[1]
        else:
            rows = [self._row_with_versions(r)
                    for r in self.db.execute(
                "SELECT a,rel,b,weight,evidence,"
                "previous_weight,previous_evidence,"
                "weakened_tick,history FROM relations "
                "WHERE rel=? AND (evidence LIKE 'conceptnet:%' OR "
                "evidence LIKE 'wordnet:%') ORDER BY weight DESC "
                "LIMIT 400", (rel,)).fetchall()]
            cache[rel] = (time.time(), rows)
        ex = set(exclude or [])
        out = self._copy_rows(
            [r for r in rows
             if r["a"] not in ex and r["b"] not in ex
               and len(r["a"]) > 3 and len(r["b"]) > 3])
        out.sort(key=lambda r: (hash((rel, r["a"])) % 997,
                                -r["weight"]))
        # spread subjects
        seen, spread = set(), []
        for r in out:
            if r["a"] in seen:
                continue
            seen.add(r["a"]); spread.append(r)
            if len(spread) >= limit:
                break
        return spread

    @_locked
    def save_provenance(self, agent, task, candidate, words, links,
                        rels, confidence=None, features=None,
                        agent_id=None):
        if agent_id is None and agent:
            # Bind by id even when the caller only named the
            # agent -- but only when that name is unambiguous.
            # Duplicate names resolve to no id (fail closed:
            # owner-only citation) rather than guessing which
            # same-named agent earned the row.
            try:
                rows = self.db.execute(
                    "SELECT id FROM agents WHERE name=?",
                    (agent,)).fetchall()
                if len(rows) == 1:
                    agent_id = rows[0][0]
            except Exception:
                agent_id = None
        cur = self.db.execute(
            "INSERT INTO provenance(ts,agent,task,candidate,words,links,"
            "relations,confidence,features,agent_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (time.time(), agent, task, candidate, json.dumps(words),
             json.dumps(links), json.dumps(rels), confidence,
             json.dumps(features) if features is not None
             else None, agent_id))
        self.db.commit()
        return cur.lastrowid

    @_locked
    def update_provenance_confidence(self, pid, confidence,
                                     features=None):
        """Final confidence/features once status is known: the
        row is saved before synthesis decides done/hypothesis/
        abstention, and feedback must score the final number."""
        if features is None:
            self.db.execute(
                "UPDATE provenance SET confidence=? WHERE id=?",
                (confidence, pid))
        else:
            self.db.execute(
                "UPDATE provenance SET confidence=?, features=? "
                "WHERE id=?",
                (confidence, json.dumps(features), pid))
        self.db.commit()

    @_locked
    def save_feedback_record(self, agent, thought, worked,
                             provenance_id, confidence, features,
                             result=""):
        cur = self.db.execute(
            "INSERT INTO feedback_records(ts,agent,thought,worked,"
            "provenance_id,confidence,features,result) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (time.time(), agent, thought, 1 if worked else 0,
             provenance_id, confidence,
             json.dumps(features) if features is not None
             else None, result))
        self.db.commit()
        return cur.lastrowid

    def feedback_records(self, limit=200):
        rows = self.db.execute(
            "SELECT * FROM feedback_records ORDER BY id DESC "
            "LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["worked"] = bool(d["worked"])
            d["features"] = json.loads(d["features"] or "null")
            out.append(d)
        return out

    # ---- Phase 2 world-model persistence (Stages 9-15) ----
    # Additive tables only. The simulated flag lives INSIDE
    # the stored record (and as a column), so a simulated
    # trace/hypothesis/prediction can never be restored as a
    # fact after snapshot/journal recovery.
    @_locked
    def save_world_model(self, model, now=None):
        now = float(now if now is not None else time.time())
        self.db.execute(
            "INSERT INTO world_models(model_id, objective, "
            "record, simulated, created, updated) "
            "VALUES(?,?,?,?,?,?) ON CONFLICT(model_id) "
            "DO UPDATE SET record=excluded.record, "
            "updated=excluded.updated",
            (model.get("model_id"),
             str(model.get("objective") or "")[:300],
             json.dumps(model, default=str),
             1 if model.get("simulated") else 0, now, now))
        self.db.commit()
        return model.get("model_id")

    def get_world_model(self, model_id):
        row = self.db.execute(
            "SELECT record FROM world_models WHERE model_id=?",
            (str(model_id),)).fetchone()
        if row is None:
            return None
        return json.loads(row["record"] or "null")

    @_locked
    def save_sim_trace(self, sim, now=None):
        now = float(now if now is not None else time.time())
        cur = self.db.execute(
            "INSERT INTO sim_traces(model_id, scenario, "
            "record, simulated, created) VALUES(?,?,?,?,1)",
            (sim.get("model_id"), sim.get("scenario"),
             json.dumps(sim, default=str), now))
        self.db.commit()
        return cur.lastrowid

    def list_sim_traces(self, model_id=None, limit=20):
        if model_id:
            rows = self.db.execute(
                "SELECT id, model_id, scenario, record, "
                "simulated, created FROM sim_traces "
                "WHERE model_id=? ORDER BY id DESC LIMIT ?",
                (str(model_id), int(limit))).fetchall()
        else:
            rows = self.db.execute(
                "SELECT id, model_id, scenario, record, "
                "simulated, created FROM sim_traces "
                "ORDER BY id DESC LIMIT ?",
                (int(limit),)).fetchall()
        out = []
        for r in rows:
            rec = json.loads(r["record"] or "{}")
            rec["trace_id"] = r["id"]
            rec["simulated"] = bool(r["simulated"])
            out.append(rec)
        return out

    @_locked
    def save_hypotheses(self, hypotheses, now=None):
        now = float(now if now is not None else time.time())
        ids = []
        for h in hypotheses or []:
            self.db.execute(
                "INSERT INTO hypotheses(hypothesis_id, grp, "
                "record, confidence, status, simulated, "
                "created, updated) VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(hypothesis_id) DO UPDATE SET "
                "record=excluded.record, "
                "confidence=excluded.confidence, "
                "status=excluded.status, "
                "updated=excluded.updated",
                (h.get("hypothesis_id"), h.get("group"),
                 json.dumps(h, default=str),
                 float(h.get("confidence") or 0.5),
                 h.get("status") or "open",
                 1 if h.get("simulated") else 0, now, now))
            ids.append(h.get("hypothesis_id"))
        self.db.commit()
        return ids

    def list_hypotheses(self, status=None, limit=50):
        if status:
            rows = self.db.execute(
                "SELECT record FROM hypotheses WHERE status=? "
                "ORDER BY updated DESC LIMIT ?",
                (status, int(limit))).fetchall()
        else:
            rows = self.db.execute(
                "SELECT record FROM hypotheses "
                "ORDER BY updated DESC LIMIT ?",
                (int(limit),)).fetchall()
        return [json.loads(r["record"] or "{}")
                for r in rows]

    @_locked
    def save_model_prediction(self, prediction, now=None):
        now = float(now if now is not None else time.time())
        rec = dict(prediction)
        rec.setdefault("created_ts", now)
        self.db.execute(
            "INSERT INTO model_predictions(prediction_id, "
            "model_id, record, confidence, status, "
            "simulated, created, updated) "
            "VALUES(?,?,?,?,?,?,?,?) "
            "ON CONFLICT(prediction_id) DO UPDATE SET "
            "record=excluded.record, "
            "status=excluded.status, "
            "updated=excluded.updated",
            (rec.get("prediction_id"), rec.get("model_id"),
             json.dumps(rec, default=str),
             float(rec.get("confidence") or 0.5),
             rec.get("status") or "open",
             1 if rec.get("simulated") else 0, now, now))
        self.db.commit()
        return rec.get("prediction_id")

    def list_model_predictions(self, status=None, limit=100):
        if status:
            rows = self.db.execute(
                "SELECT record FROM model_predictions "
                "WHERE status=? ORDER BY updated DESC "
                "LIMIT ?", (status, int(limit))).fetchall()
        else:
            rows = self.db.execute(
                "SELECT record FROM model_predictions "
                "ORDER BY updated DESC LIMIT ?",
                (int(limit),)).fetchall()
        return [json.loads(r["record"] or "{}")
                for r in rows]

    @_locked
    def save_problem_workspace(self, workspace, now=None):
        now = float(now if now is not None else time.time())
        wid = workspace.get("workspace_id")
        if not wid:
            return None
        self.db.execute(
            "INSERT INTO problem_workspaces(workspace_id, "
            "objective, record, created, updated) "
            "VALUES(?,?,?,?,?) ON CONFLICT(workspace_id) "
            "DO UPDATE SET record=excluded.record, "
            "updated=excluded.updated",
            (wid, str(workspace.get("objective")
                      or "")[:300],
             json.dumps(workspace, default=str), now, now))
        self.db.commit()
        return wid

    def get_problem_workspace(self, workspace_id):
        row = self.db.execute(
            "SELECT record FROM problem_workspaces "
            "WHERE workspace_id=?",
            (str(workspace_id),)).fetchone()
        if row is None:
            return None
        return json.loads(row["record"] or "null")

    def latest_problem_workspace(self):
        row = self.db.execute(
            "SELECT record FROM problem_workspaces "
            "ORDER BY updated DESC LIMIT 1").fetchone()
        if row is None:
            return None
        return json.loads(row["record"] or "null")

    def route_reliability(self, route, limit=1000):
        """Per-route empirical reliability from judged
        report-back outcomes only (feedback_records whose
        features name the route): Beta(2,2) prior updated
        by judged successes/failures, posterior mean with
        n. Counting, not a fitted model. Confidence caps
        follow the judged record, pre-registered: n<10
        caps at 0.50 (no route outclaims a thin record),
        10<=n<30 caps at the posterior mean, n>=30 caps
        at the upper bound of the 80% credible interval
        (normal approximation to the Beta posterior,
        labelled as such). Small n is labelled, never
        silently precise."""
        import math as _math
        worked = n = 0
        for r in self.feedback_records(limit):
            feats = r.get("features") or {}
            if isinstance(feats, dict) and \
                    feats.get("route") == route:
                n += 1
                worked += 1 if r.get("worked") else 0
        alpha, beta = 2.0 + worked, 2.0 + (n - worked)
        mean = alpha / (alpha + beta)
        var = (alpha * beta) / (
            (alpha + beta) ** 2 * (alpha + beta + 1))
        half = 1.2816 * _math.sqrt(var)
        ci80 = [round(max(0.0, mean - half), 3),
                round(min(1.0, mean + half), 3)]
        if n < 10:
            cap = 0.50
        elif n < 30:
            cap = mean
        else:
            cap = ci80[1]
        return {"route": route, "n": n, "worked": worked,
                "alpha": alpha, "beta": beta,
                "beta_mean": round(mean, 3),
                "posterior_mean": round(mean, 3),
                "ci80": ci80, "cap": round(cap, 3),
                "calibrated": n >= 20}

    def calibration_summary(self, limit=500):
        """Worked-against-prediction calibration from feedback
        records that carried a confidence: Brier score and
        mean confidence vs worked rate. Honest empty shape
        when no scored feedback exists yet."""
        rows = [r for r in self.feedback_records(limit)
                if r.get("confidence") is not None]
        if not rows:
            return {"n": 0, "brier": None,
                    "mean_confidence": None,
                    "worked_rate": None}
        n = len(rows)
        return {
            "n": n,
            "brier": round(sum(
                (r["confidence"] - (1.0 if r["worked"]
                                     else 0.0)) ** 2
                for r in rows) / n, 4),
            "mean_confidence": round(sum(
                r["confidence"] for r in rows) / n, 4),
            "worked_rate": round(sum(
                1.0 if r["worked"] else 0.0
                for r in rows) / n, 4)}

    def get_provenance(self, pid=None, agent=None):
        if pid:
            r = self.db.execute("SELECT * FROM provenance WHERE id=?",
                                (pid,)).fetchone()
        elif agent:
            # Name fallback is id-bound (Mahnoor F3): a
            # name shared by two agents resolves to no
            # row at all, so feedback from the second
            # same-named agent cannot resurrect the
            # first agent's provenance by name alone.
            ids = [row[0] for row in self.db.execute(
                "SELECT id FROM agents WHERE name=?",
                (agent,)).fetchall()]
            if len(ids) != 1:
                return None
            r = self.db.execute(
                "SELECT * FROM provenance WHERE agent_id=? "
                "OR (agent_id IS NULL AND agent=?) "
                "ORDER BY id DESC LIMIT 1",
                (ids[0], agent)).fetchone()
        else:
            r = self.db.execute(
                "SELECT * FROM provenance ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not r:
            return None
        d = dict(r)
        for k in ("words", "links", "relations"):
            d[k] = json.loads(d[k] or "[]")
        d["features"] = json.loads(d.get("features") or "null")
        return d

    @_locked
    def adjust_link(self, a, b, delta, evidence=None, tick=None,
                    reason=None):
        """Real learning: strengthen/weaken one link by exactly
        delta (the old upsert applied a negative delta twice),
        floor at 0.01. A deliberate revision of an existing
        link persists the version it superseded --
        previous_weight, the evidence/reason that moved it,
        weakened_tick, and a capped history list -- in the
        shape deep_mind.belief_versions reads, on both stored
        directions. A brand-new link has no earlier version
        and invents none. Routine co-activation (link()) is
        not a revision and records no history. Returns the
        a->b row with its versions, or None for a no-op."""
        a, b = str(a).strip().lower(), str(b).strip().lower()
        if not a or not b or a == b or not delta:
            return None
        _tick = self._belief_tick(tick)
        _ev = str(evidence)[:240] if evidence else None
        result = None
        for x, y in ((a, b), (b, a)):
            old = self.db.execute(
                "SELECT weight, history FROM edges "
                "WHERE a=? AND b=?", (x, y)).fetchone()
            if old is None:
                new_w = max(0.01, delta) if delta > 0 else 0.01
                self.db.execute(
                    "INSERT INTO edges(a,b,weight,updated_ts) "
                    "VALUES(?,?,?,?)",
                    (x, y, new_w, time.time()))
                row = {"a": x, "b": y, "weight": new_w}
            else:
                new_w = max(0.01, old["weight"] + delta)
                if new_w == old["weight"]:
                    row = {"a": x, "b": y, "weight": new_w}
                else:
                    entry = self._version_entry(
                        old["weight"], _ev, _tick,
                        reason=reason or (
                            "link weakened by deliberate "
                            "adjustment" if delta < 0 else
                            "link strengthened by deliberate "
                            "adjustment"))
                    self.db.execute(
                        "UPDATE edges SET weight=?, faded=0, "
                        "previous_weight=?, "
                        "previous_evidence=?, weakened_tick=?, "
                        "history=?, updated_ts=? "
                        "WHERE a=? AND b=?",
                        (new_w, old["weight"], _ev, _tick,
                         self._append_history(
                             old["history"], entry),
                         time.time(), x, y))
                    row = {"a": x, "b": y, "weight": new_w,
                           "previous_weight": old["weight"],
                           "weakened_tick": _tick}
                    if _ev:
                        row["previous_evidence"] = _ev
                    row["history"] = json.loads(
                        self._append_history(
                            old["history"], entry))
            if result is None:
                result = row
        self.db.commit()
        return result

    @_locked
    def adjust_relation(self, a, rel, b, delta, evidence=None,
                        tick=None, reason=None):
        """Strengthen/weaken one typed arrow by delta, floor
        0.05, persisting the superseded version: previous
        strength, the evidence that held it (the row's own
        evidence column, which an adjustment does not rewrite),
        weakened_tick and capped history -- belief_versions'
        shape. The adjustment's own evidence/reason rides in
        the history entry. Returns the updated row or None."""
        old = self.db.execute(
            "SELECT weight, evidence, history FROM relations "
            "WHERE a=? AND rel=? AND b=?",
            (a, rel, b)).fetchone()
        if old is None or not delta:
            return None
        new_w = max(0.05, old["weight"] + delta)
        if new_w == old["weight"]:
            return {"a": a, "rel": rel, "b": b,
                    "weight": new_w, "evidence": old["evidence"]}
        _tick = self._belief_tick(tick)
        entry = self._version_entry(
            old["weight"], old["evidence"], _tick,
            reason=reason or evidence or (
                "relation weakened by deliberate adjustment"
                if delta < 0 else
                "relation strengthened by deliberate "
                "adjustment"))
        hist = self._append_history(old["history"], entry)
        self.db.execute(
            "UPDATE relations SET weight=?, previous_weight=?, "
            "previous_evidence=?, weakened_tick=?, history=?, "
            "updated_ts=? WHERE a=? AND rel=? AND b=?",
            (new_w, old["weight"], old["evidence"], _tick,
             hist, time.time(), a, rel, b))
        self.db.commit()
        return {"a": a, "rel": rel, "b": b, "weight": new_w,
                "evidence": old["evidence"],
                "previous_weight": old["weight"],
                "previous_evidence": old["evidence"],
                "weakened_tick": _tick,
                "history": json.loads(hist)}
