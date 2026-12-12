#!/usr/bin/env python3
"""시나리오 폴더를 조사하고 결과를 터미널과 output/result.json에 저장한다."""

import argparse
import json
from datetime import date, datetime
from pathlib import Path

from agent.judge import judge
from agent.timeline import build_timeline, read_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario_dir", type=Path, help="조사할 시나리오 폴더")
    args = parser.parse_args()
    scenario_dir = args.scenario_dir.resolve()
    report = read_json(scenario_dir / "report.json")
    timeline = build_timeline(scenario_dir)
    relations_path = scenario_dir / "relations.json"
    relations = read_json(relations_path) if relations_path.exists() else {"records": []}
    decision = judge(timeline, read_json(scenario_dir / "access_summary.json"), report, relations)
    result = {"scenario": scenario_dir.name, "timeline": timeline, **decision}
    output_path = Path("output/result.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(_format_report(report, timeline, decision))
    expected_path = scenario_dir / "expected.json"
    if expected_path.exists():
        expected = read_json(expected_path)["label"]
        print(f"\nexpected.json 비교: {'일치' if decision['label'] == expected else '불일치'} (기대={expected}, 결과={decision['label']})")


def _format_report(report: dict, timeline: list[dict], decision: dict) -> str:
    incident_day = date.fromisoformat(report["suspected_incident_date"])
    lines = ["[신고 요약]", f"계정: {report['account']}", f"피해 추정일: {incident_day.isoformat()}",
             f"피해 아이템: {', '.join(item['name'] for item in report.get('missing_items', [])) or '기재 없음'}",
             "", "[판단 라벨]", decision["label"], "", "[핵심 근거]"]
    core = decision.get("핵심 근거", [])
    lines.extend(f"- {_format_condition(condition)}" for condition in core)
    if not core:
        lines.append("- 판정을 확정할 핵심 근거가 부족합니다.")
    lines.extend(["", "[조치안]"])
    lines.extend(f"- {item}" for item in decision.get("action_plan", []))
    lines.extend(["", "[다른 라벨이 아닌 이유]"])
    lines.extend(f"- {item}" for item in decision.get("다른 라벨이 아닌 이유", []))
    lines.extend(["", "[오판 시 확인할 로그]", f"- {decision.get('오판 시 확인할 로그', '추가 로그를 대조해 판단을 재검토합니다.')}"])
    lines.extend(["", "[사람 최종 확인 지점]"])
    lines.extend(f"- {item}" for item in decision.get("human_review", []))
    lines.extend(["", "[유저 답변 초안]", decision.get("response_draft", ""), "", "[타임라인 요약]"])
    today_events = [event for event in timeline if datetime.fromisoformat(event["timestamp"]).date() == incident_day]
    lines.extend(_timeline_lines(today_events))
    return "\n".join(lines)


def _format_condition(condition: dict) -> str:
    records = condition.get("records", [])
    if not records:
        return condition["판정 조건"]
    times = [datetime.fromisoformat(row["timestamp"]) for row in records]
    first, last = min(times), max(times)
    span = _format_span(first, last)
    details = [row["detail"] for row in records]
    source = details[0]
    if "실패 집중" in condition["판정 조건"]:
        count = len(records)
        region = source.get("country_region", "알 수 없는 지역")
        device = "처음 보는 기기" if "이력에 없는" in condition["판정 조건"] else source.get("device_id", "기기 정보 없음")
        return f"{span} {region}·{device}에서 로그인 실패 {count}회"
    if "신고 아이템" in condition["판정 조건"]:
        recipients = sorted({item.get("recipient_account", "알 수 없음") for item in details})
        names = [item.get("item_name", item.get("item_id", "아이템")) for item in details]
        recipient_desc = "친구·거래 관계가 확인된 계정" if "관계가 확인된" in condition["판정 조건"] else "처음 보는 계정"
        return f"{span} 신고 아이템 {len(records)}개 모두 {recipient_desc} {', '.join(recipients)}로 이동 ({', '.join(names)})"
    if "이력에 없는 IP·기기" in condition["판정 조건"]:
        return f"{span} 30일 이력에 없는 IP {source.get('ip', '정보 없음')}·처음 보는 기기 {source.get('device_id', '정보 없음')}에서 로그인 성공"
    if "실패 없이 성공 로그인" in condition["판정 조건"]:
        return f"{span} 30일 이력에 있는 IP {source.get('ip')}·기기 {source.get('device_id')}에서 실패 없이 로그인 성공"
    return f"{span} {condition['판정 조건']} ({len(records)}건)"


def _timeline_lines(events: list[dict]) -> list[str]:
    if not events:
        return ["- 피해 추정일 당일 타임라인 기록이 없습니다."]
    failures = [event for event in events if event["source"] == "logins.json" and not event["details"].get("success")]
    emitted_failures: set[str] = set()
    lines = []
    for event in events:
        stamp = datetime.fromisoformat(event["timestamp"])
        details = event["details"]
        if event in failures:
            key = f"{details.get('ip')}|{details.get('device_id')}"
            if key in emitted_failures:
                continue
            group = [row for row in failures if f"{row['details'].get('ip')}|{row['details'].get('device_id')}" == key]
            group_times = [datetime.fromisoformat(row["timestamp"]) for row in group]
            region = details.get("country_region", "알 수 없는 지역")
            lines.append(f"- {_format_span(min(group_times), max(group_times))} {region}에서 로그인 실패 {len(group)}회")
            emitted_failures.add(key)
        elif event["source"] == "logins.json":
            lines.append(f"- {stamp:%H:%M} {details.get('country_region', '')}에서 로그인 성공 (IP {details.get('ip')}, 기기 {details.get('device_id')})")
        elif event["source"] == "account_events.json":
            event_type = {"password_changed": "비밀번호 변경"}.get(details.get("event_type"), details.get("event_type", "기록"))
            lines.append(f"- {stamp:%H:%M} 계정 이벤트: {event_type}")
        elif event["source"] == "item_transfers.json" and details.get("sender_account"):
            lines.append(f"- {stamp:%H:%M} {details.get('item_name', details.get('item_id'))}: {details.get('sender_account')} → {details.get('recipient_account')} ({details.get('reason', '이동')})")
    return lines


def _format_span(first: datetime, last: datetime) -> str:
    first_minute, last_minute = first.strftime("%H:%M"), last.strftime("%H:%M")
    return first_minute if first_minute == last_minute else f"{first_minute}~{last_minute}"


if __name__ == "__main__":
    main()
