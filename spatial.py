"""Spatial cognition + navigation (round 41).

Cognitive map, not stimulus-response chain (Tolman): detours and
shortcuts over never-traversed pairs. The map is a mosaic of
context fragments (Jeffery), remapped when observation disagrees.
Landmark/route/survey knowledge kept separate; route = directed
effort graph, survey = composed vectors with honest uncertainty.
Path integration accumulates error, landmarks correct it, drift is
learned from corrections. Recall shrinks uncertain places toward
the fragment centroid (category adjustment). Mental rotation cost
is linear in angle at a learned rate. Frames of reference
(absolute/relative/intrinsic) recode by rotation. No invented
coordinates for unconnected fragments: unknown stays unknown.
"""
import heapq, math, sqlite3, threading, time

class SpatialMind:
    def __init__(self, db_path):
        self.db_path = db_path
        self.lock = threading.RLock()
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sp_places(
              name TEXT, ctx TEXT, x REAL, y REAL, var REAL DEFAULT 1.0,
              visits INTEGER DEFAULT 0, PRIMARY KEY(name,ctx));
            CREATE TABLE IF NOT EXISTS sp_edges(
              a TEXT, b TEXT, ctx TEXT, dx REAL, dy REAL, var REAL DEFAULT 1.0,
              n INTEGER DEFAULT 0, blocked INTEGER DEFAULT 0,
              effort REAL DEFAULT 1.0, PRIMARY KEY(a,b,ctx));
            CREATE TABLE IF NOT EXISTS sp_self(
              id INTEGER PRIMARY KEY CHECK(id=1), x REAL DEFAULT 0,
              y REAL DEFAULT 0, heading REAL DEFAULT 0, var REAL DEFAULT 0.1,
              drift REAL DEFAULT 0.02, rot_rate REAL DEFAULT 60.0,
              dist_since_fix REAL DEFAULT 0);
            INSERT OR IGNORE INTO sp_self(id) VALUES(1);
            """)

    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL"); db.row_factory = sqlite3.Row
        return db

    def visit(self, name, x, y, ctx="default", obs_var=0.25):
        """Precision-weighted place learning; inconsistent observation
        in a new context remaps instead of overwriting."""
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM sp_places WHERE name=? AND ctx=?",
                           (name, ctx)).fetchone()
            if r is None:
                db.execute("INSERT INTO sp_places VALUES(?,?,?,?,?,1)",
                           (name, ctx, x, y, obs_var))
            else:
                w_old, w_new = 1 / max(0.01, r["var"]), 1 / obs_var
                nx = (r["x"] * w_old + x * w_new) / (w_old + w_new)
                ny = (r["y"] * w_old + y * w_new) / (w_old + w_new)
                innov = math.hypot(x - r["x"], y - r["y"])
                nvar = 1 / (w_old + w_new) + 0.05 * innov
                db.execute("UPDATE sp_places SET x=?,y=?,var=?,visits=visits+1 "
                           "WHERE name=? AND ctx=?", (nx, ny, nvar, name, ctx))
            row = dict(db.execute("SELECT * FROM sp_places WHERE name=? "
                                  "AND ctx=?", (name, ctx)).fetchone())
        row["salience"] = round(row["visits"] / (1 + row["var"]), 3)
        return row

    def traverse(self, a, b, dx, dy, ctx="default", effort=None,
                 blocked=False, obs_var=0.25):
        dist = math.hypot(dx, dy)
        with self.lock, self._db() as db:
            r = db.execute("SELECT * FROM sp_edges WHERE a=? AND b=? AND ctx=?",
                           (a, b, ctx)).fetchone()
            if r is None:
                db.execute("INSERT INTO sp_edges VALUES(?,?,?,?,?,?,1,?,?)",
                           (a, b, ctx, dx, dy, obs_var, 1 if blocked else 0,
                            effort if effort is not None else dist))
            else:
                w_old, w_new = 1 / max(0.01, r["var"]), 1 / obs_var
                ndx = (r["dx"] * w_old + dx * w_new) / (w_old + w_new)
                ndy = (r["dy"] * w_old + dy * w_new) / (w_old + w_new)
                db.execute("UPDATE sp_edges SET dx=?,dy=?,var=?,n=n+1,"
                           "blocked=?,effort=? WHERE a=? AND b=? AND ctx=?",
                           (ndx, ndy, 1 / (w_old + w_new),
                            1 if blocked else 0,
                            effort if effort is not None else dist,
                            a, b, ctx))
        # endpoints become places relative to each other if known
        pa = self.place(a, ctx)
        if pa:
            self.visit(b, pa["x"] + dx, pa["y"] + dy, ctx, obs_var + pa["var"])
        return {"a": a, "b": b, "dist": round(dist, 3), "blocked": blocked}

    def place(self, name, ctx="default"):
        with self._db() as db:
            r = db.execute("SELECT * FROM sp_places WHERE name=? AND ctx=?",
                           (name, ctx)).fetchone()
        return dict(r) if r else None

    def route(self, a, b, ctx="default"):
        """Dijkstra over directed effort edges, blocked excluded."""
        with self._db() as db:
            edges = [dict(r) for r in db.execute(
                "SELECT * FROM sp_edges WHERE ctx=? AND blocked=0", (ctx,))]
        graph = {}
        for e in edges:
            graph.setdefault(e["a"], []).append((e["b"], e["effort"]))
        dist, prev, pq = {a: 0.0}, {}, [(0.0, a)]
        while pq:
            d, node = heapq.heappop(pq)
            if node == b:
                break
            if d > dist.get(node, 1e18):
                continue
            for nxt, w in graph.get(node, []):
                nd = d + w
                if nd < dist.get(nxt, 1e18):
                    dist[nxt], prev[nxt] = nd, node
                    heapq.heappush(pq, (nd, nxt))
        if b not in dist:
            return None
        path, node = [b], b
        while node != a:
            node = prev[node]; path.append(node)
        return {"path": list(reversed(path)), "length": round(dist[b], 3)}

    def survey(self, a, b, ctx="default"):
        """Allocentric vector for any pair in a connected fragment,
        including never-traversed shortcuts. None if unconnected."""
        pa, pb = self.place(a, ctx), self.place(b, ctx)
        if pa and pb:
            dx, dy = pb["x"] - pa["x"], pb["y"] - pa["y"]
            return {"dx": round(dx, 3), "dy": round(dy, 3),
                    "dist": round(math.hypot(dx, dy), 3),
                    "bearing_deg": round(math.degrees(math.atan2(dy, dx)), 2),
                    "var": round(pa["var"] + pb["var"], 4)}
        return None

    def pose(self):
        with self._db() as db:
            return dict(db.execute("SELECT * FROM sp_self WHERE id=1").fetchone())

    def set_pose(self, x, y, heading=0.0, var=0.1):
        with self.lock, self._db() as db:
            db.execute("UPDATE sp_self SET x=?,y=?,heading=?,var=?,"
                       "dist_since_fix=0 WHERE id=1", (x, y, heading, var))
        return self.pose()

    def move(self, dx_body, dy_body, d_heading_deg=0.0):
        """Path integration: rotate body displacement by heading,
        uncertainty grows with learned drift."""
        with self.lock, self._db() as db:
            s = dict(db.execute("SELECT * FROM sp_self WHERE id=1").fetchone())
            th = math.radians(s["heading"])
            dx = dx_body * math.cos(th) - dy_body * math.sin(th)
            dy = dx_body * math.sin(th) + dy_body * math.cos(th)
            step = math.hypot(dx_body, dy_body)
            db.execute("UPDATE sp_self SET x=x+?,y=y+?,heading=heading+?,"
                       "var=var+?,dist_since_fix=dist_since_fix+? WHERE id=1",
                       (dx, dy, d_heading_deg,
                        s["drift"] * step * step + 0.001 * abs(d_heading_deg),
                        step))
        return self.pose()

    def see(self, name, bearing_deg, dist, ctx="default"):
        """Landmark fix: pull pose toward implied position by relative
        precision; correction size teaches the drift rate."""
        p = self.place(name, ctx)
        if not p:
            return None
        with self.lock, self._db() as db:
            s = dict(db.execute("SELECT * FROM sp_self WHERE id=1").fetchone())
            th = math.radians(s["heading"] + bearing_deg)
            implied_x = p["x"] - dist * math.cos(th)
            implied_y = p["y"] - dist * math.sin(th)
            w_self = 1 / max(0.01, s["var"])
            w_fix = 1 / max(0.01, p["var"] + 0.1)
            nx = (s["x"] * w_self + implied_x * w_fix) / (w_self + w_fix)
            ny = (s["y"] * w_self + implied_y * w_fix) / (w_self + w_fix)
            correction = math.hypot(nx - s["x"], ny - s["y"])
            travelled = max(1.0, s["dist_since_fix"])
            new_drift = 0.8 * s["drift"] + 0.2 * (correction / travelled) ** 2
            db.execute("UPDATE sp_self SET x=?,y=?,var=?,drift=?,"
                       "dist_since_fix=0 WHERE id=1",
                       (nx, ny, 1 / (w_self + w_fix), new_drift))
        out = self.pose(); out["correction"] = round(correction, 3)
        return out

    def recall(self, name, ctx="default"):
        """Category adjustment: uncertain places remembered nearer the
        fragment centroid; familiar places barely move."""
        p = self.place(name, ctx)
        if not p:
            return None
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT x,y FROM sp_places WHERE ctx=?", (ctx,))]
        cx = sum(r["x"] for r in rows) / len(rows)
        cy = sum(r["y"] for r in rows) / len(rows)
        spread = sum(math.hypot(r["x"] - cx, r["y"] - cy) for r in rows) \
            / len(rows) + 0.1
        shrink = p["var"] / (p["var"] + spread)
        return {"name": name,
                "x": round(p["x"] + (cx - p["x"]) * shrink, 3),
                "y": round(p["y"] + (cy - p["y"]) * shrink, 3),
                "true_x": p["x"], "true_y": p["y"],
                "shrinkage": round(shrink, 3), "centroid": [round(cx, 2),
                                                            round(cy, 2)]}

    def observe_rotation(self, angle_deg, seconds):
        if seconds > 0 and angle_deg != 0:
            rate = abs(angle_deg) / seconds
            with self.lock, self._db() as db:
                db.execute("UPDATE sp_self SET rot_rate=rot_rate*0.7+?*0.3 "
                           "WHERE id=1", (rate,))
        return self.pose()["rot_rate"]

    def rotation_cost(self, angle_deg):
        return round(abs(angle_deg) / max(1.0, self.pose()["rot_rate"]), 4)

    def vector_in_frame(self, a, b, frame="absolute", viewer_heading=0.0,
                        ground_heading=0.0, ctx="default"):
        s = self.survey(a, b, ctx)
        if not s:
            return None
        bearing = s["bearing_deg"]
        if frame == "relative":
            bearing = bearing - viewer_heading
        elif frame == "intrinsic":
            bearing = bearing - ground_heading
        return {"frame": frame, "bearing_deg": round(bearing % 360, 2),
                "dist": s["dist"]}

    def stats(self):
        with self._db() as db:
            places = db.execute("SELECT COUNT(*) FROM sp_places").fetchone()[0]
            edges = db.execute("SELECT COUNT(*) FROM sp_edges").fetchone()[0]
            ctxs = db.execute("SELECT COUNT(DISTINCT ctx) FROM sp_places").fetchone()[0]
        return {"places": places, "route_edges": edges, "fragments": ctxs,
                "pose_var": round(self.pose()["var"], 4)}
