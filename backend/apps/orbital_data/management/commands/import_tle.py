"""Import a local two-line element catalog into the validated observation table."""

import hashlib
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q

from apps.satellites.models import Satellite

from ...models import TLEObservation
from ...tle import TLEValidationError, parse_tle


def iter_tle_pairs(lines):
    """Yield (start_line, line1, line2) or (start_line, error, None) entries."""
    pending = None
    for line_number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("1 "):
            if pending is not None:
                yield pending[0], "TLE line 1 is missing its matching line 2.", None
            pending = (line_number, line)
        elif line.startswith("2 "):
            if pending is None:
                yield line_number, "TLE line 2 has no preceding line 1.", None
            else:
                yield pending[0], pending[1], line
                pending = None
        elif pending is not None:
            yield pending[0], "TLE line 1 is followed by a name or unrelated line before line 2.", None
            pending = None
        # Non-TLE lines are optional satellite names or catalog comments.
    if pending is not None:
        yield pending[0], "TLE line 1 is missing its matching line 2.", None


class Command(BaseCommand):
    help = "Validate and import a local 2-line or 3-line TLE catalog."

    def add_arguments(self, parser):
        parser.add_argument("input", type=Path, help="Path to the raw TLE text file.")
        parser.add_argument("--source", default="CelesTrak", help="Source label stored with each observation.")
        parser.add_argument("--source-reference", default="", help="URL or archive reference for this source file.")
        parser.add_argument(
            "--create-missing-satellites",
            action="store_true",
            help="Create payload catalog records from 3-line TLE names for unknown NORAD IDs.",
        )
        parser.add_argument("--dry-run", action="store_true", help="Validate and report without writing observations.")

    def handle(self, *args, **options):
        path = options["input"]
        source = options["source"].strip()
        source_reference = options["source_reference"].strip()
        if not source or len(source) > 32:
            raise CommandError("--source must contain 1 to 32 characters.")
        if len(source_reference) > 500:
            raise CommandError("--source-reference must contain at most 500 characters.")
        if source_reference:
            try:
                URLValidator()(source_reference)
            except ValidationError as exc:
                raise CommandError("--source-reference must be a valid URL.") from exc
        if not path.is_file():
            raise CommandError(f"Input file does not exist: {path}")

        raw_bytes = path.read_bytes()
        try:
            text = raw_bytes.decode("ascii")
        except UnicodeDecodeError as exc:
            raise CommandError("TLE input must be an ASCII text file.") from exc

        raw_lines = text.splitlines()
        parsed_rows = []
        names_by_catalog_id = {}
        errors = []
        seen_input = set()
        counts = {"records": 0, "ready": 0, "imported": 0, "duplicates": 0, "unknown_satellites": 0, "malformed": 0}
        for line_number, first, second in iter_tle_pairs(text.splitlines()):
            counts["records"] += 1
            if second is None:
                counts["malformed"] += 1
                errors.append(f"line {line_number}: {first}")
                continue
            try:
                parsed = parse_tle(first, second)
            except TLEValidationError as exc:
                counts["malformed"] += 1
                errors.append(f"line {line_number}: {exc}")
                continue
            key = (parsed["norad_catalog_id"], parsed["epoch"])
            name_line = raw_lines[line_number - 2].strip() if line_number >= 2 else ""
            if name_line.startswith(("1 ", "2 ")):
                name_line = ""
            if name_line:
                names_by_catalog_id.setdefault(parsed["norad_catalog_id"], name_line[:128])
            if key in seen_input:
                counts["duplicates"] += 1
                continue
            seen_input.add(key)
            parsed_rows.append((key, first, second, parsed))
        if counts["records"] == 0:
            raise CommandError("Input contains no TLE line pairs.")

        satellite_ids = {row[0][0] for row in parsed_rows}
        satellites = {
            satellite.norad_catalog_id: satellite
            for satellite in Satellite.objects.filter(norad_catalog_id__in=satellite_ids)
        }
        missing_satellite_ids = satellite_ids - set(satellites)
        counts["satellites_created"] = 0
        if options["create_missing_satellites"]:
            if options["dry_run"]:
                counts["satellites_to_create"] = len(missing_satellite_ids)
            else:
                rows_by_catalog_id = {}
                for key, line1, _line2, parsed in parsed_rows:
                    rows_by_catalog_id.setdefault(key[0], (line1, parsed))
                with transaction.atomic():
                    for norad_id in sorted(missing_satellite_ids):
                        line1, _parsed = rows_by_catalog_id[norad_id]
                        designator = self.international_designator(line1)
                        if designator and Satellite.objects.filter(
                            international_designator__iexact=designator
                        ).exists():
                            designator = ""
                        satellite, created = Satellite.objects.get_or_create(
                            norad_catalog_id=norad_id,
                            defaults={
                                "name": names_by_catalog_id.get(norad_id, f"NORAD {norad_id}"),
                                "international_designator": designator,
                                "object_type": Satellite.ObjectType.PAYLOAD,
                            },
                        )
                        satellites[norad_id] = satellite
                        counts["satellites_created"] += int(created)

        import_rows = []
        existing = set(
            TLEObservation.objects.filter(
                satellite__norad_catalog_id__in=satellite_ids,
                epoch__in=[row[0][1] for row in parsed_rows],
            ).values_list("satellite__norad_catalog_id", "epoch")
        ) if parsed_rows else set()
        for key, line1, line2, parsed in parsed_rows:
            satellite = satellites.get(key[0])
            if satellite is None:
                if options["create_missing_satellites"] and options["dry_run"]:
                    counts["ready"] += 1
                    continue
                counts["unknown_satellites"] += 1
                errors.append(f"NORAD {key[0]} at {key[1].isoformat()}: no satellite catalog entry; skipped.")
                continue
            if key in existing:
                counts["duplicates"] += 1
                continue
            existing.add(key)
            counts["ready"] += 1
            import_rows.append(TLEObservation(
                satellite=satellite,
                epoch=parsed["epoch"],
                line1=line1,
                line2=line2,
                source=source,
                source_reference=source_reference,
                inclination_deg=parsed["inclination_deg"],
                raan_deg=parsed["raan_deg"],
                eccentricity=parsed["eccentricity"],
                argument_of_perigee_deg=parsed["argument_of_perigee_deg"],
                mean_anomaly_deg=parsed["mean_anomaly_deg"],
                mean_motion_rev_per_day=parsed["mean_motion_rev_per_day"],
                bstar=parsed["bstar"],
                semi_major_axis_km=parsed["semi_major_axis_km"],
                approximate_altitude_km=parsed["approximate_altitude_km"],
            ))

        if not options["dry_run"] and import_rows:
            with transaction.atomic():
                for start in range(0, len(import_rows), 500):
                    batch = import_rows[start:start + 500]
                    TLEObservation.objects.bulk_create(batch, batch_size=500, ignore_conflicts=True)
                    imported_keys = Q()
                    for row in batch:
                        imported_keys |= Q(satellite_id=row.satellite_id, epoch=row.epoch)
                    counts["imported"] += TLEObservation.objects.filter(
                        imported_keys,
                        source=source,
                        source_reference=source_reference,
                    ).count()

        digest = hashlib.sha256(raw_bytes).hexdigest()
        summary = ", ".join(f"{name}={value}" for name, value in counts.items())
        mode = "dry run" if options["dry_run"] else "import"
        self.stdout.write(f"TLE {mode} complete: {summary}, sha256={digest}")
        for error in errors:
            self.stderr.write(self.style.WARNING(error))

    @staticmethod
    def international_designator(line1):
        raw = line1[9:17].strip()
        if len(raw) < 5 or not raw[:5].isdigit():
            return ""
        year = int(raw[:2])
        year += 2000 if year < 57 else 1900
        return f"{year:04d}-{int(raw[2:5]):03d}{raw[5:].strip()}"
