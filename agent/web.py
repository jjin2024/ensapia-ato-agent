#!/usr/bin/env python3
"""표준 라이브러리 HTTP 서버로 초동 조사 웹 화면을 제공한다."""

import json
import os
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from typing import Any

from agent.judge import judge
from agent.presentation import format_condition
from agent.timeline import build_timeline, read_json


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = (PROJECT_ROOT / "data").resolve()
SCENARIOS = {
    "scenario_takeover": "도용",
    "scenario_shared": "계정 공유 의심",
    "scenario_false_report": "오신고",
}

PAGE = r'''<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>계정 도용 신고 초동 조사 에이전트</title>
  <style>
    :root{--ink:#17283d;--muted:#607187;--line:#dce5ed;--paper:#f3f6f8;--white:#fff;--navy:#142b45;--teal:#147d80;--teal-soft:#e5f4f2;--amber:#9b6510;--amber-soft:#fff5df;--red:#9d4043;--red-soft:#fff0ef;--blue:#315d91;--blue-soft:#edf3fb;--shadow:0 10px 28px rgba(19,43,69,.07)}
    *{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}button,select{font:inherit}button{cursor:pointer}.shell{max-width:1320px;margin:auto;padding:28px 34px 42px}.top{padding:28px 32px;background:var(--navy);color:#fff;border-radius:18px;box-shadow:var(--shadow)}.eyebrow{color:#9fc9d1;font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase}.top h1{margin:7px 0 11px;font-size:clamp(25px,3vw,36px);letter-spacing:-.04em}.workflow{margin:0;color:#d6e2ed;font-size:14px}.toolbar{display:flex;align-items:end;gap:12px;margin:22px 0}.field{display:grid;gap:6px;min-width:250px}.field label{font-size:12px;font-weight:700;color:var(--muted)}select{height:44px;padding:0 13px;border:1px solid var(--line);border-radius:9px;background:#fff;color:var(--ink)}.button{height:44px;padding:0 18px;border:0;border-radius:9px;background:var(--teal);color:#fff;font-weight:700}.button:hover{filter:brightness(.94)}.button.secondary{background:#fff;color:var(--navy);border:1px solid var(--line)}.button:disabled{opacity:.6;cursor:wait}.status{margin-left:auto;color:var(--muted);font-size:13px}.comparison{margin:0 0 18px;padding:20px 22px;background:#fff;border:1px solid var(--line);border-radius:13px;box-shadow:var(--shadow)}.comparison h2{margin:0 0 12px;font-size:18px}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left;font-size:14px}th{color:var(--muted);font-size:12px;font-weight:700}th,td{padding:10px 12px;border-bottom:1px solid #edf1f4}tbody tr:last-child td{border-bottom:0}.match{color:#14714f;font-weight:750}.mismatch{color:#a2363b;font-weight:750}.cards{display:grid;gap:18px}.result-card{overflow:hidden;background:var(--white);border:1px solid var(--line);border-radius:15px;box-shadow:var(--shadow)}.card-head{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:20px 24px;background:#fbfcfd;border-bottom:1px solid var(--line)}.case-title{margin:0 0 3px;font-size:16px}.case-meta{color:var(--muted);font-size:13px}.decision{display:flex;align-items:center;gap:12px}.label{padding:8px 13px;border-radius:999px;font-size:16px;font-weight:800;white-space:nowrap}.label.takeover{color:#a13c40;background:var(--red-soft)}.label.shared{color:#8a5c0b;background:var(--amber-soft)}.label.false{color:#28634f;background:#e8f5ee}.label.review{color:#315d91;background:var(--blue-soft)}.match-pill{font-size:12px;font-weight:750;white-space:nowrap}.card-body{padding:23px 24px 25px}.section-title{margin:0 0 10px;font-size:14px;font-weight:800}.summary-strip{display:flex;flex-wrap:wrap;gap:8px 22px;padding:12px 15px;margin-bottom:21px;border-radius:9px;background:#f5f8fa;font-size:13px}.summary-strip strong{color:var(--muted);font-weight:650}.content-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px 24px}.panel{min-width:0}.list{margin:0;padding-left:19px}.list li+li{margin-top:7px}.empty{color:var(--muted)}.core-list li{padding-left:3px}.notice{padding:15px 17px;border-radius:10px;border:1px solid}.notice h3{margin:0 0 8px;font-size:14px}.notice p{margin:0}.notice ul{margin:0;padding-left:18px}.notice ul li+li{margin-top:6px}.notice.caution{background:var(--amber-soft);border-color:#f0d9a7}.notice.review-box{background:var(--blue-soft);border-color:#cddcf0}.human-line{margin-top:10px!important;font-weight:800;color:var(--navy)}.timeline-panel{grid-column:1/-1}.timeline{position:relative;display:grid;gap:0;margin:0;padding:0;list-style:none}.timeline:before{position:absolute;left:72px;top:8px;bottom:8px;width:1px;background:#d4e0e8;content:""}.timeline li{position:relative;display:grid;grid-template-columns:60px 1fr;gap:27px;padding:0 0 14px}.timeline li:last-child{padding-bottom:0}.timeline li:before{position:absolute;left:68px;top:7px;width:9px;height:9px;border:2px solid var(--teal);border-radius:50%;background:#fff;content:""}.time{color:var(--teal);font-size:12px;font-weight:800;font-variant-numeric:tabular-nums}.event-text{font-size:13px}.source{display:inline-block;margin:4px 0 0;color:var(--muted);font:11px ui-monospace,SFMono-Regular,Consolas,monospace}.empty-state{padding:42px 20px;text-align:center;color:var(--muted);border:1px dashed #cbd7e0;border-radius:13px;background:rgba(255,255,255,.65)}.footer{margin-top:24px;padding:13px 16px;border-radius:9px;background:#e8edf1;color:#526478;text-align:center;font-size:12px}.error{color:#a2363b}.hidden{display:none!important}
    @media(max-width:760px){.shell{padding:16px}.top{padding:23px 21px}.toolbar{align-items:stretch;flex-direction:column}.field{min-width:0}.button{width:100%}.status{margin:0}.card-head{align-items:flex-start;flex-direction:column}.decision{width:100%;justify-content:space-between}.card-body{padding:19px}.content-grid{grid-template-columns:1fr}.timeline-panel{grid-column:auto}.timeline:before{left:64px}.timeline li{grid-template-columns:52px 1fr;gap:25px}.timeline li:before{left:60px}.summary-strip{display:grid;gap:5px}}
  </style>
</head>
<body>
  <main class="shell">
    <header class="top">
      <div class="eyebrow">운영 조사 도구 · 규칙 기반 초동 분석</div>
      <h1>계정 도용 신고 초동 조사 에이전트</h1>
      <p class="workflow">신고 접수 → 로그 조회 → 타임라인 재구성 → 규칙 기반 판단 → 조치안·답변 초안 → 사람 최종 확인</p>
    </header>
    <section class="toolbar" aria-label="조사 실행">
      <div class="field"><label for="scenario">조사 시나리오</label><select id="scenario"></select></div>
      <button class="button" id="run-one">조사 실행</button>
      <button class="button secondary" id="run-all">세 시나리오 전체 실행</button>
      <span class="status" id="status" role="status">시나리오를 선택하고 조사를 실행하세요.</span>
    </section>
    <section id="comparison" class="comparison hidden" aria-live="polite"></section>
    <section id="results" class="cards" aria-live="polite"><div class="empty-state">신고 로그를 조회하면 판단 근거와 검토 항목이 여기에 표시됩니다.</div></section>
    <footer class="footer">샘플 데이터 기반 데모이며 실제 운영 로그가 아닙니다</footer>
  </main>
  <script>
    const scenarioSelect=document.querySelector('#scenario');
    const results=document.querySelector('#results');
    const comparison=document.querySelector('#comparison');
    const statusNode=document.querySelector('#status');
    const $=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
    async function api(url){const response=await fetch(url);const body=await response.json();if(!response.ok)throw new Error(body.error||'요청을 처리하지 못했습니다.');return body;}
    function setBusy(busy,message){document.querySelectorAll('button').forEach(button=>button.disabled=busy);statusNode.textContent=message;statusNode.classList.remove('error');}
    function addList(parent,items,emptyText){if(!items||items.length===0){parent.append($('p','empty',emptyText));return;}const ul=$('ul','list');items.forEach(item=>ul.append($('li','',item)));parent.append(ul);}
    function addPanel(parent,title,items,emptyText,cls=''){const panel=$('section','panel '+cls);panel.append($('h3','section-title',title));addList(panel,items,emptyText);parent.append(panel);}
    function renderComparison(rows){comparison.replaceChildren();comparison.append($('h2','', '세 시나리오 판단 결과'));const wrap=$('div','table-wrap');const table=$('table');const thead=$('thead');const head=$('tr');['시나리오','기대 라벨','판단 결과','일치 여부'].forEach(v=>head.append($('th','',v)));thead.append(head);table.append(thead);const tbody=$('tbody');rows.forEach(row=>{const tr=$('tr');[row.scenario_label,row.expected_label,row.label,row.matches?'일치':'불일치'].forEach((v,i)=>{const td=$('td',i===3?(row.matches?'match':'mismatch'):'',v);tr.append(td);});tbody.append(tr);});table.append(tbody);wrap.append(table);comparison.append(wrap);comparison.classList.remove('hidden');}
    function renderTimeline(parent,rows){const section=$('section','panel timeline-panel');section.append($('h3','section-title','타임라인 요약'));if(!rows.length){section.append($('p','empty','피해 추정일 당일 타임라인 기록이 없습니다.'));parent.append(section);return;}const list=$('ol','timeline');rows.forEach(row=>{const li=$('li');li.append($('time','time',row.time));const copy=$('div');copy.append($('div','event-text',row.text));copy.append($('span','source',row.source));li.append(copy);list.append(li);});section.append(list);parent.append(section);}
    function renderCard(item){const card=$('article','result-card');const head=$('header','card-head');const titleBlock=$('div');titleBlock.append($('h2','case-title',item.scenario_label));titleBlock.append($('div','case-meta',`${item.account} · 피해 추정일 ${item.incident_date}`));head.append(titleBlock);const decision=$('div','decision');const slug=item.label==='도용'?'takeover':item.label==='계정 공유 의심'?'shared':item.label==='오신고'?'false':'review';decision.append($('span',`label ${slug}`,item.label));decision.append($('span',`match-pill ${item.matches?'match':'mismatch'}`,`기대 라벨 ${item.expected_label} · ${item.matches?'일치':'불일치'}`));head.append(decision);card.append(head);
      const body=$('div','card-body');const summary=$('div','summary-strip');summary.append($('span','',`신고 요약  ${item.item_names.join(', ')||'피해 아이템 기재 없음'}`));body.append(summary);
      const grid=$('div','content-grid');addPanel(grid,'핵심 근거',item.core_evidence,'판정을 확정할 핵심 근거가 부족합니다.','core-list');
      const caution=$('section','panel notice caution');caution.append($('h3','','다른 라벨이 아닌 이유'));addList(caution,item.other_label_reasons,'추가 확인이 필요합니다.');grid.append(caution);
      const check=$('section','panel notice caution');check.append($('h3','','오판 시 확인할 로그'));check.append($('p','',item.logs_to_check||'로그를 추가 대조해 판정을 재검토합니다.'));grid.append(check);
      const human=$('section','panel notice review-box');human.append($('h3','','사람 최종 확인 지점'));addList(human,item.human_review,'사람 최종 확인이 필요합니다.');human.append($('p','human-line','조치 실행은 사람이 합니다'));grid.append(human);
      addPanel(grid,'조치안',item.action_plan,'제안할 조치안이 없습니다.');addPanel(grid,'유저 답변 초안',[item.response_draft],'답변 초안이 없습니다.');renderTimeline(grid,item.timeline);body.append(grid);card.append(body);return card;}
    function renderResults(items){results.replaceChildren();items.forEach(item=>results.append(renderCard(item)));}
    async function runOne(){setBusy(true,'로그 조회 및 규칙 기반 판단 중…');comparison.classList.add('hidden');try{const data=await api(`/api/run?scenario=${encodeURIComponent(scenarioSelect.value)}`);renderResults([data]);statusNode.textContent='조사가 완료됐습니다.';}catch(error){statusNode.textContent=error.message;statusNode.classList.add('error');}finally{document.querySelectorAll('button').forEach(button=>button.disabled=false);}}
    async function runAll(){setBusy(true,'세 시나리오 조사 중…');try{const data=await api('/api/run_all');renderComparison(data.summary);renderResults(data.results);statusNode.textContent='세 시나리오 조사가 완료됐습니다.';}catch(error){statusNode.textContent=error.message;statusNode.classList.add('error');}finally{document.querySelectorAll('button').forEach(button=>button.disabled=false);}}
    document.querySelector('#run-one').addEventListener('click',runOne);document.querySelector('#run-all').addEventListener('click',runAll);
    api('/api/scenarios').then(data=>{data.scenarios.forEach(item=>{const option=$('option','',item.label);option.value=item.name;scenarioSelect.append(option);});}).catch(error=>{scenarioSelect.append($('option','',error.message));statusNode.textContent=error.message;statusNode.classList.add('error');});
  </script>
</body>
</html>'''


