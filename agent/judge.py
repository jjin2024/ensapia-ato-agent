"""타임라인과 30일 접근 요약을 사용한 결정적 규칙 기반 판단."""

from datetime import datetime, timedelta
from typing import Any


def judge(timeline: list[dict[str, Any]], access_summary: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    account = report["account"]
    normal_pairs = {(row["ip"], row["device_id"]) for row in access_summary.get("ip_device_access_counts", [])}
    events = sorted(timeline, key=lambda row: row["timestamp"])
    logins = [row for row in events if row["source"] == "logins.json"]
    transfers = [row for row in events if row["source"] == "item_transfers.json"]
    own_transfers = [row for row in transfers if row["details"].get("sender_account") == account]
    new_success = [row for row in logins if row["details"].get("success") and (row["details"].get("ip"), row["details"].get("device_id")) not in normal_pairs]
    known_success = [row for row in logins if row["details"].get("success") and (row["details"].get("ip"), row["details"].get("device_id")) in normal_pairs]
    missing_ids = {item["item_id"] for item in report.get("missing_items", [])}
    relevant_outbound = [row for row in own_transfers if row["details"].get("item_id") in missing_ids and row["details"].get("recipient_account") != account]

    # 미지 IP·기기 성공 직전 5분 동안 같은 조합의 실패가 5회 이상이면 집중 실패로 본다.
    for success in new_success:
        detail = success["details"]
        success_time = datetime.fromisoformat(success["timestamp"])
        failures = [row for row in logins if not row["details"].get("success")
                    and row["details"].get("ip") == detail.get("ip")
                    and row["details"].get("device_id") == detail.get("device_id")
                    and timedelta(0) <= success_time - datetime.fromisoformat(row["timestamp"]) <= timedelta(minutes=5)]
        near_transfers = [row for row in relevant_outbound if timedelta(0) <= datetime.fromisoformat(row["timestamp"]) - success_time <= timedelta(minutes=30)]
        if len(failures) >= 5 and near_transfers:
            core = [_condition("30일 이력에 없는 IP·기기에서 성공 로그인", [success]), _condition("성공 로그인 직전 같은 IP·기기에서 로그인 실패 집중", failures), _condition("로그인 직후 신고 아이템이 다른 계정으로 이동", near_transfers)]
            refs = [_evidence(row) for row in failures[1:] + near_transfers[1:]]
            refs.extend(_evidence(row) for row in events if row["source"] == "account_events.json")
            return {"label": "도용", "핵심 근거": core, "참고 기록": _unique(refs), "action_plan": ["계정 보호를 위해 비밀번호 재설정과 추가 인증을 안내합니다.", "아이템 이동 내역과 수신 계정을 보존해 담당자가 복구 가능성을 확인하도록 합니다."], "human_review": ["신고자 본인 확인 후 계정 접근 및 아이템 복구 여부를 최종 결정합니다.", "수신 계정과 비밀번호 변경이 신고자 승인 없이 발생했는지 확인합니다."], "response_draft": "신고 내용을 확인했습니다. 계정 접근과 아이템 이동 기록을 조사 중이며, 본인 확인 후 보호 및 복구 가능성을 안내드리겠습니다."}

    if known_success and not any(not row["details"].get("success") for row in logins):
        social_outbound = [row for row in own_transfers if row["details"].get("recipient_account") != account]
        if social_outbound:
            core = [_condition("30일 이력에 있는 IP·기기에서 실패 없이 성공 로그인", [known_success[0]]), _condition("친구·거래 관계 계정으로 아이템 이동", [social_outbound[0]])]
            refs = [_evidence(row) for row in known_success[1:] + social_outbound[1:]]
            return {"label": "계정 공유 의심", "핵심 근거": core, "참고 기록": _unique(refs), "action_plan": ["계정 공유 여부와 거래 상대와의 관계를 확인합니다.", "계정 보안 수칙 및 비밀번호 변경을 안내합니다."], "human_review": ["거래가 본인 동의로 이루어졌는지 신고자에게 확인합니다."], "response_draft": "접속과 아이템 이동이 기존 이용 패턴과 유사합니다. 계정 공유 및 거래 동의 여부를 확인하기 위해 추가 정보를 부탁드립니다."}

    unexpected = [row for row in own_transfers if row["details"].get("reason") not in ("판매", "삭제")]
    all_known = all((row["details"].get("ip"), row["details"].get("device_id")) in normal_pairs for row in logins)
    if all_known and not unexpected:
        routine_logins = [row for row in logins if row["details"].get("success")]
        core = []
        if routine_logins:
            core.append(_condition("평소 IP·기기에서 성공 로그인", [routine_logins[0]]))
        if own_transfers:
            core.append(_condition("본인 판매·삭제 기록만 확인됨", own_transfers))
        refs = [_evidence(row) for row in routine_logins[1:] + own_transfers[1:]]
        return {"label": "오신고", "핵심 근거": core, "참고 기록": _unique(refs), "action_plan": ["로그상 도용 징후는 확인되지 않았습니다.", "신고된 아이템의 보유·판매·삭제 내역을 신고자와 대조합니다."], "human_review": ["아이템 목록과 계정 보유 내역이 일치하는지 확인합니다."], "response_draft": "현재 확인된 접속 및 이동 기록에서는 비정상 징후가 뚜렷하지 않습니다. 아이템 내역을 추가 확인한 뒤 안내드리겠습니다."}

    evidence = [_evidence(row) for row in (*new_success, *known_success, *own_transfers)]
    return {"label": "사람 검토 필요", "핵심 근거": [], "참고 기록": _unique(evidence), "action_plan": ["자동 판정 근거가 충분하지 않아 로그와 신고 내용을 추가 대조합니다."], "human_review": ["접속 이력, 아이템 이동의 본인 승인 여부, 신고 아이템 식별 정보를 담당자가 확인합니다."], "response_draft": "신고를 접수했으며, 현재 기록만으로는 상황을 확정하기 어려워 담당자가 추가 확인 후 안내드리겠습니다."}


def _condition(reason: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {"판정 조건": reason, "records": [_evidence(row) for row in rows]}


def _evidence(row: dict[str, Any]) -> dict[str, Any]:
    return {"source": row["source"], "timestamp": row["timestamp"], "detail": row["details"]}


def _unique(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    result = []
    for row in rows:
        key = (row["source"], row["timestamp"])
        if key not in seen:
            result.append(row)
            seen.add(key)
    return result
