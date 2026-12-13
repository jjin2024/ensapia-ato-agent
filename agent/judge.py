"""타임라인과 30일 접근 요약을 사용한 결정적 규칙 기반 판단."""

from datetime import date, datetime, timedelta
from typing import Any


def judge(timeline: list[dict[str, Any]], access_summary: dict[str, Any], report: dict[str, Any], relations: dict[str, Any] | None = None) -> dict[str, Any]:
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
    relation_rows = (relations or {}).get("records", [])

    def is_related(other_account: str) -> bool:
        incident_day = date.fromisoformat(report["suspected_incident_date"])
        return any(row.get("account") == account and row.get("other_account") == other_account
                   and row.get("relation_type") in ("친구", "거래")
                   and date.fromisoformat(row["start_date"]) <= incident_day for row in relation_rows)

    # 기존 분기에서 사용할 후보별 조건을 먼저 모아 단계 화면에도 같은 계산 결과를 제공한다.
    takeover_candidates = []
    for success in new_success:
        detail = success["details"]
        success_time = datetime.fromisoformat(success["timestamp"])
        failures = [row for row in logins if not row["details"].get("success")
                    and row["details"].get("ip") == detail.get("ip")
                    and row["details"].get("device_id") == detail.get("device_id")
                    and timedelta(0) <= success_time - datetime.fromisoformat(row["timestamp"]) <= timedelta(minutes=5)]
        near_transfers = [row for row in relevant_outbound if timedelta(0) <= datetime.fromisoformat(row["timestamp"]) - success_time <= timedelta(minutes=30)]
        first_time_recipients = [row for row in near_transfers if not is_related(row["details"].get("recipient_account", ""))]
        takeover_candidates.append({
            "success": success,
            "failures": failures,
            "near_transfers": near_transfers,
            "first_time_recipients": first_time_recipients,
        })

    social_outbound = [row for row in relevant_outbound if is_related(row["details"].get("recipient_account", ""))]
    has_failed_login = any(not row["details"].get("success") for row in logins)
    unexpected = [row for row in own_transfers if row["details"].get("reason") not in ("판매", "삭제")]
    all_known = all((row["details"].get("ip"), row["details"].get("device_id")) in normal_pairs for row in logins)

    takeover_checks = [
        {"name": "30일 이력에 없는 IP·기기에서 성공 로그인", "met": bool(new_success)},
        {"name": "직전 5분 내 같은 IP·기기에서 로그인 실패 5회 이상", "met": any(len(row["failures"]) >= 5 for row in takeover_candidates)},
        {"name": "성공 후 30분 내 신고 아이템이 관계없는 계정으로 이동", "met": any(row["first_time_recipients"] for row in takeover_candidates)},
    ]
    shared_checks = [
        {"name": "30일 이력에 있는 IP·기기에서 성공 로그인", "met": bool(known_success)},
        {"name": "피해 추정일 조회 구간에 로그인 실패 없음", "met": not has_failed_login},
        {"name": "신고 아이템이 relations.json의 친구·거래 계정으로 이동", "met": bool(social_outbound)},
    ]
    false_report_checks = [
        {"name": "조회 구간의 로그인 기록이 모두 30일 이력의 IP·기기", "met": all_known},
        {"name": "신고 계정의 아이템 이동은 판매·삭제 기록뿐", "met": not unexpected},
    ]
    condition_checks = {
        "도용": {"conditions": takeover_checks, "all_met": any(len(row["failures"]) >= 5 and row["first_time_recipients"] for row in takeover_candidates)},
        "계정 공유 의심": {"conditions": shared_checks, "all_met": bool(known_success) and not has_failed_login and bool(social_outbound)},
        "오신고": {"conditions": false_report_checks, "all_met": all_known and not unexpected},
    }
    condition_checks["사람 검토 필요"] = {
        "conditions": [{"name": "앞선 판단 라벨의 모든 조건을 충족하지 않음", "met": not any(row["all_met"] for row in condition_checks.values())}],
        "all_met": not any(row["all_met"] for row in condition_checks.values()),
    }

    # 미지 IP·기기 성공 직전 5분 동안 같은 조합의 실패가 5회 이상이면 집중 실패로 본다.
    for candidate in takeover_candidates:
        success = candidate["success"]
        failures = candidate["failures"]
        near_transfers = candidate["near_transfers"]
        first_time_recipients = candidate["first_time_recipients"]
        if len(failures) >= 5 and first_time_recipients:
            core = [_condition("30일 이력에 없는 IP·기기에서 성공 로그인", [success]), _condition("성공 로그인 직전 같은 IP·기기에서 로그인 실패 집중", failures), _condition("로그인 직후 신고 아이템이 관계 이력에 없는 계정으로 이동", first_time_recipients)]
            refs = [_evidence(row) for row in failures[1:] + near_transfers[1:]]
            refs.extend(_evidence(row) for row in events if row["source"] == "account_events.json")
            return _result("도용", core, refs, ["계정 보호를 위해 비밀번호 재설정과 추가 인증을 안내합니다.", "아이템 이동 내역과 수신 계정을 보존해 담당자가 복구 가능성을 확인하도록 합니다."], ["신고자 본인 확인 후 계정 접근 및 아이템 복구 여부를 최종 결정합니다.", "수신 계정과 비밀번호 변경이 신고자 승인 없이 발생했는지 확인합니다."], "신고 내용을 확인했습니다. 계정 접근과 아이템 이동 기록을 조사 중이며, 본인 확인 후 보호 및 복구 가능성을 안내드리겠습니다.", _rationales("도용", report, events, access_summary, relations, success=success, transfer=first_time_recipients[0]), condition_checks)

    if known_success and not has_failed_login:
        if social_outbound:
            first_transfer_time = min(datetime.fromisoformat(row["timestamp"]) for row in social_outbound)
            incident_successes = [row for row in known_success if timedelta(0) <= first_transfer_time - datetime.fromisoformat(row["timestamp"]) <= timedelta(minutes=30)]
            selected_success = incident_successes[-1:] or known_success[:1]
            core = [_condition("30일 이력에 있는 IP·기기에서 실패 없이 성공 로그인", selected_success), _condition("relations.json에서 친구·거래 관계가 확인된 계정으로 신고 아이템 이동", social_outbound)]
            refs = [_evidence(row) for row in known_success[1:] + social_outbound[1:]]
            return _result("계정 공유 의심", core, refs, ["계정 공유 여부와 거래 상대와의 관계를 확인합니다.", "계정 보안 수칙 및 비밀번호 변경을 안내합니다."], ["거래가 본인 동의로 이루어졌는지 신고자에게 확인합니다."], "접속과 아이템 이동이 기존 이용 패턴과 유사합니다. 계정 공유 및 거래 동의 여부를 확인하기 위해 추가 정보를 부탁드립니다.", _rationales("계정 공유 의심", report, events, access_summary, relations, transfer=social_outbound[0]), condition_checks)

    if all_known and not unexpected:
        incident_day = date.fromisoformat(report["suspected_incident_date"])
        routine_logins = [row for row in logins if row["details"].get("success") and datetime.fromisoformat(row["timestamp"]).date() == incident_day]
        core = []
        if routine_logins:
            core.append(_condition("평소 IP·기기에서 성공 로그인", [routine_logins[0]]))
        if own_transfers:
            core.append(_condition("본인 판매·삭제 기록만 확인됨", own_transfers))
        refs = [_evidence(row) for row in routine_logins[1:] + own_transfers[1:]]
        return _result("오신고", core, refs, ["로그상 도용 징후는 확인되지 않았습니다.", "신고된 아이템의 보유·판매·삭제 내역을 신고자와 대조합니다."], ["아이템 목록과 계정 보유 내역이 일치하는지 확인합니다."], "현재 확인된 접속 및 이동 기록에서는 비정상 징후가 뚜렷하지 않습니다. 아이템 내역을 추가 확인한 뒤 안내드리겠습니다.", _rationales("오신고", report, events, access_summary, relations, transfer=next((row for row in relevant_outbound if row["details"].get("reason") == "판매"), None)), condition_checks)

    evidence = [_evidence(row) for row in (*new_success, *known_success, *own_transfers)]
    return _result("사람 검토 필요", [], _unique(evidence), ["자동 판정 근거가 충분하지 않아 로그와 신고 내용을 추가 대조합니다."], ["접속 이력, 아이템 이동의 본인 승인 여부, 신고 아이템 식별 정보를 담당자가 확인합니다."], "신고를 접수했으며, 현재 기록만으로는 상황을 확정하기 어려워 담당자가 추가 확인 후 안내드리겠습니다.", _rationales("사람 검토 필요"), condition_checks)


