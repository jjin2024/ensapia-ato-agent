"""터미널과 웹 화면에서 함께 쓰는 조사 결과 표시 함수."""

from datetime import datetime
from typing import Any


def format_condition(condition: dict[str, Any]) -> str:
    """판정 조건과 근거 기록을 터미널·웹 공통 문장으로 만든다."""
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


def _format_span(first: datetime, last: datetime) -> str:
    first_minute, last_minute = first.strftime("%H:%M"), last.strftime("%H:%M")
    return first_minute if first_minute == last_minute else f"{first_minute}~{last_minute}"
