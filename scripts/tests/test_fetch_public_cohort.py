import json
from unittest.mock import patch
import unittest

from scripts import fetch_public_cohort as cohort


class PublicCohortFetcherTests(unittest.TestCase):
    def test_tle_epoch_uses_fixed_width_day_and_year_pivot(self):
        self.assertEqual(
            cohort.tle_epoch("1 25544U 98067A   24012.50000000"),
            cohort.datetime(2024, 1, 12, 12, tzinfo=cohort.timezone.utc),
        )
        self.assertEqual(
            cohort.tle_epoch("1 25544U 98067A   57001.00000000"),
            cohort.datetime(1957, 1, 1, tzinfo=cohort.timezone.utc),
        )

    def test_tle_coverage_reports_observed_bounds_and_rejects_other_catalog_ids(self):
        records = [
            "ISS\n1 25544U 98067A   24012.50000000\n2 25544",
            "ISS\n1 25544U 98067A   24015.00000000\n2 25544",
        ]
        coverage = cohort.tle_coverage(25544, records)
        self.assertEqual(coverage["records"], 2)
        self.assertEqual(coverage["first_epoch_utc"], "2024-01-12T12:00:00+00:00")
        self.assertEqual(coverage["last_epoch_utc"], "2024-01-15T00:00:00+00:00")
        with self.assertRaisesRegex(ValueError, "requested NORAD ID"):
            cohort.tle_coverage(25544, [records[0].replace("25544", "20580")])

    def test_tle_epoch_rejects_invalid_day(self):
        with self.assertRaisesRegex(ValueError, "outside its valid year"):
            cohort.tle_epoch("1 25544U 98067A   240367.00000000")

    def test_fetch_uses_only_https_on_allowlisted_hosts(self):
        with self.assertRaisesRegex(RuntimeError, "configured HTTPS data sources"):
            cohort.fetch("file:///etc/passwd")
        with self.assertRaisesRegex(RuntimeError, "configured HTTPS data sources"):
            cohort.fetch("https://attacker.example/data")
        with self.assertRaisesRegex(RuntimeError, "non-standard HTTPS port"):
            cohort.fetch("https://satdb.ethz.ch:8443/data")

    @patch.object(cohort.http.client, "HTTPSConnection")
    def test_fetch_stops_on_non_200_and_closes_connection(self, connection_factory):
        connection = connection_factory.return_value
        connection.getresponse.return_value.status = 302

        with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
            cohort.fetch("https://satdb.ethz.ch/api/satellitedata/")

        connection.close.assert_called_once_with()

    @patch.object(cohort, "fetch")
    def test_tle_pages_are_followed_only_on_the_eth_host(self, fetch):
        fetch.side_effect = [
            json.dumps({
                "results": [{"norad_str": "ISS (ZARYA)\n1 25544U 98067A\n2 25544 51.6"}],
                "next": "https://satdb.ethz.ch/api/satellitedata/?page=2",
            }).encode(),
            json.dumps({
                "results": [{"norad_str": "HST\n1 20580U 90037B\n2 20580 28.5"}],
                "next": None,
            }).encode(),
        ]

        records = cohort.fetch_tle_records(25544, "2024-01-01", "2025-01-01")

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].splitlines()[0], "ISS (ZARYA)")
        self.assertEqual(fetch.call_count, 2)

    @patch.object(cohort, "fetch")
    def test_rejects_pagination_outside_eth_host(self, fetch):
        fetch.return_value = json.dumps({"results": [], "next": "https://attacker.example/steal"}).encode()
        with self.assertRaisesRegex(RuntimeError, "outside satdb.ethz.ch"):
            cohort.fetch_tle_records(25544, "2024-01-01", "2025-01-01")
        self.assertEqual(fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