def _scenario_result(name: str) -> dict[str, Any]:
    if name not in SCENARIOS:
        raise ValueError("허용되지 않은 시나리오입니다.")
    scenario_dir = (DATA_ROOT / name).resolve()
    if not scenario_dir.is_relative_to(DATA_ROOT) or not scenario_dir.is_dir():
        raise ValueError("시나리오를 찾을 수 없습니다.")

    report = read_json(scenario_dir / "report.json")
    timeline = build_timeline(scenario_dir)
    relations_path = scenario_dir / "relations.json"
    relations = read_json(relations_path) if relations_path.exists() else {"records": []}
    decision = judge(timeline, read_json(scenario_dir / "access_summary.json"), report, relations)
    expected = read_json(scenario_dir / "expected.json")["label"]
    incident_day = date.fromisoformat(report["suspected_incident_date"])
    day_events = [
        event for event in timeline
        if datetime.fromisoformat(event["timestamp"]).date() == incident_day
    ]
    return {
        "scenario": name,
        "scenario_label": SCENARIOS[name],
        "account": report["account"],
        "incident_date": incident_day.isoformat(),
        "item_names": [item["name"] for item in report.get("missing_items", [])],
        "label": decision["label"],
        "expected_label": expected,
        "matches": decision["label"] == expected,
        "core_evidence": [format_condition(row) for row in decision.get("핵심 근거", [])],
        "other_label_reasons": decision.get("다른 라벨이 아닌 이유", []),
        "logs_to_check": decision.get("오판 시 확인할 로그", ""),
        "human_review": decision.get("human_review", []),
        "action_plan": decision.get("action_plan", []),
        "response_draft": decision.get("response_draft", ""),
        "timeline": [_timeline_item(event) for event in day_events],
    }


