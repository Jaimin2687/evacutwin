"""Local-only dispatch planner backed by SimPy, CP-SAT and SQLite."""
import argparse
import json
import sqlite3
import sys
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
from verify_demurrage_fixture import replay, schedule
from operations import run

SCENARIOS = {"Normal shift": (60, 60), "Slow loading at silo A": (100, 60),
             "Slow loading at silo B": (60, 110)}
LOCATIONS = json.loads((ROOT / "official_data/port_locations.json").read_text())


WATERWAY = json.loads((ROOT / "official_data/nw5.json").read_text())
MISSING_DISPATCH_INPUTS = (
    "Timestamped rake arrival, placement, loading and release events by siding and rake",
    "Rake wagon counts, eligible coal grades, lot quantities and silo stock by shift",
    "Loader and track calendars, loading rates, outage windows and berth or stockyard constraints",
    "Applicable siding free-time clocks, charge rules and reconciled actual detention bills",
)


def observed():
    return {
        "mode": "observed",
        "locations": LOCATIONS,
        "waterway": {**WATERWAY, "development_km": sum(phase["km"] for phase in WATERWAY["phases"])},
        "dispatch_status": "missing_inputs",
        "missing_inputs": MISSING_DISPATCH_INPUTS,
    }


@lru_cache(maxsize=len(SCENARIOS))
def plans(scenario):
    durations = SCENARIOS[scenario]
    return {"fifo": replay((0, 1), durations=durations),
            "optimized": replay(schedule(durations=durations), durations=durations)}


def snapshot(db):
    version, scenario, approved = db.execute("select * from shift").fetchone()
    return dict(mode="demo", version=version, scenario=scenario, approved=bool(approved),
                options=list(SCENARIOS), plans=plans(scenario), locations=LOCATIONS)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind="application/json"):
        payload = json.dumps(body).encode() if kind == "application/json" else body
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/api/observed":
            return self.reply(200, observed())
        if self.path == "/api/portal":
            traffic = json.loads((ROOT / "official_data/nw5_traffic.json").read_text())
            before, after = traffic["observations"]
            change = after["tonnes"] - before["tonnes"]
            traffic.update(change_tonnes=change, percent_change=100 * change / before["tonnes"])
            rows = json.loads((ROOT / "official_data/odisha_locations.json").read_text())
            categories = {name: sum(r["category"] == name for r in rows) for name in sorted({r["category"] for r in rows})}
            return self.reply(200, {"locations": rows, "categories": categories, "source": LOCATIONS, "traffic": traffic, "waterway": observed()["waterway"],
                                    "destinations": [p["code"] for p in LOCATIONS["ports"] if any(r["code"] == p["code"] for r in rows)]})
        if self.path == "/demo":
            return self.reply(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/history":
            with sqlite3.connect(self.server.db_path) as db:
                db.row_factory = sqlite3.Row
                rows = db.execute("SELECT version, scenario, created_at, plan FROM approvals ORDER BY version DESC LIMIT 50")
                return self.reply(200, [{**dict(row), "plan": json.loads(row["plan"])} for row in rows])
        if self.path == "/api/shift":
            with sqlite3.connect(self.server.db_path) as db:
                return self.reply(200, snapshot(db))
        if self.path == "/":
            return self.reply(200, (HERE / "portal.html").read_bytes(), "text/html; charset=utf-8")
        self.send_error(404)

    def do_POST(self):
        if self.path == "/api/portal/plan":
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, {"error": "JSON required"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 262144:
                    return self.reply(413, {"error": "Limit the bundle to 256 KiB."})
                return self.reply(200, run(json.loads(self.rfile.read(size))))
            except (ValueError, TypeError, OverflowError, RecursionError) as error:
                return self.reply(400, {"error": str(error)})
        if self.path not in ("/api/scenario", "/api/approve"):
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "JSON required"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size < 2048:
                return self.reply(413, {"error": "Invalid request size"})
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or type(body.get("version")) is not int:
                raise ValueError
            with sqlite3.connect(self.server.db_path) as db:
                db.execute("begin immediate")
                version, scenario, approved = db.execute("select * from shift").fetchone()
                if body["version"] != version:
                    return self.reply(409, {"error": "The shift changed. Review the latest schedule."})
                if self.path == "/api/scenario":
                    scenario = body.get("scenario")
                    if scenario not in SCENARIOS:
                        raise ValueError
                    approved = 0
                else:
                    if approved:
                        return self.reply(200, snapshot(db))
                    approved = 1
                    db.execute(
                        "INSERT INTO approvals(version, scenario, plan) VALUES (?, ?, ?)",
                        (version + 1, scenario, json.dumps(plans(scenario)["optimized"])),
                    )
                db.execute("update shift set version=?, scenario=?, approved=?", (version+1,scenario,approved))
                result = snapshot(db)
            self.reply(200, result)
        except (TypeError, ValueError):
            self.reply(400, {"error": "Invalid shift request"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8721)
    parser.add_argument("--db", type=Path, default=ROOT / ".evacutwin.sqlite3")
    args = parser.parse_args()
    with sqlite3.connect(args.db) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS approvals(
            version INTEGER PRIMARY KEY,
            scenario TEXT NOT NULL,
            plan TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("create table if not exists shift(version integer, scenario text, approved integer)")
        db.execute("insert into shift select 1, 'Normal shift', 0 where not exists(select 1 from shift)")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.db_path = args.db
    server.serve_forever()
