"""Permanent memory on Supabase.

Render's filesystem is temporary: every redeploy wipes jagmind.db and
the mind forgets everything it learned. This module keeps the whole
SQLite memory as one snapshot row in Supabase Postgres:
  - on startup: download the latest snapshot (if any) before the mind wakes
  - every few minutes + after agent tasks: upload a fresh snapshot
Uses only the standard library (urllib) against Supabase REST.
Env: SUPABASE_URL, SUPABASE_SERVICE_KEY (service role, server-only).
Table (see supabase_setup.sql): mind_snapshot(id int pk, data text,
updated_at timestamptz). data is base64 of the SQLite file.
"""
import base64, json, os, sqlite3, threading, time, urllib.request, zlib

URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
ENABLED = bool(URL and KEY)
_last_save = 0
_guard_done = False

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

def restore(db_path):
    """Download latest snapshot into db_path. Returns True if restored."""
    if not ENABLED:
        return False
    try:
        rows = _req("GET", "/rest/v1/mind_snapshot?id=eq.1&select=data")
        if rows and rows[0].get("data"):
            raw = base64.b64decode(rows[0]["data"])
            try:
                raw = zlib.decompress(raw)
            except Exception:
                pass
            with open(db_path, "wb") as f:
                f.write(raw)
            print("[persistence] memory restored from Supabase")
            return True
    except Exception as e:
        print(f"[persistence] restore skipped: {e}")
    return False

def _lived_counts(path):
    try:
        db = sqlite3.connect(path, timeout=10)
        n = 0
        for t in ("episodes", "thoughts"):
            n += db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        db.close()
        return n
    except Exception:
        return 0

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

def save(db_path, force=False):
    """Upload a consistent snapshot. Throttled to once per 120s."""
    global _last_save
    if not ENABLED:
        return False
    now = time.time()
    try:
        mb = os.path.getsize(db_path) / 1e6
    except OSError:
        mb = 0
    throttle = 120 if mb < 2 else 300 if mb < 10 else 600
    if not force and now - _last_save < throttle:
        return False
    _last_save = now
    def _do():
        try:
            tmp = db_path + ".snap"
            src = sqlite3.connect(db_path, timeout=10)
            dst = sqlite3.connect(tmp)
            src.backup(dst); dst.close(); src.close()
            _strip_corpus(tmp)
            with open(tmp, "rb") as f:
                raw = f.read()
            # Guard: never overwrite a bigger memory with a smaller
            # one. During deploys two instances can run at once; a
            # fresh instance must not erase what the old one learned.
            global _guard_done
            try:
                rows = [] if _guard_done else _req(
                    "GET", "/rest/v1/mind_snapshot?id=eq.1&select=data")
                _guard_done = True
                if rows and rows[0].get("data"):
                    old = base64.b64decode(rows[0]["data"])
                    try:
                        old = zlib.decompress(old)
                    except Exception:
                        pass
                    # Compare lived memory, not bytes: a stripped
                    # snapshot is legitimately far smaller than a
                    # pre-corpus one, but a fresh instance must
                    # still never erase what the old one lived.
                    old_tmp = tmp + ".old"
                    with open(old_tmp, "wb") as f:
                        f.write(old)
                    old_lived = _lived_counts(old_tmp)
                    os.remove(old_tmp)
                    if _lived_counts(tmp) < old_lived * 0.85:
                        print("[persistence] save skipped: local lived "
                              "memory smaller than saved (protecting it)")
                        os.remove(tmp)
                        return
            except Exception:
                pass
            # level 3: at corpus scale level 6 burns free-tier CPU
            data = base64.b64encode(zlib.compress(raw, 3)).decode()
            os.remove(tmp)
            _req("POST", "/rest/v1/mind_snapshot",
                 {"id": 1, "data": data})
            print(f"[persistence] snapshot saved ({len(data)//1024} KB)")
        except Exception as e:
            print(f"[persistence] save failed: {e}")
    threading.Thread(target=_do, daemon=True).start()
    return True

def start_autosave(db_path, every=240):
    if not ENABLED:
        print("[persistence] Supabase not configured; memory is local only")
        return
    def loop():
        while True:
            # Snapshot cost grows with memory size: a corpus-scale
            # DB uploaded every minute would eat the free tier.
            # Lived changes still save via task-triggered save().
            try:
                mb = os.path.getsize(db_path) / 1e6
            except OSError:
                mb = 0
            interval = every if mb < 2 else 300 if mb < 10 else 900
            time.sleep(interval)
            save(db_path, force=True)
    threading.Thread(target=loop, daemon=True).start()
