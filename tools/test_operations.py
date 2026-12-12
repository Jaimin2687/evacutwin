"""Regression checks on toy values for the operational import contract."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "preview"))
from operations import run


def fixture():
    ref = {"source_url": "https://data.gov.in/test", "source_row": "test only"}
    jobs = [{**ref, "id": key, "ready_at": "2026-12-01T08:30+05:30",
             "free_until": "2026-12-01T"+end+"+05:30", "load_minutes": 60, "wagons": 10,
             "rupees_per_wagon_hour": 50} for key, end in [("A","12:00"),("B","10:30")]]
    return {**ref, "schema":"evacutwin.single-loader.v1","port_code":"INPRT1",
            "operating_scope":"single_loader_reserved_lots_flat_rate",
            "shift_start":"2026-12-01T09:00+05:30","horizon_minutes":180,"rakes":jobs}


class ImportTests(unittest.TestCase):
    def test_actual_values(self):
        result = run(fixture())
        self.assertEqual(result["fifo"]["rupees"],500)
        self.assertEqual(result["proposed"]["rupees"],0)
        self.assertEqual(result["proposed"]["rows"][0]["rake"],"B")

    def test_both_policies_honor_outages(self):
        data = fixture()
        outage = dict(source_url=data["source_url"], source_row="test outage",
                      starts_at="2026-12-01T09:45+05:30", ends_at="2026-12-01T10:00+05:30")
        data["loader_outages"] = [outage]
        result = run(data)
        self.assertEqual(result["loader_outages"], [{"start_minute": 45, "end_minute": 60}])
        self.assertEqual(result["loader_outage_sources"], [outage])
        for policy in ["fifo", "proposed"]:
            self.assertEqual(result[policy]["rows"][0]["start"], 60)
        data["loader_outages"].append(outage)
        with self.assertRaises(ValueError):
            run(data)

    def test_infeasible(self):
        data = fixture()
        data["horizon_minutes"] = 90
        self.assertIsNone(run(data)["proposed"])

    def test_rejects_missing_or_untrusted_source(self):
        for key, value in [("source_url","https://data.gov.in.invalid.test/file"),
                           ("wagons",True),("id","A"),("source_row",""),("ready_at","2026-01-01T09:00")]:
            data = fixture()
            data["rakes"][1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                run(data)

if __name__ == "__main__":
    unittest.main()
