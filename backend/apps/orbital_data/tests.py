from io import StringIO
from pathlib import Path
import tempfile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient
from apps.orbital_data.models import TLEObservation

from apps.satellites.models import Satellite
from .tle import TLEValidationError, parse_tle


def tle_checksum(line):
    return str(sum(int(char) if char.isdigit() else char == "-" for char in line[:68]) % 10)


def valid_tle():
    line1 = "1 25544U 98067A   24001.50000000  .00016717  00000+0  30115-3 0  9990"
    line2 = "2 25544  51.6400  20.0000 0005000  30.0000  40.0000 15.50000000432100"
    line1 = line1[:68] + tle_checksum(line1)
    line2 = line2[:68] + tle_checksum(line2)
    return line1, line2


class TLEParserTests(TestCase):
    def test_parses_epoch_elements_and_approximate_semi_major_axis(self):
        line1, line2 = valid_tle()
        parsed = parse_tle(line1, line2)

        self.assertEqual(parsed["norad_catalog_id"], 25544)
        self.assertEqual(parsed["epoch"].isoformat(), "2024-01-01T12:00:00+00:00")
        self.assertAlmostEqual(parsed["eccentricity"], 0.0005)
        self.assertGreater(parsed["semi_major_axis_km"], 6500)
        self.assertGreater(parsed["approximate_altitude_km"], 100)

    def test_rejects_bad_checksum_and_catalog_mismatch(self):
        line1, line2 = valid_tle()
        with self.assertRaises(TLEValidationError):
            parse_tle(line1[:-1] + str((int(line1[-1]) + 1) % 10), line2)
        mismatched = "2 99999" + line2[7:]
        mismatched = mismatched[:68] + tle_checksum(mismatched)
        with self.assertRaises(TLEValidationError):
            parse_tle(line1, mismatched)


class TLEObservationApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.member = User.objects.create_user(username="member", password="test-password")
        self.staff = User.objects.create_user(username="operator", password="test-password", is_staff=True)
        self.satellite = Satellite.objects.create(norad_catalog_id=25544, name="ISS")
        self.line1, self.line2 = valid_tle()
        self.payload = {"satellite": self.satellite.pk, "line1": self.line1, "line2": self.line2, "source": "test"}

    def test_catalog_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/v1/orbital-data/").status_code, 401)

    def test_staff_can_create_and_authenticated_user_can_read_derived_record(self):
        staff_client = APIClient()
        staff_client.force_authenticate(self.staff)
        created = staff_client.post("/api/v1/orbital-data/", self.payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertAlmostEqual(created.data["eccentricity"], 0.0005)
        self.assertGreater(created.data["semi_major_axis_km"], 6500)

        client = APIClient()
        client.force_authenticate(self.member)
        listed = client.get("/api/v1/orbital-data/?satellite={}".format(self.satellite.pk))
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 1)

    def test_member_cannot_import_and_invalid_records_are_rejected(self):
        client = APIClient()
        client.force_authenticate(self.member)
        self.assertEqual(client.post("/api/v1/orbital-data/", self.payload, format="json").status_code, 403)

        staff_client = APIClient()
        staff_client.force_authenticate(self.staff)
        mismatch = {
            **self.payload,
            "line1": "1 25545" + self.line1[7:],
            "line2": "2 25545" + self.line2[7:],
        }
        mismatch["line1"] = mismatch["line1"][:68] + tle_checksum(mismatch["line1"])
        mismatch["line2"] = mismatch["line2"][:68] + tle_checksum(mismatch["line2"])
        response = staff_client.post("/api/v1/orbital-data/", mismatch, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("satellite", response.data["error"]["details"])

    def test_duplicate_satellite_epoch_is_rejected(self):
        client = APIClient()
        client.force_authenticate(self.staff)
        first = client.post("/api/v1/orbital-data/", self.payload, format="json")
        duplicate = client.post("/api/v1/orbital-data/", self.payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(duplicate.status_code, 400)


class TLEImportCommandTests(TestCase):
    def setUp(self):
        self.satellite = Satellite.objects.create(norad_catalog_id=25544, name="ISS")
        self.line1, self.line2 = valid_tle()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "catalog.tle"

    def run_import(self, *args):
        output = StringIO()
        call_command("import_tle", str(self.path), *args, stdout=output)
        return output.getvalue()

    def test_imports_named_tle_records_and_skips_repeated_epochs(self):
        self.path.write_text(
            f"ISS (ZARYA)\n{self.line1}\n{self.line2}\n\n{self.line1}\n{self.line2}\n",
            encoding="ascii",
        )
        output = self.run_import("--source", "CelesTrak", "--source-reference", "https://celestrak.org/")

        self.assertIn("records=2, ready=1, imported=1, duplicates=1", output)
        observation = TLEObservation.objects.get()
        self.assertEqual(observation.satellite, self.satellite)
        self.assertEqual(observation.source, "CelesTrak")
        self.assertEqual(observation.source_reference, "https://celestrak.org/")

        repeated = self.run_import()
        self.assertIn("imported=0, duplicates=2", repeated)
        self.assertEqual(TLEObservation.objects.count(), 1)

    def test_dry_run_reports_validation_without_persisting(self):
        self.path.write_text(f"{self.line1}\n{self.line2}\n", encoding="ascii")
        output = self.run_import("--dry-run")

        self.assertIn("TLE dry run complete: records=1, ready=1, imported=0", output)
        self.assertEqual(TLEObservation.objects.count(), 0)

    def test_import_reports_unknown_satellites_and_malformed_pairs(self):
        unknown1 = "1 25545" + self.line1[7:]
        unknown2 = "2 25545" + self.line2[7:]
        unknown1 = unknown1[:68] + tle_checksum(unknown1)
        unknown2 = unknown2[:68] + tle_checksum(unknown2)
        malformed = self.line1[:68] + str((int(self.line1[-1]) + 1) % 10)
        self.path.write_text(
            f"{unknown1}\n{unknown2}\n{malformed}\n{self.line2}\n",
            encoding="ascii",
        )
        output = StringIO()
        errors = StringIO()
        call_command("import_tle", str(self.path), stdout=output, stderr=errors)

        self.assertIn("unknown_satellites=1, malformed=1", output.getvalue())
        self.assertIn("no satellite catalog entry", errors.getvalue())
        self.assertEqual(TLEObservation.objects.count(), 0)

    def test_opt_in_catalog_creation_uses_three_line_names_and_designators(self):
        unknown1 = "1 25545" + self.line1[7:]
        unknown2 = "2 25545" + self.line2[7:]
        unknown1 = unknown1[:68] + tle_checksum(unknown1)
        unknown2 = unknown2[:68] + tle_checksum(unknown2)
        self.path.write_text(f"Research CubeSat\n{unknown1}\n{unknown2}\n", encoding="ascii")

        output = self.run_import("--create-missing-satellites")

        self.assertIn("satellites_created=1", output)
        satellite = Satellite.objects.get(norad_catalog_id=25545)
        self.assertEqual(satellite.name, "Research CubeSat")
        self.assertEqual(satellite.international_designator, "1998-067A")
        self.assertEqual(TLEObservation.objects.get().satellite, satellite)

    def test_dry_run_reports_catalog_creation_without_persisting(self):
        unknown1 = "1 25545" + self.line1[7:]
        unknown2 = "2 25545" + self.line2[7:]
        unknown1 = unknown1[:68] + tle_checksum(unknown1)
        unknown2 = unknown2[:68] + tle_checksum(unknown2)
        self.path.write_text(f"Research CubeSat\n{unknown1}\n{unknown2}\n", encoding="ascii")

        output = self.run_import("--create-missing-satellites", "--dry-run")

        self.assertIn("satellites_to_create=1", output)
        self.assertEqual(Satellite.objects.filter(norad_catalog_id=25545).count(), 0)
        self.assertEqual(TLEObservation.objects.count(), 0)
