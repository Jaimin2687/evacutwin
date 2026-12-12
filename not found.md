# EvacuTwin data handoff for Neev

The Talcher–Paradip planner can validate an imported shift, compare FIFO with a proposed single-loader schedule, and export the result. The portal sources checked so far support corridor analysis. We still need one real siding shift to run the dispatch comparison.

## Data we found

| Verified source | What we have | Level of detail |
|---|---|---|
| ICEGATE / CBIC live locations | Eight Odisha customs locations, including Paradip (`INPRT1`) and Dhamra (`INDMA1`), with source rows | Location identity. [Repository extract](official_data/odisha_locations.json) |
| IWAI National Waterway 5 project page | Two planned development phases of 212 km and 120 km | Planned waterway alignment. [Repository extract](official_data/nw5.json) |
| IWAI monthly cargo statement | NW-5 handled 18,247 tonnes in October 2023 and 8,859 tonnes in October 2024 | Whole-waterway, all-cargo monthly totals. [Repository extract](official_data/nw5_traffic.json) |

The [signed-in DigiTwin catalogue](https://digitwingrandchallenge.nldsl.in/portal/data-sources) lists the source directories and reports above. We did not find a Talcher rake-level download in the material we could access. **Koyla Shakti and ULIP/FOIS are leads for approved access.** The public pages describe their capabilities, and we have yet to receive an operating export. [Koyla Shakti](https://koylashakti.coal.gov.in/) · [ULIP](https://goulip.in/) · [ULIP access process](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=1864095&lang=2&reg=48)

## Still needed

| Priority | Ask for | Likely data owner or access route |
|---|---|---|
| First real run | One completed shift from one Talcher coal siding serving Paradip or Dhamra. Include siding and destination IDs, shift start and end, pseudonymous rake ID, wagon count, ready or placement time, free-time deadline, and actual loading start and release. Use timestamps with time zone. Supply measured or approved loading minutes per rake, documented loader outages, and the applicable whole-group tariff in ₹ per wagon-hour. | Ask NLDSL to route to the MCL siding operator and the railway/FOIS data owner. |
| Validate the result | One or more other completed shifts, actual detention billed per rake in ₹, rate circular and effective dates, applicable exceptions or slabs, and the source record for each value. | Siding operations and railway commercial teams. |
| Extend to the full corridor | Timestamped silo and lot inventory in tonnes by grade, target tonnes and grade per rake, track/loader availability and rates, transit and port arrival logs, yard capacity in tonnes, and berth or unloading windows. | MCL operations, railway/FOIS data owner, and relevant port authority. |

A de-identified CSV plus a field dictionary and units is sufficient for intake. Preserve linkage between rakes, events and bills. The current importer handles one loader, pre-reserved lots, documented outages, and a flat tariff. Graded tariffs and multiple resources would need an extension before they can be modeled. If a sandbox or dataset is simulated, ask for that status in writing so we can label it correctly. [Run instructions and scope](README.md)

## Email starter

**To** support.digitaltwingc@nldsl.in

**Subject** Beyond_Logic — historical Talcher siding data for EvacuTwin

> Hello NLDSL Challenge Support,
>
> Our Beyond_Logic EvacuTwin project models coal dispatch between Talcher and Paradip. Could you provide an approved anonymized export of one completed shift at a Talcher siding serving Paradip or Dhamra, or connect us to the data owner? We need pseudonymous rake IDs, wagon counts, placement and release timestamps with time zone, loading durations, loader outages, and applicable free-time and detention rules. Actual detention charges, where shareable, would let us reconcile our calculations.
>
> CSV with field definitions and units is sufficient. If the extract is available through ULIP/FOIS, Koyla Shakti, or a participant sandbox, please share the approved access process and whether the records are historical or simulated.
