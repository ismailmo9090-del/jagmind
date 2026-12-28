"""Permanent memory on Supabase.

Render's filesystem is temporary: every redeploy wipes jagmind.db and
the mind forgets everything it learned. This module keeps lived
memory in Supabase Postgres (mind_snapshot: id, data, updated_at):
  - id=1: full snapshot of the SQLite memory, corpus stripped
    (book knowledge ships with the code and is re-ingested on boot)
  - id=2: a small journal of what was lived since that snapshot --
    new thoughts/episodes, the state rows (tick count, mood),
    and lived graph/fact/provenance learning stamped after the
    base snapshot (nodes/edges/relations by updated_ts, facts/
    provenance/feedback/procedures/reflections by ts) -- uploaded
    soon after thought emission, so a redeploy rewinds seconds
    of life, not the whole autosave interval. The journal folds
    into a fresh full snapshot when it grows or ages (15 min).
Restore never rewinds: a local DB or journal that is ahead of the
snapshot wins, tick count is floored at the newest evidence, and a
snapshot is only replaced by a local memory at least as lived --
during deploys two instances can run at once, and the staler one
must not erase what the other lived. Uploads are serialised and
coalesced; a failed upload does not start the throttle clock.
Uses only the standard library (urllib) against Supabase REST.
Env: SUPABASE_URL, SUPABASE_SERVICE_KEY (service role, server-only).
"""
import base64, hashlib, json, os, sqlite3, threading, time
import urllib.request, zlib

URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
ENABLED = bool(URL and KEY)

_lock = threading.Lock()          # serialises every upload
_dirty = {}                       # db_path -> strongest pending mode
_worker_running = False
_last_base_save = 0.0             # last SUCCESSFUL full snapshot
_last_delta_save = 0.0            # last successful journal upload
_last_fail = 0.0
_last_payload_kb = 0
_base_marker = None               # marker the id=1 snapshot holds
_base_ts = None                   # when that snapshot was taken
_base_remote = False              # id=1 row known to exist remote
_uploaded_sig = None              # signature last safely remote
_remote_floor = None              # marker we must not overwrite
_known_stamp = {}                 # row id -> updated_at we last saw
_last_full_guard = 0.0
_tmp_seq = 0

def _req(method, path, body=None):
    req = urllib.request.Request(
        URL + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"apikey": KEY, "Authorization": f"Bearer {KEY}",
                 "Content-Type": "application/json",
                 "Prefer": "resolution=merge-duplicates"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read()
        return json.loads(raw) if raw else None

def _decode(data):
    raw = base64.b64decode(data)
    try:
        return zlib.decompress(raw)
    except Exception:
        return raw

def _encode(raw):
    # level 3: at corpus scale level 6 burns free-tier CPU
    return base64.b64encode(zlib.compress(raw, 3)).decode()

# ---- lived marker: how much life a DB holds, in comparable terms --
def _marker(path):
    """(lived rows, tick, max thought id, max episode id) or None
    if the file is not a readable mind DB. Tick is floored at the
    newest open question, so it never reads below lived evidence."""
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True,
                             timeout=10)
        try:
            def one(sql):
                try:
                    return db.execute(sql).fetchone()[0] or 0
                except Exception:
                    return 0
            thoughts = one("SELECT COUNT(*) FROM thoughts")
            episodes = one("SELECT COUNT(*) FROM episodes")
            max_t = one("SELECT MAX(id) FROM thoughts")
            max_e = one("SELECT MAX(id) FROM episodes")
            tick = 0
            try:
                rows = dict(db.execute(
                    "SELECT key, value FROM state WHERE key IN "
                    "('tick_count','open_questions')"))
                tick = int(json.loads(rows.get("tick_count") or 0))
                for q in json.loads(rows.get("open_questions")
                                    or "[]"):
                    if isinstance(q, dict):
                        tick = max(tick,
                                   int(q.get("opened_tick") or 0))
            except Exception:
                pass
            if thoughts == 0 and episodes == 0 and tick == 0:
                # distinguish an empty-but-valid DB from junk:
                # junk has no thoughts table at all
                if not db.execute(
                        "SELECT 1 FROM sqlite_master WHERE "
                        "type='table' AND name='thoughts'"
                        ).fetchone():
                    return None
            return (thoughts + episodes, tick, max_t, max_e)
        finally:
            db.close()
    except Exception:
        return None

