#!/usr/bin/env python3
"""시나리오 로그에서 신고 추정일 전후 24시간의 시간순 타임라인을 만든다."""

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
    report_time = datetime.fromisoformat(report["reported_at"])
    center = datetime.combine(incident_date, time.min, tzinfo=report_time.tzinfo)
    window_start = center - timedelta(hours=24)
    window_end = center + timedelta(hours=24)
    items: list[dict[str, Any]] = []

    def add(source: str, record: dict[str, Any]) -> None:
        timestamp = datetime.fromisoformat(record["timestamp"])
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
    return sorted(items, key=lambda item: item["timestamp"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario_dir", type=Path, help="report.json과 로그가 있는 시나리오 폴더")
    args = parser.parse_args()
    print(json.dumps(build_timeline(args.scenario_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