def _rationales(label: str, report: dict[str, Any], events: list[dict[str, Any]], access_summary: dict[str, Any], relations: dict[str, Any], success: dict[str, Any] | None = None, transfer: dict[str, Any] | None = None) -> tuple[list[str], str]:
    reasons = {
        "도용": ["계정 공유 의심 아님: 평소 접속 패턴과 실패 로그인 집중 조건이 확인되지 않았습니다.", "오신고 아님: 신고 아이템이 본인 판매·삭제로 확인되지 않았습니다.", "사람 검토 필요 아님: 미지 IP·기기, 실패 집중, 미관계 수신 계정 조건이 함께 확인됐습니다."],
        "계정 공유 의심": ["도용 아님: 접속 IP·기기가 30일 이력에 있고 로그인 실패가 없으며, 받은 계정이 친구·거래 관계입니다.", "오신고 아님: 신고 아이템은 본인 판매·삭제가 아니라 타 계정에 선물됐습니다.", "사람 검토 필요 아님: 평소 접속과 관계가 확인된 상대에게 신고 아이템을 보낸 기록이 있습니다."],
        "오신고": ["도용 아님: 로그인은 30일 이력 IP·기기에서 이뤄졌고 새로운 접속이나 로그인 실패 집중이 없습니다.", "계정 공유 의심 아님: 신고 아이템이 타 계정에 선물된 것이 아니라 신고자 본인이 거래소에 판매했습니다.", "사람 검토 필요 아님: 신고 아이템의 본인 판매 기록과 평소 접속 기록이 확인됩니다."],
        "사람 검토 필요": ["도용 아님: 미지 접속·실패 집중·관계 이력이 없는 수신 계정 조건을 모두 충족하지 않습니다.", "계정 공유 의심 아님: 평소 접속과 함께 신고 아이템을 받은 계정의 친구·거래 관계가 확인되지 않습니다.", "오신고 아님: 신고 아이템의 본인 판매·삭제 기록이 확인되지 않습니다."],
    }
    checks = list(reasons[label])
    incident_day = date.fromisoformat(report["suspected_incident_date"])
    if label == "도용" and success and transfer:
        stamp = datetime.fromisoformat(success["timestamp"]).strftime("%H:%M")
        device = success["details"].get("device_id", "기기 정보 없음")
        reverse = f"logins.json {stamp} 기기 {device}가 신고자 본인의 새 기기로 확인되면, 같은 기기의 로그인 실패 및 item_transfers.json {datetime.fromisoformat(transfer['timestamp']).strftime('%H:%M')} 수신 기록을 함께 재검토해 본인 접속 가능성을 다시 판단"
    elif label == "계정 공유 의심" and transfer:
        recipient = transfer["details"].get("recipient_account", "알 수 없음")
        transfer_time = datetime.fromisoformat(transfer["timestamp"]).strftime("%H:%M")
        relation = next((row for row in relations.get("records", []) if row.get("account") == report["account"] and row.get("other_account") == recipient and row.get("relation_type") in ("친구", "거래")), None)
        start_date = relation.get("start_date", "기록 없음") if relation else "관계 기록 없음"
        reverse = f"relations.json에서 {report['account']}와 {recipient}의 관계 시작일 {start_date} 기록이 사실과 다르거나 신고자가 관계를 부인하면, item_transfers.json {transfer_time} 수신 기록을 근거로 도용 가능성을 다시 검토"
    elif label == "오신고" and transfer:
        transfer_time = datetime.fromisoformat(transfer["timestamp"]).strftime("%H:%M")
        incident_logins = [row for row in events if row["source"] == "logins.json" and row["details"].get("success") and datetime.fromisoformat(row["timestamp"]).date() == incident_day]
        login = min(incident_logins, key=lambda row: abs(datetime.fromisoformat(transfer["timestamp"]) - datetime.fromisoformat(row["timestamp"]))) if incident_logins else None
        if login:
            ip, device = login["details"].get("ip", "정보 없음"), login["details"].get("device_id", "정보 없음")
            login_time = datetime.fromisoformat(login["timestamp"]).strftime("%H:%M")
            reverse = f"신고자가 logins.json {login_time} 접속과 item_transfers.json {transfer_time} 판매를 본인이 한 것이 아니라고 하면, 같은 기기의 다른 사용자 가능성을 포함해 도용 가능성을 다시 검토"
        else:
            reverse = f"item_transfers.json {transfer_time} 판매의 계정·승인 기록이 신고자 본인과 일치하지 않으면 오신고 판정을 다시 검토"
    else:
        reverse = "logins.json 피해일 접속과 item_transfers.json 신고 아이템 이동 기록을 추가 대조해 판정을 재검토"
    if label == "도용":
        checks[0] = "계정 공유 의심 아님: 접속 IP·기기가 30일 이력에 없고 로그인 실패 집중이 있으며 수신 계정과 관계 기록이 없습니다."
    return [line for line in checks if not line.startswith(f"{label} 아님:")], reverse


def _result(label: str, core: list[dict[str, Any]], refs: list[dict[str, Any]], actions: list[str], review: list[str], response: str, rationales: tuple[list[str], str], condition_checks: dict[str, Any]) -> dict[str, Any]:
    return {"label": label, "핵심 근거": core, "참고 기록": _unique(refs), "action_plan": actions, "human_review": review, "response_draft": response, "다른 라벨이 아닌 이유": rationales[0], "오판 시 확인할 로그": rationales[1], "condition_checks": condition_checks}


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
