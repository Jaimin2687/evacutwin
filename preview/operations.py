"""Source-linked single-loader planning for independently reserved rake lots."""
from datetime import datetime
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from ortools.sat.python import cp_model

# Hosts are limited to publishers listed for the DigiTwin track.
DOMAINS = ("data.gov.in", "icegate.gov.in", "dfccil.com", "dfccil.gov.in",
           "lgdirectory.gov.in", "lgd.gov.in", "pmgatishakti.gov.in",
           "iwai.nic.in", "iwai.gov.in", "morth.nic.in", "morth.gov.in")


def integer(obj, name, low, high):
    value = obj.get(name)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}.")
    return value


def moment(value):
    if not isinstance(value, str):
        raise ValueError("Supply ISO 8601 timestamps with a timezone.")
    when = datetime.fromisoformat(value)
    if when.tzinfo is None or when.second or when.microsecond:
        raise ValueError("Timestamps need an offset and whole-minute precision.")
    return when


def provenance(record):
    url = record.get("source_url")
    if not isinstance(url, str):
        raise ValueError("Each record requires a portal publisher URL.")
    source = urlsplit(url)
    if source.scheme != "https" or source.username or source.password or not any(
            source.hostname == host or (source.hostname or "").endswith("." + host) for host in DOMAINS):
        raise ValueError("Supply an HTTPS URL from a supported DigiTwin portal publisher.")
    if not isinstance(record.get("source_row"), str) or not record["source_row"].strip():
        raise ValueError("Identify the source row, page or rule for each record.")


def validate(bundle):
    if not isinstance(bundle, dict) or bundle.get("schema") != "evacutwin.single-loader.v1":
        raise ValueError("Expected schema evacutwin.single-loader.v1.")
    provenance(bundle)
    if bundle.get("port_code") not in {"INPRT1", "INDMA1"}:
        raise ValueError("Select the ICEGATE port INPRT1 or INDMA1.")
    start = moment(bundle.get("shift_start"))
    horizon = integer(bundle, "horizon_minutes", 1, 4320)
    if bundle.get("operating_scope") != "single_loader_reserved_lots_flat_rate":
        raise ValueError("This solver needs a single loader, reserved feasible lots and a flat tariff.")
    rakes = bundle.get("rakes")
    if not isinstance(rakes, list) or not 1 <= len(rakes) <= 80:
        raise ValueError("Supply between 1 and 80 rake records.")
    outages = bundle.get("loader_outages", [])
    if not isinstance(outages, list) or len(outages) > 80:
        raise ValueError("Supply at most 80 documented loader outages.")
    windows = []
    for row in outages:
        if not isinstance(row, dict):
            raise ValueError("Each outage must be an object.")
        provenance(row)
        begin, end = [
            int((moment(row.get(field)) - start).total_seconds() // 60)
            for field in ("starts_at", "ends_at")
        ]
        if not 0 <= begin < end <= horizon:
            raise ValueError("Each outage needs increasing timestamps within the shift.")
        windows.append((begin, end))
    windows.sort()
    if any(previous[1] > current[0] for previous, current in zip(windows, windows[1:])):
        raise ValueError("Combine overlapping loader outages into one documented window.")
    known = set()
    normalized = []
    for row in rakes:
        if not isinstance(row, dict):
            raise ValueError("Each rake must be an object.")
        provenance(row)
        name = row.get("id")
        if not isinstance(name, str) or not re.fullmatch(r"[\w .-]{1,64}", name) or name in known:
            raise ValueError("Rake identifiers must be unique and at most 64 characters.")
        known.add(name)
        ready, deadline = [int((moment(row.get(key)) - start).total_seconds() // 60)
                           for key in ("ready_at", "free_until")]
        if not (-4320 <= ready < horizon and -4320 <= deadline <= horizon + 4320):
            raise ValueError("Rake timing is outside the supported planning window.")
        duration = integer(row, "load_minutes", 1, horizon)
        wagons = integer(row, "wagons", 1, 500)
        rate = integer(row, "rupees_per_wagon_hour", 0, 100000)
        normalized.append((name, ready, deadline, duration, wagons * rate))
    return normalized, horizon, windows


def run(bundle):
    jobs, horizon, windows = validate(bundle)
    model = cp_model.CpModel()
    intervals, starts, costs = [], [], []
    for name, ready, deadline, duration, hourly in jobs:
        start = model.new_int_var(max(ready, 0), horizon, f"start_{name}")
        finish = model.new_int_var(0, horizon, f"finish_{name}")
        intervals.append(model.new_interval_var(start, duration, finish, name))
        hours = model.new_int_var(0, (horizon + 4320 + 59) // 60, f"hours_{name}")
        model.add(hours * 60 >= finish - deadline)
        starts.append(start)
        costs.append(hourly * hours)
    intervals.extend(
        model.new_fixed_size_interval_var(begin, end - begin, f"outage_{index}")
        for index, (begin, end) in enumerate(windows)
    )
    model.add_no_overlap(intervals)
    model.minimize(sum(costs))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)

    def replay(order):
        rows, cursor = [], 0
        for idx in order:
            name, ready, deadline, duration, hourly = jobs[idx]
            begin = max(cursor, ready)
            for outage_start, outage_end in windows:
                if begin + duration <= outage_start:
                    break
                if begin < outage_end:
                    begin = outage_end
            cursor = begin + duration
            excess = max(0, cursor - deadline)
            rows.append(dict(rake=name, start=begin, release=cursor,
                             excess_minutes=excess, rupees=((excess+59)//60)*hourly))
        return {"rows": rows, "rupees": sum(row["rupees"] for row in rows), "within_horizon": cursor <= horizon}

    fifo = replay(sorted(range(len(jobs)), key=lambda i: (jobs[i][1], i)))
    proposed = None
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        proposed = replay(sorted(range(len(jobs)), key=lambda i: solver.value(starts[i])))
        if fifo["within_horizon"] and fifo["rupees"] < proposed["rupees"]:
            proposed = fifo
    return {"schema": bundle["schema"], "input_sha256": sha256(json.dumps(bundle, sort_keys=True).encode()).hexdigest(),
            "solver_status": solver.status_name(status),
            "loader_outages": [{"start_minute": start, "end_minute": end} for start, end in windows],
            "shift_source": {key: bundle[key] for key in ("source_url", "source_row")},
            "rake_sources": [{key: row[key] for key in ("id", "source_url", "source_row")} for row in bundle["rakes"]],
            "loader_outage_sources": [{key: row[key] for key in ("starts_at", "ends_at", "source_url", "source_row")}
                                      for row in bundle.get("loader_outages", [])], "shift_start": bundle["shift_start"],
            "port_code": bundle["port_code"], "fifo": fifo, "proposed": proposed,
            "source_status": "Publisher-linked inputs supplied by the operator; source contents require independent verification."}
