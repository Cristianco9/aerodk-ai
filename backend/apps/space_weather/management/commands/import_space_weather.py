"""Import observed daily F10.7 and Ap averages from the CelesTrak CSV format."""

import csv
import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q

from ...models import DailySpaceWeather


REQUIRED_COLUMNS = {"DATE", "AP_AVG", "F10.7_OBS", "F10.7_DATA_TYPE"}


class Command(BaseCommand):
    help = "Validate and import observed daily space weather from a CelesTrak CSV file."

    def add_arguments(self, parser):
        parser.add_argument("input", type=Path, help="Path to the raw CelesTrak Space Weather CSV file.")
        parser.add_argument("--source", default="CelesTrak SW CSV", help="Source label stored with each row.")
        parser.add_argument(
            "--source-reference",
            default="https://celestrak.org/SpaceData/SW-Last5Years.csv",
            help="URL or archive reference for the source file.",
        )
        parser.add_argument("--from-date", help="Include rows on or after YYYY-MM-DD.")
        parser.add_argument("--through-date", help="Include rows on or before YYYY-MM-DD.")
        parser.add_argument("--dry-run", action="store_true", help="Validate and report without writing records.")

    def handle(self, *args, **options):
        path = options["input"]
        source = options["source"].strip()
        source_reference = options["source_reference"].strip()
        if not source or len(source) > 64:
            raise CommandError("--source must contain 1 to 64 characters.")
        if len(source_reference) > 500:
            raise CommandError("--source-reference must contain at most 500 characters.")
        if source_reference:
            try:
                URLValidator()(source_reference)
            except ValidationError as exc:
                raise CommandError("--source-reference must be a valid URL.") from exc
        start_date = self.parse_option_date(options["from_date"], "--from-date")
        end_date = self.parse_option_date(options["through_date"], "--through-date")
        if start_date and end_date and start_date > end_date:
            raise CommandError("--from-date must be on or before --through-date.")
        if not path.is_file():
            raise CommandError(f"Input file does not exist: {path}")

        raw_bytes = path.read_bytes()
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise CommandError("Space weather CSV must be UTF-8 text.") from exc
        reader = csv.DictReader(text.splitlines())
        columns = set(reader.fieldnames or [])
        missing_columns = REQUIRED_COLUMNS - columns
        if missing_columns:
            raise CommandError(f"CSV is missing required columns: {', '.join(sorted(missing_columns))}.")

        counts = {
            "records": 0,
            "ready": 0,
            "imported": 0,
            "duplicates": 0,
            "non_observed": 0,
            "missing_values": 0,
            "malformed": 0,
        }
        parsed_rows = []
        seen_dates = set()
        errors = []
        for line_number, row in enumerate(reader, 2):
            if not row or not any(value and value.strip() for value in row.values() if isinstance(value, str)):
                continue
            counts["records"] += 1
            try:
                observation_date = date.fromisoformat(row["DATE"].strip())
            except (AttributeError, ValueError):
                counts["malformed"] += 1
                errors.append(f"line {line_number}: DATE must use YYYY-MM-DD.")
                continue
            if start_date and observation_date < start_date or end_date and observation_date > end_date:
                continue
            if row["F10.7_DATA_TYPE"].strip().upper() != "OBS":
                counts["non_observed"] += 1
                continue
            flux_text = (row.get("F10.7_OBS") or "").strip()
            ap_text = (row.get("AP_AVG") or "").strip()
            if not flux_text or not ap_text:
                counts["missing_values"] += 1
                continue
            try:
                f107 = Decimal(flux_text)
                ap_average = Decimal(ap_text)
            except InvalidOperation:
                counts["malformed"] += 1
                errors.append(f"line {line_number}: F10.7_OBS and AP_AVG must be decimal numbers.")
                continue
            if (
                not f107.is_finite()
                or not ap_average.is_finite()
                or f107 <= 0
                or f107 > Decimal("99999.99")
                or f107.as_tuple().exponent < -2
                or not 0 <= ap_average <= 400
                or ap_average.as_tuple().exponent < -1
            ):
                counts["malformed"] += 1
                errors.append(f"line {line_number}: F10.7_OBS or AP_AVG is outside the supported source range/precision.")
                continue
            if observation_date in seen_dates:
                counts["duplicates"] += 1
                continue
            seen_dates.add(observation_date)
            parsed_rows.append((observation_date, f107, ap_average))

        if counts["records"] == 0:
            raise CommandError("Input contains no data rows.")

        existing_dates = set(DailySpaceWeather.objects.filter(
            observation_date__in=[row[0] for row in parsed_rows],
            source=source,
        ).values_list("observation_date", flat=True)) if parsed_rows else set()
        import_rows = []
        for observation_date, f107, ap_average in parsed_rows:
            if observation_date in existing_dates:
                counts["duplicates"] += 1
                continue
            existing_dates.add(observation_date)
            counts["ready"] += 1
            import_rows.append(DailySpaceWeather(
                observation_date=observation_date,
                f107_sfu=f107,
                ap_index=ap_average,
                source=source,
                source_reference=source_reference,
            ))

        if not options["dry_run"] and import_rows:
            with transaction.atomic():
                for start in range(0, len(import_rows), 500):
                    batch = import_rows[start:start + 500]
                    DailySpaceWeather.objects.bulk_create(batch, batch_size=500, ignore_conflicts=True)
                    dates = [row.observation_date for row in batch]
                    counts["imported"] += DailySpaceWeather.objects.filter(
                        observation_date__in=dates,
                        source=source,
                        source_reference=source_reference,
                    ).count()

        digest = hashlib.sha256(raw_bytes).hexdigest()
        summary = ", ".join(f"{name}={value}" for name, value in counts.items())
        mode = "dry run" if options["dry_run"] else "import"
        self.stdout.write(f"Space weather {mode} complete: {summary}, sha256={digest}")
        for error in errors:
            self.stderr.write(self.style.WARNING(error))

    @staticmethod
    def parse_option_date(value, option):
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise CommandError(f"{option} must use YYYY-MM-DD.") from exc