def _timeline_item(event: dict[str, Any]) -> dict[str, str]:
    stamp = datetime.fromisoformat(event["timestamp"])
    details = event["details"]
    source = event["source"]
    if source == "logins.json":
        state = "로그인 성공" if details.get("success") else "로그인 실패"
        region = details.get("country_region")
        location = f"{region} · " if region else ""
        text = f"{location}{state} · IP {details.get('ip', '정보 없음')} · 기기 {details.get('device_id', '정보 없음')}"
    elif source == "account_events.json":
        event_type = {"password_changed": "비밀번호 변경"}.get(details.get("event_type"), details.get("event_type", "계정 기록"))
        text = f"계정 이벤트 · {event_type}"
    else:
        item_name = details.get("item_name", details.get("item_id", "아이템"))
        text = f"{item_name} · {details.get('sender_account', '알 수 없음')} → {details.get('recipient_account', '알 수 없음')} · {details.get('reason', '이동')}"
    return {"time": stamp.strftime("%H:%M:%S"), "text": text, "source": source, "timestamp": stamp.isoformat()}


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, value: Any, status: int = 200) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/scenarios":
            self._send_json({"scenarios": [{"name": name, "label": label} for name, label in SCENARIOS.items()]})
            return
        if parsed.path == "/api/run":
            name = parse_qs(parsed.query).get("scenario", [""])[0]
            try:
                self._send_json(_scenario_result(name))
            except ValueError as error:
                self._send_json({"error": str(error)}, 400)
            except (OSError, KeyError, TypeError, json.JSONDecodeError):
                self._send_json({"error": "시나리오 데이터를 읽거나 판단하는 중 오류가 발생했습니다."}, 500)
            return
        if parsed.path == "/api/run_all":
            try:
                results = [_scenario_result(name) for name in SCENARIOS]
                summary = [{
                    "scenario": row["scenario"],
                    "scenario_label": row["scenario_label"],
                    "expected_label": row["expected_label"],
                    "label": row["label"],
                    "matches": row["matches"],
                } for row in results]
                self._send_json({"summary": summary, "results": results})
            except (OSError, KeyError, TypeError, json.JSONDecodeError):
                self._send_json({"error": "시나리오 데이터를 읽거나 판단하는 중 오류가 발생했습니다."}, 500)
            return
        self._send_json({"error": "요청 경로를 찾을 수 없습니다."}, 404)


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"초동 조사 웹 화면 실행 중: http://0.0.0.0:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n웹 서버를 종료합니다.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