def _ahead(a, b):
    """True if marker a holds strictly more life than b: more
    lived rows, or the same rows at a later tick."""
    if a is None:
        return False
    if b is None:
        return True
    return a[0] > b[0] or (a[0] == b[0] and a[1] > b[1])

def _signature(path):
    """Cheap change detector for the watcher: lived marker plus a
    hash of the state rows that move without a new thought (mood,
    surprise level). Corpus bookkeeping rows are excluded."""
    marker = _marker(path)
    if marker is None:
        return None
    digest = ""
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True,
                             timeout=10)
        try:
            rows = db.execute(
                "SELECT key, value FROM state WHERE key NOT LIKE "
                "'corpus%' AND key NOT IN ('awake_since',"
                "'field_propagation_done') ORDER BY key").fetchall()
            digest = hashlib.sha1(
                repr(rows).encode()).hexdigest()[:12]
        finally:
            db.close()
    except Exception:
        pass
    return marker + (digest,)

def _lived_counts(path):
    marker = _marker(path)
    return marker[0] if marker else 0

def _strip_corpus(path):
    """Book knowledge ships with the code (corpus.json.gz) and is
    re-ingested on boot; only lived memory belongs in the snapshot.
    Without this, a corpus-scale DB makes every snapshot tens of
    MB and the free tier drowns uploading its own library."""
    db = sqlite3.connect(path, timeout=30)
    try:
        cols = [r[1] for r in db.execute("PRAGMA table_info(nodes)")]
        if "source" in cols:
            db.execute("DELETE FROM edges WHERE lived=0")
            db.execute("DELETE FROM relations WHERE evidence LIKE "
                       "'conceptnet:%' OR evidence LIKE 'wordnet:%'")
            db.execute("DELETE FROM nodes WHERE source<>'lived'")
            db.execute("DELETE FROM state WHERE key IN "
                       "('corpus_version','corpus_counts',"
                       "'corpus_ingested_at','field_propagation_done')")
            db.commit()
            db.execute("VACUUM")
    finally:
        db.close()

def _floor_tick(path, floor):
    """Raise stored tick_count to the newest lived evidence.
    Never lowers it: continuity must not rewind visibly."""
    if not floor:
        return
    try:
        db = sqlite3.connect(path, timeout=10)
        try:
            row = db.execute("SELECT value FROM state WHERE "
                             "key='tick_count'").fetchone()
            current = int(json.loads(row[0])) if row else 0
            if floor > current:
                db.execute(
                    "INSERT INTO state(key,value) VALUES"
                    "('tick_count',?) ON CONFLICT(key) DO UPDATE "
                    "SET value=excluded.value",
                    (json.dumps(floor),))
                db.commit()
        finally:
            db.close()
    except Exception:
        pass

# ---- journal (id=2): life since the full snapshot -----------------
_STATE_SKIP = ("corpus_version", "corpus_counts",
               "corpus_ingested_at", "field_propagation_done",
               "awake_since", "persistence_base_ts")

# Lived learning journaled by timestamp since the base snapshot.
# (table, ts column, extra WHERE, row cap) -- past a cap the
# journal overflows and the caller folds a full snapshot, so a
# burst of learning can never silently truncate.
_GRAPH_JOURNAL = (
    ("nodes", "updated_ts", "source='lived'", 2000),
    ("edges", "updated_ts", "lived=1", 4000),
    ("relations", "updated_ts",
     "evidence NOT LIKE 'conceptnet:%' AND "
     "evidence NOT LIKE 'wordnet:%'", 3000),
)
_RECORD_JOURNAL = (
    ("facts", "ts", 500),
    ("provenance", "ts", 500),
    ("feedback_records", "ts", 500),
    ("somatic_markers", "ts", 500),
    ("procedures", "updated", 500),
    ("reflections", "ts", 500),
)
_GRAPH_PK = {"nodes": ("name",), "edges": ("a", "b"),
             "relations": ("a", "rel", "b")}

