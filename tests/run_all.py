"""Test runner: tests/*.py + test_mind.py + eval unit tests.

Each test file runs as its own subprocess (they are top-level
assert scripts, not pytest), sequentially so timing-sensitive
asserts are not distorted by CPU contention.

Temp-DB safety: every subprocess gets DB_PATH pointing at a
fresh temp file, SUPABASE_* stripped (persistence can never
reach the network from a test), PYTHONDONTWRITEBYTECODE=1 and
PYTHONPATH=<repo root> (two test files have sys.path bugs that
this repairs). The live jagmind.db md5 is checked before and
after; a change fails the run.

A test that cannot import fastapi/httpx in this environment is
reported SKIPPED-ENV, never counted as a pass.

Usage:
  python3 tests/run_all.py              # everything
  python3 tests/run_all.py --quick      # skip test_mind.py
  python3 tests/run_all.py --only recall,procedure
  python3 tests/run_all.py --timeout 300
Exit code 0 only if no FAIL/TIMEOUT and live DB untouched.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE_DB = os.path.join(ROOT, "jagmind.db")


def md5_of(path):
    if not os.path.exists(path):
        return None
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def discover(quick, only):
    files = []
    tests_dir = os.path.join(ROOT, "tests")
    for name in sorted(os.listdir(tests_dir)):
        if name.startswith("test_") and name.endswith(".py"):
            files.append(os.path.join("tests", name))
    eval_dir = os.path.join(ROOT, "eval")
    for name in sorted(os.listdir(eval_dir)):
        if name.startswith("test_") and name.endswith(".py"):
            files.append(os.path.join("eval", name))
    if not quick:
        files.append("test_mind.py")
    if only:
        pats = [p.strip() for p in only.split(",") if p.strip()]
        files = [f for f in files
                 if any(p in f for p in pats)]
    return files


def run_one(rel, timeout):
    # TMPDIR on the big disk, cleaned per file: test_mind
    # ingests the corpus (a ~58MB DB) several times into
    # tempfile.mktemp paths it never deletes, which fills a
    # 512MB tmpfs /tmp and dies with "database or disk is
    # full" partway through the monolith.
    cache = os.path.join(os.path.expanduser("~"), ".cache",
                         "jagmind-tests")
    os.makedirs(cache, exist_ok=True)
    with tempfile.TemporaryDirectory(
            prefix="jagmind-test-", dir=cache) as tmp:
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        # deterministic hash order in every child: set
        # iteration order must not flip candidate races
        # between runs (Farhan audit §6). Standalone test
        # runs should set PYTHONHASHSEED=0 the same way.
        env["PYTHONHASHSEED"] = "0"
        env["PYTHONPATH"] = ROOT + os.pathsep + env.get(
            "PYTHONPATH", "")
        env["DB_PATH"] = os.path.join(tmp, "default.db")
        env["TMPDIR"] = tmp
        for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY",
                  "JAGMIND_REQUIRE_KEY"):
            env.pop(k, None)
        t0 = time.time()
        try:
            proc = subprocess.run(
                [sys.executable, os.path.join(ROOT, rel)],
                cwd=ROOT, env=env, capture_output=True,
                text=True, timeout=timeout)
            out = (proc.stdout or "") + (proc.stderr or "")
            code = proc.returncode
        except subprocess.TimeoutExpired as e:
            out = ((e.stdout or b"").decode(errors="replace")
                   if isinstance(e.stdout, bytes)
                   else (e.stdout or ""))
            return "TIMEOUT", time.time() - t0, out
        dt = time.time() - t0
        if code == 0:
            return "PASS", dt, out
        if ("ModuleNotFoundError" in out and
                ("fastapi" in out or "httpx" in out)):
            return "SKIPPED-ENV", dt, out
        return "FAIL", dt, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true",
                    help="skip the test_mind.py monolith")
    ap.add_argument("--only", default="",
                    help="comma-separated filename substrings")
    ap.add_argument("--timeout", type=int, default=300,
                    help="per-file timeout seconds "
                         "(test_mind.py gets max(this, 1800))")
    args = ap.parse_args()

    files = discover(args.quick, args.only)
    before = md5_of(LIVE_DB)
    counts = {"PASS": 0, "FAIL": 0, "SKIPPED-ENV": 0,
              "TIMEOUT": 0}
    failures = []
    t_start = time.time()
    for rel in files:
        timeout = (max(args.timeout, 1800)
                   if rel == "test_mind.py" else args.timeout)
        status, dt, out = run_one(rel, timeout)
        counts[status] += 1
        print(f"{status:12s} {rel} ({dt:.1f}s)", flush=True)
        if status in ("FAIL", "TIMEOUT"):
            failures.append((rel, status, out))
    after = md5_of(LIVE_DB)
    db_ok = before == after
    print("-" * 60)
    print(f"total {len(files)}  pass {counts['PASS']}  "
          f"fail {counts['FAIL']}  timeout {counts['TIMEOUT']}  "
          f"skipped-env {counts['SKIPPED-ENV']}  "
          f"({time.time() - t_start:.1f}s)")
    print(f"live jagmind.db md5 {'unchanged' if db_ok else 'CHANGED'}"
          f" ({before} -> {after})")
    for rel, status, out in failures:
        print("=" * 60)
        print(f"{status} {rel} -- last output:")
        print("\n".join(out.strip().splitlines()[-25:]))
    return 0 if (counts["FAIL"] == 0
                 and counts["TIMEOUT"] == 0 and db_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
