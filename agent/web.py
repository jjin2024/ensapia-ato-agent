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
    :root {
      --canvas: #eef1f4;
      --surface: #ffffff;
      --ink: #1f2c38;
      --muted: #687684;
      --line: #d9e0e6;
      --navy: #263b50;
      --navy-soft: #edf2f6;
      --blue: #426c8d;
      --red: #9a4548;
      --red-soft: #f8eded;
      --orange: #94632b;
      --orange-soft: #faf2e7;
      --green: #3c704e;
      --green-soft: #edf5ef;
      --gray: #596571;
      --gray-soft: #f0f2f4;
      --purple: #755d91;
      --shadow: 0 2px 8px rgba(29, 48, 67, .045);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--canvas);
      color: var(--ink);
      font: 15px/1.6 system-ui, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
    }
    button, select { font: inherit; }
    button { cursor: pointer; }
    .shell { width: min(100% - 48px, 1200px); margin: 0 auto; padding: 26px 0 30px; }
    .top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 24px;
      min-height: 88px;
      padding: 16px 22px;
      border: 1px solid var(--line);
      border-left: 4px solid var(--navy);
      border-radius: 10px;
      background: var(--surface);
      box-shadow: var(--shadow);
    }
    .top h1 { margin: 0; font-size: 24px; line-height: 1.3; letter-spacing: -.035em; }
    .top .workflow { margin: 5px 0 0; color: var(--muted); font-size: 13px; }
    .demo-badge {
      flex: 0 0 auto;
      padding: 6px 10px;
      border: 1px solid #d8e0e6;
      border-radius: 6px;
      background: #f6f8f9;
      color: #536678;
      font-size: 11px;
      font-weight: 700;
    }
    .process {
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 0;
      margin: 15px 0;
      padding: 0;
      border: 1px solid var(--line);
      border-radius: 9px;
      background: var(--surface);
      box-shadow: var(--shadow);
      list-style: none;
    }
    .process-step {
      position: relative;
      display: flex;
      min-width: 0;
      min-height: 69px;
      align-items: center;
      gap: 9px;
      padding: 10px 12px;
      border-right: 1px solid #e7ebee;
    }
    .process-step:last-child { border-right: 0; }
    .process-top {
      display: flex;
      flex: 0 0 auto;
      align-items: center;
      gap: 5px;
      margin: 0;
      color: #778492;
      font-size: 9px;
      font-weight: 750;
      letter-spacing: .015em;
      white-space: nowrap;
    }
    .process-number {
      display: grid;
      width: 22px;
      height: 22px;
      place-items: center;
      border: 1px solid #cdd6dd;
      border-radius: 50%;
      background: #f7f9fa;
      color: #506274;
      font: 11px/1 ui-monospace, SFMono-Regular, Consolas, monospace;
    }
    .process-name { display: block; font-size: 11px; font-weight: 700; line-height: 1.35; }
    .process-step.final { border-left: 2px solid #62816b; background: #f1f6f2; }
    .process-step.final .process-top { color: var(--green); }
    .process-step.final .process-number { border-color: #bfd0c2; background: #e5efe7; color: var(--green); }
    .toolbar {
      display: flex;
      align-items: end;
      gap: 12px;
      margin: 0 0 15px;
      padding: 13px 15px;
      border: 1px solid var(--line);
      border-radius: 9px;
      background: var(--surface);
      box-shadow: var(--shadow);
    }
    .field { display: grid; min-width: 390px; gap: 6px; }
    .field label { color: #64717e; font-size: 10px; font-weight: 750; letter-spacing: .045em; }
    .scenario-select { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    .segments { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 3px; width: 100%; padding: 2px; border: 1px solid #dbe1e6; border-radius: 7px; background: #f3f5f7; }
    .segment-button {
      display: inline-flex;
      width: 100%;
      height: 40px;
      min-height: 40px;
      align-items: center;
      justify-content: center;
      padding: 0 10px;
      border: 1px solid transparent;
      border-radius: 5px;
      background: transparent;
      color: #586674;
      font-size: 12px;
      font-weight: 650;
      line-height: 1;
      white-space: nowrap;
    }
    .segment-button[aria-pressed="true"] { border-color: #d5dde3; background: #fff; color: var(--navy); box-shadow: 0 1px 2px rgba(34, 51, 68, .08); }
    .button {
      display: inline-flex;
      height: 46px;
      flex: 0 0 auto;
      align-items: center;
      justify-content: center;
      padding: 0 15px;
      border: 1px solid var(--navy);
      border-radius: 6px;
      background: var(--navy);
      color: #fff;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }
    .button:hover { background: #304b66; }
    .button.secondary { border-color: #cfd8df; background: #fff; color: #405364; }
    .button.secondary:hover { background: #f6f8f9; }
    .button:disabled { cursor: wait; opacity: .56; }
    .button:focus-visible, .segment-button:focus-visible { outline: 3px solid #8bb0c9; outline-offset: 2px; }
    .status { margin-left: auto; color: var(--muted); font-size: 11px; white-space: nowrap; }
    .status.error { color: var(--red); }
    .comparison { margin: 0 0 14px; padding: 16px 18px; border: 1px solid var(--line); border-radius: 9px; background: var(--surface); box-shadow: var(--shadow); }
    .comparison h2 { margin: 0 0 9px; font-size: 13px; font-weight: 750; }
    .table-wrap { overflow: auto; }
    table { width: 100%; border-collapse: collapse; text-align: left; font-size: 12px; }
    th { color: #64717e; font-size: 10px; font-weight: 750; }
    th, td { padding: 9px 11px; border-bottom: 1px solid #e9edf0; }
    tbody tr:nth-child(even) { background: #f7f8f9; }
    tbody tr:last-child td { border-bottom: 0; }
    .result-match, .result-mismatch { display: inline-block; min-width: 40px; padding: 3px 8px; border-radius: 4px; background: var(--green-soft); color: var(--green); font-size: 10px; font-weight: 750; text-align: center; }
    .result-mismatch { background: var(--red-soft); color: var(--red); }
    .cards { display: grid; gap: 14px; }
    .result-card { overflow: hidden; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); box-shadow: var(--shadow); }
    .card-head { display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 11px 17px; border-bottom: 1px solid #e5e9ec; background: #f8f9fa; }
    .case-title { margin: 0; font-size: 13px; font-weight: 750; }
    .case-meta { color: var(--muted); font: 11px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; }
    .card-body { padding: 16px; }
    .result-layout { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(280px, .85fr); gap: 14px 22px; }
    .left-column, .right-column { display: flex; min-width: 0; flex-direction: column; gap: 11px; }
    .panel { min-width: 0; padding: 13px 15px; border: 1px solid #e2e7ea; border-radius: 7px; background: #fff; }
    .section-title { margin: 0 0 8px; color: #5d6a76; font-size: 11px; font-weight: 750; letter-spacing: .025em; }
    .list { margin: 0; padding-left: 18px; font-size: 12px; line-height: 1.7; }
    .list li + li { margin-top: 5px; }
    .empty { margin: 0; color: var(--muted); font-size: 12px; }
    .decision-card { display: flex; min-height: 78px; align-items: center; justify-content: space-between; gap: 12px; padding: 13px 16px; border: 1px solid transparent; border-left-width: 4px; border-radius: 7px; }
    .decision-caption { display: block; margin-bottom: 2px; color: #697683; font-size: 10px; font-weight: 700; }
    .decision-label { display: block; font-size: 21px; font-weight: 800; letter-spacing: -.025em; line-height: 1.3; }
    .label.takeover { border-color: #ead2d3; border-left-color: #a74c50; background: var(--red-soft); color: #87393e; }
    .label.shared { border-color: #ebddc8; border-left-color: #ae7c37; background: var(--orange-soft); color: #80571e; }
    .label.false { border-color: #d3e2d6; border-left-color: #558166; background: var(--green-soft); color: #315e3e; }
    .label.review { border-color: #dce1e5; border-left-color: #7c8791; background: var(--gray-soft); color: #4f5b66; }
    .match-pill { flex: 0 0 auto; padding: 4px 8px; border: 1px solid #cedfd2; border-radius: 4px; background: #f5f9f5; color: var(--green); font-size: 10px; font-weight: 750; white-space: nowrap; }
    .match-pill.mismatch { border-color: #e5d0d0; background: #fbf4f4; color: var(--red); }
    .summary-copy { margin: 0; font-size: 12px; line-height: 1.75; }
    .notice { padding: 13px 15px; border: 1px solid #e2e7ea; border-radius: 7px; background: #fff; }
    .notice h3 { margin: 0 0 8px; color: #5d6a76; font-size: 11px; font-weight: 750; }
    .notice p { margin: 0; font-size: 12px; line-height: 1.75; }
    .notice ul { font-size: 12px; line-height: 1.7; }
    .notice ul li + li { margin-top: 5px; }
    .log-check { border-left: 4px solid #507b9b; background: #f8fafb; }
    .notice.review-box { border-left: 4px solid #548065; background: #f8faf8; }
    .human-line { margin: 0 0 8px !important; color: #426b4d; font-size: 10px; font-weight: 750; }
    .evidence-list { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
    .evidence-item { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: start; gap: 3px; font-size: 12px; line-height: 1.7; }
    .time-chip { display: inline-block; min-width: 48px; margin-right: 6px; padding: 2px 5px; border: 1px solid #dce2e6; border-radius: 4px; background: #f4f6f7; color: #526170; font: 10px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; text-align: center; white-space: nowrap; }
    code, .mono { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: .94em; }
    .timeline-panel { grid-column: 1 / -1; padding-top: 14px; }
    .timeline { position: relative; display: grid; gap: 0; margin: 0; padding: 5px 0 0; list-style: none; }
    .timeline::before { position: absolute; top: 10px; bottom: 9px; left: 74px; width: 1px; background: #d7dee3; content: ""; }
    .timeline li { position: relative; display: grid; grid-template-columns: 61px minmax(0, 1fr); gap: 27px; padding: 0 0 12px; }
    .timeline li:last-child { padding-bottom: 0; }
    .timeline li::before { position: absolute; top: 7px; left: 70px; width: 9px; height: 9px; border: 2px solid #788998; border-radius: 50%; background: #fff; content: ""; }
    .timeline li.failure::before { border-color: #ad5458; background: #ad5458; }
    .timeline li.success::before { border-color: #4c7392; background: #4c7392; }
    .timeline li.password::before { border-color: #b17c3a; background: #b17c3a; }
    .timeline li.transfer::before { border-color: var(--purple); background: var(--purple); }
    .time { color: #526272; font: 10px/1.7 ui-monospace, SFMono-Regular, Consolas, monospace; }
    .event-text { font-size: 12px; line-height: 1.55; }
    .source { display: inline-block; margin-top: 3px; color: #77838e; font: 10px/1.4 ui-monospace, SFMono-Regular, Consolas, monospace; }
    .empty-state { padding: 34px 20px; border: 1px dashed #cbd4db; border-radius: 9px; background: #fff; color: #657380; font-size: 13px; text-align: center; }
    .footer { margin-top: 16px; padding: 11px 2px 0; border-top: 1px solid #d7dee3; color: #6e7983; font-size: 10px; text-align: center; }
    .error { color: var(--red); }
    .hidden { display: none !important; }
    @media (max-width: 900px) {
      .process { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .process-step:nth-child(3) { border-right: 0; }
      .process-step:nth-child(n+4) { border-top: 1px solid #e7ebee; }
      .toolbar { flex-wrap: wrap; }
      .status { width: 100%; margin: 0; }
      .result-layout { grid-template-columns: minmax(0, 1fr); }
      .timeline-panel { grid-column: auto; }
    }
    @media (max-width: 600px) {
      .shell { width: min(100% - 28px, 1200px); padding-top: 14px; }
      .top { align-items: flex-start; flex-direction: column; gap: 10px; padding: 15px; }
      .top h1 { font-size: 20px; }
      .process { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .process-step { min-height: 62px; }
      .process-step:nth-child(3) { border-right: 1px solid #e7ebee; }
      .process-step:nth-child(2n) { border-right: 0; }
      .process-step:nth-child(n+3) { border-top: 1px solid #e7ebee; }
      .toolbar { align-items: stretch; flex-direction: column; }
      .field { min-width: 0; }
      .button { width: 100%; height: 42px; }
      .decision-card { align-items: flex-start; flex-direction: column; }
      .timeline::before { left: 66px; }
      .timeline li { grid-template-columns: 53px minmax(0, 1fr); gap: 24px; }
      .timeline li::before { left: 62px; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <header class="top">
      <div>
        <h1>계정 도용 신고 초동 조사 에이전트</h1>
        <p class="workflow">가천대 × ENSAPIA AI 해커톤 · 과제 02</p>
      </div>
      <span class="demo-badge">샘플 데이터 기반 데모</span>
    </header>
    <ol class="process" aria-label="업무 처리 순서">
      <li class="process-step"><span class="process-top"><span class="process-number">1</span>에이전트</span><span class="process-name">신고 접수</span></li>
      <li class="process-step"><span class="process-top"><span class="process-number">2</span>에이전트</span><span class="process-name">로그 조회</span></li>
      <li class="process-step"><span class="process-top"><span class="process-number">3</span>에이전트</span><span class="process-name">타임라인 재구성</span></li>
      <li class="process-step"><span class="process-top"><span class="process-number">4</span>에이전트</span><span class="process-name">규칙 기반 판단</span></li>
      <li class="process-step"><span class="process-top"><span class="process-number">5</span>에이전트</span><span class="process-name">조치안·답변 초안</span></li>
      <li class="process-step final"><span class="process-top"><span class="process-number">6</span>최종 확인</span><span class="process-name">사람 최종 확인</span></li>
    </ol>
    <section class="toolbar" aria-label="조사 실행">
      <div class="field">
        <label>조사 시나리오</label>
        <select class="scenario-select" id="scenario" tabindex="-1" aria-hidden="true"></select>
        <div class="segments" id="scenario-buttons" role="group" aria-label="조사 시나리오 선택"></div>
      </div>
      <button class="button" id="run-one">조사 실행</button>
      <button class="button secondary" id="run-all">세 시나리오 전체 실행</button>
      <span class="status" id="status" role="status">시나리오를 선택하고 조사를 실행하세요.</span>
    </section>
    <section id="comparison" class="comparison hidden" aria-live="polite"></section>
    <section id="results" class="cards" aria-live="polite"><div class="empty-state">시나리오를 고르고 조사 실행을 누르세요</div></section>
    <footer class="footer">샘플 데이터 기반 데모이며 실제 운영 로그가 아닙니다 · 핵심 판단은 규칙 기반이며 조치 실행은 사람이 합니다</footer>
  </main>
  <script>
    const scenarioSelect=document.querySelector('#scenario');
    const results=document.querySelector('#results');
    const comparison=document.querySelector('#comparison');
    const statusNode=document.querySelector('#status');
    const scenarioButtons=document.querySelector('#scenario-buttons');
    const $=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
    async function api(url){const response=await fetch(url);const body=await response.json();if(!response.ok)throw new Error(body.error||'요청을 처리하지 못했습니다.');return body;}
    function setBusy(busy,message){document.querySelectorAll('button').forEach(button=>button.disabled=busy);statusNode.textContent=message;statusNode.classList.remove('error');}
    function addList(parent,items,emptyText){if(!items||items.length===0){parent.append($('p','empty',emptyText));return;}const ul=$('ul','list');items.forEach(item=>ul.append($('li','',item)));parent.append(ul);}
    function addPanel(parent,title,items,emptyText,cls=''){const panel=$('section','panel '+cls);panel.append($('h3','section-title',title));addList(panel,items,emptyText);parent.append(panel);}
    function appendFormattedText(parent,text){const pattern=/((?:\d{1,3}\.){3}\d{1,3}|device-[\w-]+|avatar_[\w-]+|(?:logins|account_events|item_transfers|relations)\.json|\b\d{2}:\d{2}(?::\d{2})?\b)/g;let offset=0;for(const match of text.matchAll(pattern)){parent.append(document.createTextNode(text.slice(offset,match.index)));parent.append($('code','',match[0]));offset=match.index+match[0].length;}parent.append(document.createTextNode(text.slice(offset)));}
    function evidenceTime(text){const match=text.match(/^(\d{2}:\d{2}(?:~\d{2}:\d{2})?)(?:\s+)(.*)$/);return match?{time:match[1],text:match[2]}:{time:'근거',text};}
    function addEvidencePanel(parent,title,items,emptyText,relatedEvidence=[]){const panel=$('section','panel');panel.append($('h3','section-title',title));if(!items||!items.length){panel.append($('p','empty',emptyText));parent.append(panel);return;}const ul=$('ul','evidence-list');items.forEach((text,index)=>{const li=$('li','evidence-item');const context=relatedEvidence.length?evidenceTime(relatedEvidence[index%relatedEvidence.length]).time:'근거';li.append($('span','time-chip',evidenceTime(text).time==='근거'?context:evidenceTime(text).time));const copy=$('span','evidence-copy');appendFormattedText(copy,evidenceTime(text).text);li.append(copy);ul.append(li);});panel.append(ul);parent.append(panel);}
    function renderComparison(rows){comparison.replaceChildren();comparison.append($('h2','', '세 시나리오 판단 결과'));const wrap=$('div','table-wrap');const table=$('table');const thead=$('thead');const head=$('tr');['시나리오','기대 라벨','판단 결과','일치 여부'].forEach(v=>head.append($('th','',v)));thead.append(head);table.append(thead);const tbody=$('tbody');rows.forEach(row=>{const tr=$('tr');[row.scenario_label,row.expected_label,row.label,row.matches?'일치':'불일치'].forEach((v,i)=>{const td=$('td');if(i===3){td.append($('span',row.matches?'result-match':'result-mismatch',v));}else td.textContent=v;tr.append(td);});tbody.append(tr);});table.append(tbody);wrap.append(table);comparison.append(wrap);comparison.classList.remove('hidden');}
    function renderTimeline(parent,rows){const section=$('section','panel timeline-panel');section.append($('h3','section-title','타임라인 요약'));if(!rows.length){section.append($('p','empty','피해 추정일 당일 타임라인 기록이 없습니다.'));parent.append(section);return;}const list=$('ol','timeline');rows.forEach(row=>{const li=$('li');if(row.text.includes('로그인 실패'))li.classList.add('failure');else if(row.text.includes('로그인 성공'))li.classList.add('success');else if(row.text.includes('비밀번호 변경'))li.classList.add('password');else li.classList.add('transfer');li.append($('time','time',row.time));const copy=$('div');const text=$('div','event-text');appendFormattedText(text,row.text);copy.append(text);copy.append($('span','source',row.source));li.append(copy);list.append(li);});section.append(list);parent.append(section);}
    function renderCard(item){const card=$('article','result-card');const head=$('header','card-head');head.append($('h2','case-title',item.scenario_label));head.append($('div','case-meta',`피해 추정일 ${item.incident_date}`));card.append(head);
      const body=$('div','card-body');const layout=$('div','result-layout');const left=$('div','left-column');const right=$('div','right-column');const slug=item.label==='도용'?'takeover':item.label==='계정 공유 의심'?'shared':item.label==='오신고'?'false':'review';const decision=$('section',`decision-card label ${slug}`);const decisionText=$('div');decisionText.append($('span','decision-caption','판단 라벨'));decisionText.append($('strong','decision-label',item.label));decision.append(decisionText);decision.append($('span',`match-pill ${item.matches?'':'mismatch'}`,item.matches?'정답 일치 ✓':`기대 라벨 ${item.expected_label} · 불일치`));left.append(decision);
      addEvidencePanel(left,'핵심 근거',item.core_evidence,'판정을 확정할 핵심 근거가 부족합니다.');addEvidencePanel(left,'다른 라벨이 아닌 이유',item.other_label_reasons,'추가 확인이 필요합니다.',item.core_evidence);
      const check=$('section','panel notice log-check');check.append($('h3','section-title','오판 시 확인할 로그'));const checkText=$('p','');appendFormattedText(checkText,item.logs_to_check||'로그를 추가 대조해 판정을 재검토합니다.');check.append(checkText);left.append(check);
      const summary=$('section','panel');summary.append($('h3','section-title','신고 요약'));const summaryText=$('p','summary-copy');appendFormattedText(summaryText,`계정 ${item.account} · 피해 추정일 ${item.incident_date} · 피해 아이템 ${item.item_names.join(', ')||'기재 없음'}`);summary.append(summaryText);right.append(summary);
      const human=$('section','panel notice review-box');human.append($('p','human-line','조치 실행은 사람이 합니다'));human.append($('h3','section-title','사람 최종 확인 지점'));addList(human,item.human_review,'사람 최종 확인이 필요합니다.');right.append(human);
      addPanel(right,'조치안',item.action_plan,'제안할 조치안이 없습니다.');addPanel(right,'유저 답변 초안',[item.response_draft],'답변 초안이 없습니다.');layout.append(left,right);renderTimeline(layout,item.timeline);body.append(layout);card.append(body);return card;}
    function renderResults(items){results.replaceChildren();items.forEach(item=>results.append(renderCard(item)));}
    async function runOne(){setBusy(true,'조사 중…');comparison.classList.add('hidden');try{const data=await api(`/api/run?scenario=${encodeURIComponent(scenarioSelect.value)}`);renderResults([data]);statusNode.textContent='조사가 완료됐습니다.';}catch(error){statusNode.textContent=error.message;statusNode.classList.add('error');}finally{document.querySelectorAll('button').forEach(button=>button.disabled=false);}}
    async function runAll(){setBusy(true,'조사 중…');try{const data=await api('/api/run_all');renderComparison(data.summary);renderResults(data.results);statusNode.textContent='세 시나리오 조사가 완료됐습니다.';}catch(error){statusNode.textContent=error.message;statusNode.classList.add('error');}finally{document.querySelectorAll('button').forEach(button=>button.disabled=false);}}
    document.querySelector('#run-one').addEventListener('click',runOne);document.querySelector('#run-all').addEventListener('click',runAll);
    api('/api/scenarios').then(data=>{data.scenarios.forEach((item,index)=>{const option=$('option','',item.label);option.value=item.name;scenarioSelect.append(option);const button=$('button','segment-button',item.label);button.type='button';button.setAttribute('aria-pressed',index===0?'true':'false');button.addEventListener('click',()=>{scenarioSelect.value=item.name;scenarioButtons.querySelectorAll('button').forEach(candidate=>candidate.setAttribute('aria-pressed',candidate===button?'true':'false'));});scenarioButtons.append(button);});if(data.scenarios.length)scenarioSelect.value=data.scenarios[0].name;}).catch(error=>{scenarioSelect.append($('option','',error.message));statusNode.textContent=error.message;statusNode.classList.add('error');});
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
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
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
