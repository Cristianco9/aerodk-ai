#!/usr/bin/env python3
"""Fetch a small historical TLE cohort and matching CelesTrak weather archive."""

import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
from pathlib import Path
import time
from urllib.parse import urlencode, urlparse, urlunparse

TLE_API = "https://satdb.ethz.ch/api/satellitedata/"
WEATHER_URL = "https://celestrak.org/SpaceData/SW-Last5Years.csv"
DEFAULT_NORAD_IDS = (
    25544, 20580, 27424, 25994, 25338, 28654, 33591, 37849, 43013, 54234,
    39084, 40697, 42063, 39634, 41240, 29108, 28376, 43613, 43476, 43477,
)
USER_AGENT = "AeroDK-AI-research/1.0 (public historical data cohort)"


def fetch(url: str) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"satdb.ethz.ch", "celestrak.org"}:
        raise RuntimeError("Refusing to connect outside the two configured HTTPS data sources.")
    if parsed.port not in {None, 443}:
        raise RuntimeError("Refusing a non-standard HTTPS port.")
    path = urlunparse(("", "", parsed.path or "/", parsed.params, parsed.query, ""))
    connection = http.client.HTTPSConnection(parsed.hostname, 443, timeout=60)
    try:
        connection.request("GET", path, headers={"User-Agent": USER_AGENT})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Source returned HTTP {response.status}; stop and investigate before retrying.")
        return response.read()
    finally:
        connection.close()


def fetch_tle_records(norad_id: int, start: str, end: str) -> list[str]:
    params = urlencode({
        "norad-id": norad_id,
        "start-datetime": datetime.fromisoformat(start).strftime("%Y%m%dT0000"),
        "end-datetime": datetime.fromisoformat(end).strftime("%Y%m%dT0000"),
        "before": 0,
        "after": 0,
        "without-frequency-data": "True",
    })
    url = f"{TLE_API}?{params}"
    blocks = []
    while url:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "satdb.ethz.ch":
            raise RuntimeError("The TLE API returned a pagination URL outside satdb.ethz.ch.")
        page = json.loads(fetch(url))
        for item in page.get("results", []):
            raw = item.get("norad_str", "").strip()
            lines = [line.strip() for line in raw.splitlines() if line.strip()]
            if any(line.startswith("1 ") for line in lines) and any(line.startswith("2 ") for line in lines):
                blocks.append("\n".join(lines))
        url = page.get("next")
    return blocks


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", default="2024-01-01", help="Inclusive UTC date (YYYY-MM-DD).")
    parser.add_argument("--end-date", default="2025-01-01", help="Exclusive UTC date (YYYY-MM-DD).")
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--overwrite", action="store_true", help="Replace files from an earlier fetch.")
    options = parser.parse_args()
    start = datetime.fromisoformat(options.start_date).date()
    end = datetime.fromisoformat(options.end_date).date()
    if start >= end:
        parser.error("--start-date must be earlier than --end-date")

    options.output_dir.mkdir(parents=True, exist_ok=True)
    tle_path = options.output_dir / f"tle-{start.isoformat()}-to-{end.isoformat()}.txt"
    weather_path = options.output_dir / "SW-Last5Years.csv"
    manifest_path = options.output_dir / "public-cohort-manifest.json"
    destinations = (tle_path, weather_path, manifest_path)
    if not options.overwrite and any(path.exists() for path in destinations):
        parser.error("Output exists; choose a fresh directory or pass --overwrite after review.")

    tle_blocks = []
    records_by_satellite = {}
    for norad_id in DEFAULT_NORAD_IDS:
        blocks = fetch_tle_records(norad_id, start.isoformat(), end.isoformat())
        records_by_satellite[str(norad_id)] = len(blocks)
        tle_blocks.extend(blocks)
        time.sleep(0.5)
    if not tle_blocks:
        raise RuntimeError("No TLE records were returned; no files were written.")

    tle_bytes = ("\n".join(tle_blocks) + "\n").encode("ascii")
    weather_bytes = fetch(WEATHER_URL)
    if not weather_bytes.startswith(b"DATE,"):
        raise RuntimeError("CelesTrak weather response did not have the expected CSV header; no files were written.")

    tle_path.write_bytes(tle_bytes)
    weather_path.write_bytes(weather_bytes)
    manifest = {
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "period_start_inclusive": start.isoformat(),
        "period_end_exclusive": end.isoformat(),
        "tle_source": "ETH Zurich Satellite Database public API (archived TLEs sourced from CelesTrak)",
        "tle_api": TLE_API,
        "norad_ids": list(DEFAULT_NORAD_IDS),
        "tle_records_by_norad_id": records_by_satellite,
        "tle_file": {"path": tle_path.name, "bytes": len(tle_bytes), "sha256": sha256(tle_bytes)},
        "space_weather_source": WEATHER_URL,
        "space_weather_file": {"path": weather_path.name, "bytes": len(weather_bytes), "sha256": sha256(weather_bytes)},
        "selection": "One calendar year; selected LEO payloads; observed daily F10.7 and Ap are filtered during import.",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