def _journal(db_path, base_marker, base_ts=None):
    """Rows lived since base_marker, or None if there is no base
    to journal against yet. Capped: past the cap the caller folds
    into a full snapshot instead of growing the journal.
    Graph/record learning is included when base_ts is known
    (snapshots taken before base_ts existed journal thoughts/
    episodes/state only until the next fold establishes it)."""
    if base_marker is None:
        return None
    marker = _marker(db_path)
    if marker is None:
        return None
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True,
                         timeout=10)
    try:
        def rows_since(table, after, upto):
            cols = [r[1] for r in db.execute(
                f"PRAGMA table_info({table})")]
            if not cols:
                return [], []
            rows = db.execute(
                f"SELECT * FROM {table} WHERE id>? AND id<=? "
                f"ORDER BY id LIMIT 501",
                (after, upto)).fetchall()
            return cols, [list(r) for r in rows]
        t_cols, thoughts = rows_since("thoughts", base_marker[2], marker[2])
        e_cols, episodes = rows_since("episodes", base_marker[3], marker[3])
        if len(thoughts) > 500 or len(episodes) > 500:
            return {"overflow": True}
        state = {}
        try:
            for k, v in db.execute("SELECT key, value FROM state"):
                if k not in _STATE_SKIP:
                    state[k] = v
        except Exception:
            pass
        journal = {"base": list(base_marker),
                   "marker": list(marker),
                   "base_ts": base_ts,
                   "thought_cols": t_cols, "thoughts": thoughts,
                   "episode_cols": e_cols, "episodes": episodes,
                   "state": state}
        if base_ts:
            tables = {r[0] for r in db.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table'")}
            graph = {}
            for table, ts_col, where, cap in _GRAPH_JOURNAL:
                if table not in tables:
                    continue
                cols = [r[1] for r in db.execute(
                    f"PRAGMA table_info({table})")]
                if ts_col not in cols:
                    continue
                rows = db.execute(
                    f"SELECT * FROM {table} WHERE {where} "
                    f"AND {ts_col}>? ORDER BY {ts_col} "
                    f"LIMIT ?", (base_ts, cap + 1)).fetchall()
                if len(rows) > cap:
                    return {"overflow": True}
                if rows:
                    graph[table] = {
                        "cols": cols,
                        "rows": [list(r) for r in rows]}
            records = {}
            for table, ts_col, cap in _RECORD_JOURNAL:
                if table not in tables:
                    continue
                cols = [r[1] for r in db.execute(
                    f"PRAGMA table_info({table})")]
                if ts_col not in cols:
                    continue
                rows = db.execute(
                    f"SELECT * FROM {table} WHERE {ts_col}>? "
                    f"ORDER BY {ts_col} LIMIT ?",
                    (base_ts, cap + 1)).fetchall()
                if len(rows) > cap:
                    return {"overflow": True}
                if rows:
                    records[table] = {
                        "cols": cols,
                        "rows": [list(r) for r in rows]}
            journal["graph"] = graph
            journal["records"] = records
        return journal
    finally:
        db.close()

def _replay_journal(db_path, journal):
    """Fold journaled life into a restored DB. Rows insert by id
    (already-present life is untouched); state rows land only
    where the journal's tick is at least the local tick, so a
    staler journal cannot rewind mood or tick."""
    if not isinstance(journal, dict) or journal.get("overflow"):
        return False
    db = sqlite3.connect(db_path, timeout=10)
    try:
        for table, cols_key, rows_key in (
                ("thoughts", "thought_cols", "thoughts"),
                ("episodes", "episode_cols", "episodes")):
            cols = journal.get(cols_key) or []
            have = {r[1] for r in db.execute(
                f"PRAGMA table_info({table})")}
            cols = [c for c in cols if c in have]
            if not cols or "id" not in cols:
                continue
            idx = [(journal[cols_key]).index(c) for c in cols]
            sql = (f"INSERT OR IGNORE INTO {table}"
                   f"({','.join(cols)}) VALUES "
                   f"({','.join('?' * len(cols))})")
            for row in journal.get(rows_key) or []:
                db.execute(sql, [row[i] for i in idx])
        # lived graph learning: upsert by primary key, but only
        # where the journal row is at least as new as the local
        # row, so replaying onto a local-ahead DB cannot rewind
        # weights it learned after the journal was taken
        for table, section in (journal.get("graph")
                               or {}).items():
            pk = _GRAPH_PK.get(table)
            if not pk:
                continue
            cols = section.get("cols") or []
            have = {r[1] for r in db.execute(
                f"PRAGMA table_info({table})")}
            cols = [c for c in cols if c in have]
            if not cols or not set(pk) <= set(cols):
                continue
            idx = [(section["cols"]).index(c) for c in cols]
            updates = [c for c in cols if c not in pk]
            sql = (f"INSERT INTO {table}({','.join(cols)}) "
                   f"VALUES ({','.join('?' * len(cols))}) "
                   f"ON CONFLICT({','.join(pk)}) DO UPDATE SET "
                   + ",".join(f"{c}=excluded.{c}"
                              for c in updates))
            if "updated_ts" in cols:
                sql += (f" WHERE excluded.updated_ts >= "
                        f"COALESCE({table}.updated_ts, 0)")
            for row in section.get("rows") or []:
                db.execute(sql, [row[i] for i in idx])
        # fact/provenance/feedback/procedure/reflection rows:
        # insert-or-ignore by id, like thoughts/episodes
        for table, section in (journal.get("records")
                               or {}).items():
            cols = section.get("cols") or []
            have = {r[1] for r in db.execute(
                f"PRAGMA table_info({table})")}
            if not have:
                continue
            cols = [c for c in cols if c in have]
            if not cols or "id" not in cols:
                continue
            idx = [(section["cols"]).index(c) for c in cols]
            sql = (f"INSERT OR IGNORE INTO {table}"
                   f"({','.join(cols)}) VALUES "
                   f"({','.join('?' * len(cols))})")
            for row in section.get("rows") or []:
                db.execute(sql, [row[i] for i in idx])
        local_tick = 0
        row = db.execute("SELECT value FROM state WHERE "
                         "key='tick_count'").fetchone()
        if row:
            try:
                local_tick = int(json.loads(row[0]))
            except Exception:
                pass
        journal_tick = (journal.get("marker") or [0, 0])[1]
        if journal_tick >= local_tick:
            for k, v in (journal.get("state") or {}).items():
                if k in _STATE_SKIP:
                    continue
                db.execute(
                    "INSERT INTO state(key,value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET "
                    "value=excluded.value", (k, v))
        db.commit()
        return True
    except Exception as e:
        print(f"[persistence] journal replay skipped: {e}")
        return False
    finally:
        db.close()

# ---- restore -------------------------------------------------------
def restore(db_path):
    """Download the latest snapshot + journal into db_path.
    Returns True if the snapshot was installed. A local DB ahead
    of the snapshot is kept (the journal still replays onto it):
    restarting must never rewind lived continuity."""
    global _base_marker, _base_remote, _uploaded_sig, _known_stamp
    global _last_base_save, _base_ts
    if not ENABLED:
        return False
    installed = False
    local_ahead = False
    try:
        rows = _req("GET", "/rest/v1/mind_snapshot?id=eq.1"
                           "&select=data,updated_at")
        if rows and rows[0].get("data"):
            _known_stamp[1] = rows[0].get("updated_at")
            raw = _decode(rows[0]["data"])
            tmp = db_path + ".restore"
            with open(tmp, "wb") as f:
                f.write(raw)
            remote = _marker(tmp)
            local = _marker(db_path) if os.path.exists(db_path) \
                else None
            if remote is None:
                os.remove(tmp)
                print("[persistence] snapshot unreadable; "
                      "keeping local memory")
            elif _ahead(local, remote):
                os.remove(tmp)
                _base_marker = remote
                _base_remote = True
                local_ahead = True
                print(f"[persistence] local memory ahead of "
                      f"snapshot ({local[0]} lived, tick "
                      f"{local[1]} vs {remote[0]}/"
                      f"{remote[1]}); keeping local")
            else:
                os.replace(tmp, db_path)
                _base_marker = remote
                _base_remote = True
                installed = True
                print(f"[persistence] memory restored "
                      f"({remote[0]} lived, tick {remote[1]})")
    except Exception as e:
        print(f"[persistence] restore skipped: {e}")
    # journal replays onto whichever base won, then tick floors
    try:
        rows = _req("GET", "/rest/v1/mind_snapshot?id=eq.2"
                           "&select=data,updated_at")
        if rows and rows[0].get("data"):
            _known_stamp[2] = rows[0].get("updated_at")
            journal = json.loads(_decode(rows[0]["data"]))
            if journal.get("base_ts"):
                _base_ts = journal["base_ts"]
            if os.path.exists(db_path) and \
                    _replay_journal(db_path, journal):
                marker = _marker(db_path)
                print(f"[persistence] journal replayed "
                      f"({marker[0]} lived, tick {marker[1]})")
    except Exception as e:
        print(f"[persistence] journal restore skipped: {e}")
    if os.path.exists(db_path):
        marker = _marker(db_path)
        if marker:
            _floor_tick(db_path, marker[1])
        if _base_ts is None:
            # snapshot taken by this code carries its base time
            try:
                db = sqlite3.connect(
                    f"file:{db_path}?mode=ro", uri=True,
                    timeout=10)
                try:
                    row = db.execute(
                        "SELECT value FROM state WHERE "
                        "key='persistence_base_ts'").fetchone()
                    if row:
                        _base_ts = float(json.loads(row[0]))
                finally:
                    db.close()
            except Exception:
                pass
    if _base_remote:
        # the base is remote and current enough to journal
        # against; the next full fold is due in 15 minutes,
        # not on the first new thought
        _last_base_save = time.time()
    # local life ahead of the snapshot is NOT safely remote:
    # leave the signature unset so the watcher journals it
    _uploaded_sig = None if local_ahead else _signature(db_path)
    return installed

# ---- upload --------------------------------------------------------
def _stamp(row_id):
    rows = _req("GET", f"/rest/v1/mind_snapshot?id=eq.{row_id}"
                       "&select=updated_at")
    return rows[0].get("updated_at") if rows else None

def _remote_marker(row_id=1):
    rows = _req("GET", f"/rest/v1/mind_snapshot?id=eq.{row_id}"
                       "&select=data")
    if not rows or not rows[0].get("data"):
        return None
    raw = _decode(rows[0]["data"])
    if row_id == 2:
        journal = json.loads(raw)
        marker = journal.get("marker")
        return tuple(marker) if marker else None
    tmp = f"/tmp/jagmind-guard-{os.getpid()}.db"
    with open(tmp, "wb") as f:
        f.write(raw)
    try:
        return _marker(tmp)
    finally:
        os.remove(tmp)

def _guard(row_id, local_marker, first):
    """True if uploading local_marker over row_id cannot erase
    newer life. Cheap stamp check every time; the full remote
    marker is fetched only when another writer touched the row,
    on the first upload, or every half hour (in case the
    updated_at trigger is missing and stamps never move)."""
    global _last_full_guard, _remote_floor
    if _remote_floor and not _ahead(local_marker, _remote_floor) \
            and local_marker != _remote_floor:
        return False
    stamp = None
    try:
        stamp = _stamp(row_id)
    except Exception:
        pass
    known = _known_stamp.get(row_id)
    stale_stamp = time.time() - _last_full_guard > 1800
    if not (first or stale_stamp or stamp != known):
        return True
    try:
        remote = _remote_marker(row_id)
    except Exception:
        # unverifiable: protect unknown remote life on the first
        # upload; later, a dead network fails the POST anyway
        return not first
    _last_full_guard = time.time()
    _known_stamp[row_id] = stamp
    if remote and _ahead(remote, local_marker):
        _remote_floor = remote
        print(f"[persistence] upload held: remote holds more "
              f"life ({remote[0]} lived, tick {remote[1]}) than "
              f"local ({local_marker[0]}, tick "
              f"{local_marker[1]}); protecting it")
        return False
    return True

def _post(row_id, data):
    _req("POST", "/rest/v1/mind_snapshot",
         {"id": row_id, "data": data})
    try:
        _known_stamp[row_id] = _stamp(row_id)
    except Exception:
        _known_stamp.pop(row_id, None)

def _upload_base(db_path):
    global _tmp_seq, _last_base_save, _last_payload_kb
    global _base_marker, _base_remote, _uploaded_sig, _remote_floor
    global _last_delta_save, _base_ts
    _tmp_seq += 1
    tmp = f"{db_path}.snap{os.getpid()}-{_tmp_seq}"
    try:
        src = sqlite3.connect(db_path, timeout=10)
        dst = sqlite3.connect(tmp)
        src.backup(dst)
        dst.close()
        src.close()
        _strip_corpus(tmp)
        base_ts = time.time()
        try:
            db = sqlite3.connect(tmp, timeout=10)
            try:
                db.execute(
                    "INSERT INTO state(key,value) VALUES"
                    "('persistence_base_ts',?) ON CONFLICT(key) "
                    "DO UPDATE SET value=excluded.value",
                    (json.dumps(base_ts),))
                db.commit()
            finally:
                db.close()
        except Exception:
            pass
        marker = _marker(tmp)
        if marker is None:
            return False
        if not _guard(1, marker, first=_base_marker is None):
            return False
        with open(tmp, "rb") as f:
            data = _encode(f.read())
        _post(1, data)
        _base_ts = base_ts
        _last_base_save = time.time()
        _last_payload_kb = len(data) // 1024
        _base_marker = marker
        _base_remote = True
        _remote_floor = None
        _uploaded_sig = _signature(db_path)
        print(f"[persistence] snapshot saved "
              f"({_last_payload_kb} KB, {marker[0]} lived, "
              f"tick {marker[1]})")
        # journal is now inside the snapshot; clear it so a
        # later restore cannot replay stale state over newer
        try:
            remote_journal = _remote_marker(2)
            if not _ahead(remote_journal, marker):
                _post(2, _encode(json.dumps(
                    {"base": list(marker), "marker": list(marker),
                     "base_ts": _base_ts,
                     "thoughts": [], "episodes": [],
                     "state": {}}).encode()))
                _last_delta_save = time.time()
        except Exception:
            pass
        return True
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

def _upload_delta(db_path):
    """Journal life since the base snapshot. Returns 'base' if
    the journal overflowed and a full snapshot is due instead."""
    global _last_delta_save, _uploaded_sig
    if not _base_remote:
        return "base"
    journal = _journal(db_path, _base_marker,
                       base_ts=_base_ts)
    if journal is None:
        return "base"
    if journal.get("overflow"):
        return "base"
    marker = tuple(journal["marker"])
    if not _guard(2, marker, first=False):
        return False
    data = _encode(json.dumps(journal).encode())
    if len(data) > 256 * 1024:
        return "base"
    _post(2, data)
    _last_delta_save = time.time()
    _uploaded_sig = _signature(db_path)
    print(f"[persistence] journal saved ({len(data)//1024} KB, "
          f"{marker[0]} lived, tick {marker[1]})")
    return True

def _min_interval():
    """Throttle by what an upload actually costs: the stripped
    payload last sent, not the corpus-scale file on disk (that
    made a 15-minute lag out of a small lived snapshot)."""
    kb = _last_payload_kb
    return 45 if kb < 256 else 90 if kb < 1024 else \
        180 if kb < 4096 else 300

def _worker(db_path):
    global _worker_running, _last_fail
    try:
        while True:
            with _lock:
                mode = _dirty.pop(db_path, None)
                if mode is None:
                    _worker_running = False
                    return
            try:
                if mode == "base":
                    ok = _upload_base(db_path)
                else:
                    result = _upload_delta(db_path)
                    ok = _upload_base(db_path) \
                        if result == "base" else result
                if not ok:
                    _last_fail = time.time()
            except Exception as e:
                _last_fail = time.time()
                print(f"[persistence] save failed: {e}")
    finally:
        with _lock:
            _worker_running = False

def save(db_path, force=False):
    """Snapshot soon. Non-forced saves journal new life (cheap,
    throttled by payload cost and failure backoff); forced saves
    fold everything into the full snapshot. Concurrent calls
    coalesce into one worker; the strongest pending mode wins."""
    global _worker_running
    if not ENABLED:
        return False
    now = time.time()
    if not force:
        if now - _last_fail < 30:
            return False
        if now - max(_last_delta_save, _last_base_save) \
                < min(30, _min_interval()):
            # too soon to upload, but remember life is pending:
            # the watcher retries once the interval passes
            with _lock:
                _dirty.setdefault(db_path, "delta")
            return False
    with _lock:
        mode = "base" if force else "delta"
        if _dirty.get(db_path) != "base":
            _dirty[db_path] = mode
        if _worker_running:
            return True
        _worker_running = True
    threading.Thread(target=_worker, args=(db_path,),
                     daemon=True).start()
    return True

def start_autosave(db_path, every=240):
    """Watch for lived change and journal it promptly; fold into
    a full snapshot when the journal ages past 15 minutes.
    Nothing changed -> nothing uploaded (free tier is finite)."""
    if not ENABLED:
        print("[persistence] Supabase not configured; "
              "memory is local only")
        return
    def loop():
        while True:
            time.sleep(10)
            try:
                sig = _signature(db_path)
                if sig is None or sig == _uploaded_sig:
                    continue
                now = time.time()
                if now - _last_fail < 30:
                    continue
                base_due = not _base_remote or \
                    now - _last_base_save > 900
                if base_due and now - _last_base_save \
                        >= _min_interval():
                    save(db_path, force=True)
                elif now - max(_last_delta_save,
                               _last_base_save) >= 30:
                    save(db_path)
            except Exception as e:
                print(f"[persistence] autosave check failed: {e}")
    threading.Thread(target=loop, daemon=True).start()
