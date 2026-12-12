# EvacuTwin

An operations digital twin for coal rake loading and evacuation on the MCL Talcher–Paradip corridor, developed from the Beyond_Logic concept note for the NLDSL DigiTwin Grand Challenge.

The prototype will replay siding operations, compare first-come-first-served scheduling with a constraint-based plan, and let a planner approve a versioned schedule. Start with the [implementation task](implementation-issue.md). The [original concept note](Beyond_Logic_27Nov2026_DigiTwin.pdf) and its [searchable transcript](concept-note-transcript.txt) record the proposal.

## Run the dispatch preview

From this directory, use Python 3.13 to create a virtual environment and start the local server.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python preview/server.py --port 8721
```

Open [portal observations](http://127.0.0.1:8721) to inspect dated records or import a documented shift. Open the [synthetic demo](http://127.0.0.1:8721/demo) to compare the two-rake FIFO and optimized schedules, select a slowdown, then approve the new schedule. SQLite stores the shift version and approval across reloads. To start an independent shift, pass `--db` with a new database file path.

## Verify the fixture

```sh
.venv/bin/python tools/verify_demurrage_fixture.py
```

In the normal shift, FIFO releases rake B 30 minutes after its deadline. The fixture charges one hour at ₹150 for each of its 59 wagons, yielding ₹8,850 of modeled exposure. CP-SAT schedules B first and a SimPy replay releases both rakes within their deadlines. The script checks both results.

The operating scenario is a synthetic test fixture. The published location dataset comes from the ICEGATE / CBIC entry under DigiTwin in the [participant catalogue](https://digitwingrandchallenge.nldsl.in/portal/data-sources). The [port records](official_data/port_locations.json) preserve the source row and file checksum. Run `python3 tools/fetch_public_report.py` to reproduce the source download. Operational validation requires portal-listed inputs for the modeled quantities.

## Portal-backed corridor view

The default view calculates 332 km of planned development from IWAI’s published 212 km and 120 km phases of National Waterway 5. ICEGATE supplies the port codes. Those sources describe infrastructure and locations. An operational optimization run requires siding-level event logs, wagon and stock data, resource calendars and applicable charge rules. The [monthly all-cargo observations](official_data/nw5_traffic.json) give a whole-waterway October year-over-year decline of 9,388 tonnes (51.4%). Both calendar months are historical. They cannot identify a particular rake, commodity or coal evacuation flow.

| Operational input | Minimum fields and units | Why the model needs it |
|---|---|---|
| Rake movements | Rake and siding identifiers, event type, timestamp with timezone, wagons per rake | Establish the sequence and the detention clock |
| Coal inventory and requirements | Lot and silo identifiers, tonnes, grade or calorific value, observation time | Keep assignments feasible and preserve lot provenance |
| Rail and port constraints | Track and loader calendars, tonnes per hour, outages, stockyard capacity in tonnes, berth windows and confirmed rail transit times | Prevent double allocation and overloading |
| Charge rules and validation records | Free minutes by siding and wagon type, tariff in rupees per wagon-hour, effective dates, observed invoices in rupees | Price the approved plan and validate estimated exposure |

The published National Waterway 5 phases describe a planned waterway. They provide neither an operating rail distance nor a travel-time calibration. The observed JSON is available from `/api/observed` for inspection and handoff.


## Portal-only operation

The default route calculates category totals and checks the corridor destinations against the Odisha entries in the December 2022 ICEGATE directory. Every location retains its source row and effective date. Public location codes establish identity. They do not establish current throughput, linked railway capacity or availability of any rake.

Upload a JSON file in the documented format on the portal page, or POST it to `/api/portal/plan`. Required fields are validated before dispatch calculation. Each documented shift and rake must link to a supported portal publisher and identify a row or rule. The local application reads the supplied values and never fetches operator-entered URLs. A permitted publisher URL establishes attribution only; an operator must verify each source actually supports the submitted value. The solver schedules a single shared loader with pre-reserved stock, known eligibility, observed ready times, durations, deadlines and applicable flat rates. Results include the normalized input checksum, solver status, both release sequences, minutes relative to shift start, projected exposure and horizon feasibility. The run is ephemeral. Use `.venv/bin/python tools/test_operations.py` to check rounding, ordering, invalid submissions and infeasibility.

### Operating gaps

The public extracts contain no Talcher rake positions, placements, free-time clocks, track slots, wagon classes, coal lot mass or grades, calibrated loader rates, stock arrivals, or port berth/yard calendars. A production plan needs source access for these inputs, checks against billed tariffs, and actual release and detention records for holdout validation. The single-loader solver omits variable/graded penalties, multiple loading points, stock blending, interlocking constraints, live telemetry, grade loss, time-dependent port availability and network transit congestion. The simulated route supports approval against a local revision. Source-linked plans are advisory comparisons only. Authentication, live adapters, a physical silo sensor, multi-site operation and the proposed shadow-mode pilot remain outstanding.

Supply `loader_outages` as an array of source-linked windows with `starts_at` and `ends_at`. Omit the array or supply an empty array for a shift with no loader outages. Windows must use whole-minute timestamps within the shift and cannot overlap. Both policies use the same unavailable periods. The portal page can download the comparison with its source references and input checksum.
