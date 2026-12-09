#!/usr/bin/env python3
"""Build a chronological, source-attributed timeline around a report date."""

import argparse
import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def build_timeline(data_dir: Path) -> list[dict[str, Any]]:
    report = read_json(data_dir / "report.json")
    account = report["account"]
    incident_date = date.fromisoformat(report["suspected_incident_date"])

    # Use the report date's local midnight and its timezone for a clear ±24h window.
    report_time = datetime.fromisoformat(report["reported_at"])
    center = datetime.combine(incident_date, time.min, tzinfo=report_time.tzinfo)
    window_start = center - timedelta(hours=24)
    window_end = center + timedelta(hours=24)

    items: list[dict[str, Any]] = []

    def add(source: str, record: dict[str, Any], timestamp_field: str = "timestamp") -> None:
        timestamp = datetime.fromisoformat(record[timestamp_field])
        if window_start <= timestamp < window_end:
            items.append({"timestamp": timestamp.isoformat(), "source": source, "details": record})

    for record in read_json(data_dir / "logins.json")["records"]:
        if record["account"] == account:
            add("logins.json", record)

    for record in read_json(data_dir / "account_events.json")["records"]:
        if record["account"] == account:
            add("account_events.json", record)

    for record in read_json(data_dir / "item_transfers.json")["records"]:
        if account in (record["sender_account"], record["recipient_account"]):
            add("item_transfers.json", record)

    items.sort(key=lambda item: item["timestamp"])
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "data_dir",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory containing report.json and related logs (default: script directory)",
    )
    args = parser.parse_args()
    print(json.dumps(build_timeline(args.data_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
