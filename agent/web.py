#!/usr/bin/env python3
"""표준 라이브러리 HTTP 서버로 초동 조사 웹 화면을 제공한다."""

import json
import os
from datetime import date, datetime, time, timedelta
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
  <meta name="color-scheme" content="dark">
  <meta name="description" content="시나리오 기반 계정 도용 신고 초동 조사 결과와 근거를 확인하는 운영 콘솔입니다.">
  <title>계정 도용 신고 초동 조사 에이전트</title>
  <style>
    /* Hallmark · v2.0.0 · redesign: full · scope: app · theme: Vantage · vantage: terrain/steel · palette: restrained · genre: modern-minimal */
    /* Critique · replace stacked pale cards with a quiet incident workspace; keep the six-step investigation and evidence hierarchy. */
    :root {
      --canvas: oklch(14% 0.014 238);
      --surface: oklch(18% 0.015 238);
      --surface-raised: oklch(22% 0.016 238);
      --surface-selected: oklch(25% 0.02 238);
      --ink: oklch(94% 0.008 230);
      --ink-soft: oklch(82% 0.012 230);
      --muted: oklch(68% 0.016 230);
      --line: oklch(31% 0.015 238);
      --line-strong: oklch(40% 0.018 238);
      --accent: oklch(89% 0.19 126);
      --accent-hover: oklch(93% 0.17 126);
      --accent-ink: oklch(19% 0.04 126);
      --focus: oklch(89% 0.19 126);
      --red: oklch(76% 0.12 25);
      --red-soft: oklch(24% 0.035 25);
      --orange: oklch(80% 0.11 70);
      --orange-soft: oklch(25% 0.035 70);
      --green: oklch(79% 0.1 145);
      --green-soft: oklch(24% 0.035 145);
      --blue: oklch(78% 0.09 235);
      --blue-soft: oklch(23% 0.03 235);
      --purple: oklch(76% 0.09 300);
      --gray-soft: oklch(25% 0.012 238);
      --font-body: system-ui, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Consolas, monospace;
      --space-1: 4px;
      --space-2: 8px;
      --space-3: 12px;
      --space-4: 16px;
      --space-5: 24px;
      --space-6: 32px;
      --radius: 6px;
    }
    html, body { overflow-x: clip; }
    * { box-sizing: border-box; }
    html { background: var(--canvas); scrollbar-color: var(--line-strong) var(--canvas); caret-color: var(--accent); }
    body { margin: 0; background: var(--canvas); color: var(--ink); font: 14px/1.6 var(--font-body); }
    button, select { font: inherit; }
    button { cursor: pointer; }
    ::selection { background: var(--accent); color: var(--accent-ink); }
    .shell { width: min(100% - 48px, 1440px); margin: 0 auto; padding: var(--space-6) 0; }
    .top { display: flex; min-width: 0; align-items: center; justify-content: space-between; gap: var(--space-5); padding: 0 0 var(--space-5); border-bottom: 1px solid var(--line); }
    .top h1 { min-width: 0; margin: 0; color: var(--ink); font-size: 24px; font-weight: 620; line-height: 1.25; letter-spacing: -0.02em; overflow-wrap: break-word; text-wrap: balance; }
    .top .workflow { margin: var(--space-1) 0 0; color: var(--muted); font-size: 16px; }
    .demo-badge { flex: 0 0 auto; padding: var(--space-2) var(--space-3); border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); color: var(--ink-soft); font-size: 12px; }
    .process { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); margin: var(--space-4) 0; padding: 0; border-bottom: 1px solid var(--line); list-style: none; }
    .process-step { display: grid; min-width: 0; min-height: 64px; align-content: center; justify-items: start; gap: var(--space-1); padding: var(--space-2) var(--space-3); border: 0; border-bottom: 2px solid transparent; background: transparent; color: var(--ink-soft); text-align: left; }
    .process-step[aria-selected="true"] { border-bottom-color: var(--accent); background: var(--surface); color: var(--ink); }
    .process-top { display: flex; align-items: center; gap: var(--space-2); color: var(--muted); font-size: 12px; white-space: nowrap; }
    .process-number { color: var(--ink-soft); font: 12px/1 var(--font-mono); font-variant-numeric: tabular-nums; }
    .process-name { display: block; font-size: 13px; font-weight: 620; line-height: 1.35; }
    .process-step.final { border-left: 1px solid var(--line-strong); }
    .process-step.final .process-top { color: var(--green); }
    .process-step.final[aria-selected="true"] { border-bottom-color: var(--green); background: var(--green-soft); }
    .step-navigation { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); margin: 0 0 var(--space-4); }
    .step-counter { color: var(--muted); font: 12px/1.5 var(--font-mono); font-variant-numeric: tabular-nums; }
    .step-actions { display: flex; align-items: center; gap: var(--space-2); }
    .step-actions .button { height: 40px; }
    .step-content { display: grid; gap: var(--space-5); }
    .stage-scenario { min-width: 0; }
    .stage-scenario-head { display: flex; align-items: baseline; justify-content: space-between; gap: var(--space-4); padding: 0 0 var(--space-3); border-bottom: 1px solid var(--line); }
    .stage-scenario-head h3 { margin: 0; color: var(--ink); font-size: 18px; font-weight: 620; }
    .stage-scenario-head span { color: var(--muted); font: 12px/1.4 var(--font-mono); }
    .stage-inner { display: grid; gap: var(--space-4); padding: var(--space-4) 0 0; }
    .stage-panel { min-width: 0; padding: var(--space-4); border: 1px solid var(--line); border-radius: 2px; background: var(--surface-raised); color: var(--ink); }
    .stage-panel h4 { margin: 0 0 var(--space-3); color: var(--ink-soft); font-size: 13px; font-weight: 620; }
    .report-table, .raw-table { width: 100%; border-collapse: collapse; text-align: left; font-size: 13px; }
    .report-table th, .report-table td, .raw-table th, .raw-table td { padding: var(--space-2) var(--space-3); border: 1px solid var(--line); vertical-align: top; }
    .report-table th { width: 160px; background: var(--surface-raised); color: var(--ink-soft); font-size: 12px; font-weight: 550; }
    .raw-table-wrap { overflow: auto; }
    .file-details { border-top: 1px solid var(--line); }
    .file-details:last-of-type { border-bottom: 1px solid var(--line); }
    .file-details summary { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); padding: var(--space-3) 0; color: var(--ink); cursor: pointer; font-size: 13px; font-weight: 620; list-style-position: inside; }
    .file-count { color: var(--muted); font: 12px/1.5 var(--font-mono); font-variant-numeric: tabular-nums; font-weight: 400; }
    .file-body { padding: 0 0 var(--space-4); }
    .file-note { margin: 0 0 var(--space-3); color: var(--muted); font-size: 12px; }
    .file-body h5 { margin: var(--space-4) 0 var(--space-2); color: var(--ink-soft); font-size: 12px; font-weight: 550; }
    .condition-explainer { margin: 0; color: var(--ink-soft); font-size: 13px; }
    .condition-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-3); }
    .condition-group { min-width: 0; padding: var(--space-4); border-bottom: 1px solid var(--line); background: transparent; }
    .condition-group.selected { border-color: var(--accent); background: var(--surface-selected); }
    .condition-head { display: flex; align-items: center; justify-content: space-between; gap: var(--space-2); margin-bottom: var(--space-3); }
    .condition-head h4 { min-width: 0; margin: 0; color: var(--ink); font-size: 14px; font-weight: 620; overflow-wrap: break-word; }
    .condition-total { flex: 0 0 auto; padding: var(--space-1) var(--space-2); border-radius: 3px; background: var(--gray-soft); color: var(--ink-soft); font-size: 12px; white-space: nowrap; }
    .condition-total.pass { background: var(--green-soft); color: var(--green); }
    .condition-list { display: grid; gap: var(--space-2); margin: 0; padding: 0; list-style: none; }
    .condition-item { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: var(--space-2); align-items: start; color: var(--ink-soft); font-size: 13px; line-height: 1.5; }
    .check-mark { display: grid; width: 18px; height: 18px; place-items: center; border-radius: 3px; background: var(--red-soft); color: var(--red); font-size: 12px; font-weight: 700; }
    .check-mark.met { background: var(--green-soft); color: var(--green); }
    .checklist { display: grid; gap: var(--space-2); margin: 0; padding: 0; list-style: none; }
    .checklist li { display: grid; grid-template-columns: 18px minmax(0, 1fr); gap: var(--space-2); align-items: start; color: var(--ink-soft); font-size: 13px; }
    .check-square { width: 14px; height: 14px; margin-top: var(--space-1); border: 1px solid var(--muted); border-radius: 2px; }
    .stage-footnote { margin: 0; color: var(--muted); font-size: 13px; }
    .full-view.hidden, .staged-view.hidden, .step-navigation.hidden, .process.hidden { display: none !important; }
    .toolbar { display: grid; grid-template-columns: minmax(0, 1fr) auto auto minmax(180px, .7fr); align-items: end; gap: var(--space-3); margin: var(--space-4) 0; padding: var(--space-4); border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); }
    .field { display: grid; min-width: 0; gap: var(--space-2); }
    .field label { color: var(--ink-soft); font-size: 13px; font-weight: 550; }
    .scenario-select { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    .segments { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-1); width: 100%; padding: var(--space-1); border: 1px solid var(--line); border-radius: var(--radius); background: var(--canvas); }
    .segment-button { display: inline-flex; width: 100%; min-width: 0; height: 40px; align-items: center; justify-content: center; padding: 0 var(--space-2); border: 1px solid transparent; border-radius: 3px; background: transparent; color: var(--ink-soft); font-size: 13px; font-weight: 550; line-height: 1; white-space: nowrap; }
    .segment-button[aria-pressed="true"] { border-color: var(--line-strong); background: var(--surface-raised); color: var(--ink); }
    .button { display: inline-flex; min-width: 0; height: 40px; flex: 0 0 auto; align-items: center; justify-content: center; padding: 0 var(--space-4); border: 1px solid var(--accent); border-radius: 3px; background: var(--accent); color: var(--accent-ink); font-size: 13px; font-weight: 650; white-space: nowrap; }
    .button:hover { background: var(--accent-hover); }
    .button:active, .segment-button:active, .process-step:active { transform: translateY(1px); }
    .button.secondary { border-color: var(--line-strong); background: transparent; color: var(--ink); }
    .button.secondary:hover { background: var(--surface-raised); }
    .button:disabled { border-color: var(--line); background: var(--surface-raised); color: var(--muted); cursor: not-allowed; opacity: .58; }
    :where(button, summary, select, a):focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
    .status { min-width: 0; margin: 0; color: var(--muted); font-size: 13px; text-align: right; }
    .status.error { color: var(--red); }
    .comparison { margin: 0 0 var(--space-4); padding: var(--space-4); border: 1px solid var(--line); border-radius: 2px; background: var(--surface-raised); }
    .comparison h2 { margin: 0 0 var(--space-3); color: var(--ink); font-size: 16px; font-weight: 620; }
    .table-wrap { overflow: auto; }
    table { width: 100%; border-collapse: collapse; text-align: left; font-size: 13px; }
    th { color: var(--ink-soft); font-size: 12px; font-weight: 550; }
    th, td { padding: var(--space-3); border-bottom: 1px solid var(--line); }
    tbody tr:nth-child(even) { background: var(--surface-raised); }
    tbody tr:last-child td { border-bottom: 0; }
    .result-match, .result-mismatch { display: inline-block; min-width: 48px; padding: var(--space-1) var(--space-2); border-radius: 3px; background: var(--green-soft); color: var(--green); font-size: 12px; font-weight: 620; text-align: center; }
    .result-mismatch { background: var(--red-soft); color: var(--red); }
    .cards { display: grid; gap: var(--space-6); }
    .result-card { min-width: 0; }
    .card-head { display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-4); padding: 0 0 var(--space-3); border-bottom: 1px solid var(--line); }
    .case-title { margin: 0; color: var(--ink); font-size: 16px; font-weight: 620; }
    .case-meta { color: var(--muted); font: 12px/1.5 var(--font-mono); font-variant-numeric: tabular-nums; }
    .card-body { padding: 0; }
    .result-layout { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(260px, .8fr); gap: var(--space-4) var(--space-6); }
    .left-column, .right-column { display: flex; min-width: 0; flex-direction: column; gap: var(--space-3); }
    .panel { min-width: 0; padding: var(--space-4); border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); color: var(--ink); }
    .section-title { margin: 0 0 var(--space-3); color: var(--ink-soft); font-size: 13px; font-weight: 620; }
    .list { margin: 0; padding-left: var(--space-5); color: var(--ink-soft); font-size: 13px; line-height: 1.65; }
    .list li + li { margin-top: var(--space-2); }
    .empty { margin: 0; color: var(--muted); font-size: 13px; }
    .decision-card { display: flex; min-height: 88px; align-items: center; justify-content: space-between; gap: var(--space-3); padding: var(--space-4); border: 1px solid currentColor; border-radius: var(--radius); }
    .decision-caption { display: block; margin-bottom: var(--space-1); color: var(--ink-soft); font-size: 13px; font-weight: 550; }
    .decision-label { display: block; color: inherit; font-size: 24px; font-weight: 650; line-height: 1.3; overflow-wrap: break-word; }
    .label.takeover { border-color: var(--red); background: var(--red-soft); color: var(--red); }
    .label.shared { border-color: var(--orange); background: var(--orange-soft); color: var(--orange); }
    .label.false { border-color: var(--green); background: var(--green-soft); color: var(--green); }
    .label.review { border-color: var(--line-strong); background: var(--gray-soft); color: var(--ink-soft); }
    .match-pill { flex: 0 0 auto; padding: var(--space-1) var(--space-2); border: 1px solid var(--green); border-radius: 3px; background: var(--green-soft); color: var(--green); font-size: 12px; font-weight: 620; white-space: nowrap; }
    .match-pill.mismatch { border-color: var(--red); background: var(--red-soft); color: var(--red); }
    .summary-copy { margin: 0; color: var(--ink-soft); font-size: 13px; line-height: 1.65; }
    .notice { padding: var(--space-4); border: 1px solid var(--line); border-radius: 3px; background: var(--surface-raised); }
    .notice h3 { margin: 0 0 var(--space-3); color: var(--ink-soft); font-size: 13px; font-weight: 620; }
    .notice p { margin: 0; color: var(--ink-soft); font-size: 13px; line-height: 1.65; }
    .notice ul { color: var(--ink-soft); font-size: 13px; line-height: 1.65; }
    .notice ul li + li { margin-top: var(--space-2); }
    .log-check { background: var(--blue-soft); }
    .notice.review-box { background: var(--green-soft); }
    .human-line { margin: 0 0 var(--space-2) !important; color: var(--green); font-size: 13px; font-weight: 620; }
    .evidence-list { display: grid; gap: var(--space-3); margin: 0; padding: 0; list-style: none; }
    .evidence-item { display: grid; grid-template-columns: minmax(68px, auto) minmax(0, 1fr); align-items: start; gap: var(--space-3); color: var(--ink-soft); font-size: 13px; line-height: 1.6; }
    .time-chip { display: inline-block; min-width: 68px; padding: var(--space-1) var(--space-2); border: 1px solid var(--line-strong); border-radius: 3px; background: var(--surface-raised); color: var(--ink-soft); font: 12px/1.5 var(--font-mono); font-variant-numeric: tabular-nums; text-align: center; white-space: nowrap; }
    code, .mono { font-family: var(--font-mono); font-size: .94em; }
    .timeline-panel { grid-column: 1 / -1; }
    .timeline { position: relative; display: grid; gap: 0; margin: 0; padding: var(--space-2) 0 0; list-style: none; }
    .timeline::before { position: absolute; top: var(--space-3); bottom: var(--space-2); left: 100px; width: 1px; background: var(--line-strong); content: ""; }
    .timeline li { position: relative; display: grid; grid-template-columns: 84px minmax(0, 1fr); gap: var(--space-6); padding: 0 0 var(--space-4); }
    .timeline li:last-child { padding-bottom: 0; }
    .timeline li::before { position: absolute; top: var(--space-1); left: 96px; width: 9px; height: 9px; border: 2px solid var(--muted); border-radius: 50%; background: var(--canvas); content: ""; }
    .timeline li.failure::before { border-color: var(--red); background: var(--red); }
    .timeline li.success::before { border-color: var(--blue); background: var(--blue); }
    .timeline li.password::before { border-color: var(--orange); background: var(--orange); }
    .timeline li.transfer::before { border-color: var(--purple); background: var(--purple); }
    .time { color: var(--ink-soft); font: 12px/1.6 var(--font-mono); font-variant-numeric: tabular-nums; }
    .event-text { color: var(--ink); font-size: 13px; line-height: 1.55; }
    .source { display: inline-block; margin-top: var(--space-1); color: var(--muted); font: 12px/1.4 var(--font-mono); }
    .empty-state { padding: var(--space-6); border: 1px dashed var(--line-strong); border-radius: var(--radius); background: var(--surface); color: var(--ink-soft); font-size: 14px; text-align: center; }
    .footer { margin-top: var(--space-6); padding: var(--space-3) 0 0; border-top: 1px solid var(--line); color: var(--muted); font-size: 12px; text-align: left; }
    .error { color: var(--red); }
    [hidden], .hidden { display: none !important; }
    @media (max-width: 900px) {
      .toolbar { grid-template-columns: minmax(0, 1fr) auto; }
      .field { grid-column: 1 / -1; }
      .status { grid-column: 1 / -1; text-align: left; }
      .result-layout { grid-template-columns: minmax(0, 1fr); }
      .timeline-panel { grid-column: auto; }
      .condition-grid { grid-template-columns: minmax(0, 1fr); }
    }
    @media (max-width: 680px) {
      .shell { width: min(100% - 32px, 1440px); padding: var(--space-4) 0; }
      .top { align-items: flex-start; flex-direction: column; gap: var(--space-3); }
      .top h1 { font-size: 21px; }
      .process { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .process-step { min-height: 60px; }
      .process-step.final { border-left: 0; }
      .toolbar { grid-template-columns: minmax(0, 1fr); align-items: stretch; }
      .field { grid-column: auto; }
      .button { width: 100%; }
      .decision-card { align-items: flex-start; flex-direction: column; }
      .timeline::before { left: 76px; }
      .timeline li { grid-template-columns: 60px minmax(0, 1fr); gap: var(--space-5); }
      .timeline li::before { left: 72px; }
      .step-navigation { align-items: flex-start; flex-direction: column; }
      .step-actions { width: 100%; }
      .step-actions .button { flex: 1; }
      .report-table th { width: 112px; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <header class="top">
      <div>
        <h1>계정 도용 신고 초동 조사 에이전트</h1>
        <p class="workflow">가천대 × <abbr title="ENSAPIA">ENSAPIA</abbr> AI 해커톤 · 과제 02</p>
      </div>
      <span class="demo-badge">샘플 데이터 기반 데모</span>
    </header>
    <nav id="step-tabs" class="process hidden" role="tablist" aria-label="업무 처리 순서">
      <button class="process-step" type="button" role="tab" data-stage="0" aria-selected="false"><span class="process-top"><span class="process-number">1</span>에이전트</span><span class="process-name">신고 접수</span></button>
      <button class="process-step" type="button" role="tab" data-stage="1" aria-selected="false"><span class="process-top"><span class="process-number">2</span>에이전트</span><span class="process-name">로그 조회</span></button>
      <button class="process-step" type="button" role="tab" data-stage="2" aria-selected="false"><span class="process-top"><span class="process-number">3</span>에이전트</span><span class="process-name">타임라인 재구성</span></button>
      <button class="process-step" type="button" role="tab" data-stage="3" aria-selected="false"><span class="process-top"><span class="process-number">4</span>에이전트</span><span class="process-name">규칙 기반 판단</span></button>
      <button class="process-step" type="button" role="tab" data-stage="4" aria-selected="false"><span class="process-top"><span class="process-number">5</span>에이전트</span><span class="process-name">조치안·답변 초안</span></button>
      <button class="process-step final" type="button" role="tab" data-stage="5" aria-selected="false"><span class="process-top"><span class="process-number">6</span>사람</span><span class="process-name">사람 최종 확인</span></button>
    </nav>
    <div id="step-navigation" class="step-navigation hidden">
      <span id="stage-counter" class="step-counter"></span>
      <div class="step-actions">
        <button id="previous-stage" class="button secondary" type="button">이전</button>
        <button id="next-stage" class="button secondary" type="button">다음</button>
        <button id="show-full-view" class="button" type="button">전체 보기</button>
      </div>
    </div>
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
    <section id="staged-view" class="staged-view hidden" aria-live="polite"><div id="stage-content" class="step-content"></div></section>
    <div id="full-view" class="full-view">
      <section id="comparison" class="comparison hidden" aria-live="polite"></section>
      <section id="results" class="cards" aria-live="polite"><div class="empty-state">시나리오를 고르고 조사 실행을 누르세요</div></section>
    </div>
    <footer class="footer">샘플 데이터 기반 데모이며 실제 운영 로그가 아닙니다 · 핵심 판단은 규칙 기반이며 조치 실행은 사람이 합니다</footer>
  </main>
  <script>
    const scenarioSelect=document.querySelector('#scenario');
    const scenarioButtons=document.querySelector('#scenario-buttons');
    const results=document.querySelector('#results');
    const comparison=document.querySelector('#comparison');
    const statusNode=document.querySelector('#status');
    const stepTabs=document.querySelector('#step-tabs');
    const stepNavigation=document.querySelector('#step-navigation');
    const stageCounter=document.querySelector('#stage-counter');
    const stageContent=document.querySelector('#stage-content');
    const stagedView=document.querySelector('#staged-view');
    const fullView=document.querySelector('#full-view');
    const stageNames=['신고 접수','로그 조회','타임라인 재구성','규칙 기반 판단','조치안·답변 초안','사람 최종 확인'];
    let stagedResults=[];
    let activeStage=0;

    const $=(tag,cls,text)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(text!==undefined)node.textContent=text;return node;};
    async function api(url){const response=await fetch(url);const body=await response.json();if(!response.ok)throw new Error(body.error||'요청을 처리하지 못했습니다.');return body;}
    function setBusy(busy,message){document.querySelectorAll('button').forEach(button=>button.disabled=busy);statusNode.textContent=message;statusNode.classList.remove('error');}
    function appendFormattedText(parent,text){const pattern=/((?:\d{1,3}\.){3}\d{1,3}|device-[\w-]+|avatar_[\w-]+|(?:logins|account_events|item_transfers|access_summary|relations)\.json|\b\d{2}:\d{2}(?::\d{2})?\b)/g;let offset=0;for(const match of text.matchAll(pattern)){parent.append(document.createTextNode(text.slice(offset,match.index)));parent.append($('code','',match[0]));offset=match.index+match[0].length;}parent.append(document.createTextNode(text.slice(offset)));}
    function evidenceTime(text){const match=text.match(/^(\d{2}:\d{2}(?:~\d{2}:\d{2})?)(?:\s+)(.*)$/);return match?{time:match[1],text:match[2]}:{time:'근거',text};}
    function addList(parent,items,emptyText){if(!items||items.length===0){parent.append($('p','empty',emptyText));return;}const list=$('ul','list');items.forEach(item=>list.append($('li','',item)));parent.append(list);}
    function addPanel(parent,title,items,emptyText,cls=''){const panel=$('section','panel '+cls);panel.append($('h3','section-title',title));addList(panel,items,emptyText);parent.append(panel);}
    function addEvidencePanel(parent,title,items,emptyText,relatedEvidence=[]){const panel=$('section','panel');panel.append($('h3','section-title',title));if(!items||!items.length){panel.append($('p','empty',emptyText));parent.append(panel);return;}const list=$('ul','evidence-list');items.forEach((text,index)=>{const row=$('li','evidence-item');const relatedTime=relatedEvidence.length?evidenceTime(relatedEvidence[index%relatedEvidence.length]).time:'근거';row.append($('span','time-chip',evidenceTime(text).time==='근거'?relatedTime:evidenceTime(text).time));const copy=$('span','evidence-copy');appendFormattedText(copy,evidenceTime(text).text);row.append(copy);list.append(row);});panel.append(list);parent.append(panel);}
    function renderComparison(rows){comparison.replaceChildren();comparison.append($('h2','','세 시나리오 판단 결과'));const wrap=$('div','table-wrap');const table=$('table');const head=$('tr');['시나리오','기대 라벨','판단 결과','일치 여부'].forEach(label=>head.append($('th','',label)));const thead=$('thead');thead.append(head);table.append(thead);const body=$('tbody');rows.forEach(row=>{const tr=$('tr');[row.scenario_label,row.expected_label,row.label,row.matches?'일치':'불일치'].forEach((value,index)=>{const cell=$('td');if(index===3)cell.append($('span',row.matches?'result-match':'result-mismatch',value));else cell.textContent=value;tr.append(cell);});body.append(tr);});table.append(body);wrap.append(table);comparison.append(wrap);comparison.classList.remove('hidden');}
    function renderTimeline(parent,rows){const section=$('section','panel timeline-panel');section.append($('h3','section-title','타임라인 요약'));if(!rows.length){section.append($('p','empty','피해 추정일 당일 타임라인 기록이 없습니다.'));parent.append(section);return;}const list=$('ol','timeline');rows.forEach(row=>{const entry=$('li');if(row.text.includes('로그인 실패'))entry.classList.add('failure');else if(row.text.includes('로그인 성공'))entry.classList.add('success');else if(row.text.includes('비밀번호 변경'))entry.classList.add('password');else entry.classList.add('transfer');entry.append($('time','time',row.time));const detail=$('div');const text=$('div','event-text');appendFormattedText(text,row.text);detail.append(text);detail.append($('span','source',row.source));entry.append(detail);list.append(entry);});section.append(list);parent.append(section);}
    function renderFullCard(item){const card=$('article','result-card');const head=$('header','card-head');head.append($('h2','case-title',item.scenario_label));head.append($('div','case-meta',`피해 추정일 ${item.incident_date}`));card.append(head);const body=$('div','card-body');const layout=$('div','result-layout');const left=$('div','left-column');const right=$('div','right-column');const tone=item.label==='도용'?'takeover':item.label==='계정 공유 의심'?'shared':item.label==='오신고'?'false':'review';const decision=$('section',`decision-card label ${tone}`);const decisionText=$('div');decisionText.append($('span','decision-caption','판단 라벨'));decisionText.append($('strong','decision-label',item.label));decision.append(decisionText);decision.append($('span',`match-pill ${item.matches?'':'mismatch'}`,item.matches?'정답 일치 ✓':`기대 라벨 ${item.expected_label} · 불일치`));left.append(decision);addEvidencePanel(left,'핵심 근거',item.core_evidence,'판정을 확정할 핵심 근거가 부족합니다.');addEvidencePanel(left,'다른 라벨이 아닌 이유',item.other_label_reasons,'추가 확인이 필요합니다.',item.core_evidence);const logPanel=$('section','panel notice log-check');logPanel.append($('h3','section-title','오판 시 확인할 로그'));const logText=$('p','');appendFormattedText(logText,item.logs_to_check||'로그를 추가 대조해 판정을 재검토합니다.');logPanel.append(logText);left.append(logPanel);const summary=$('section','panel');summary.append($('h3','section-title','신고 요약'));const summaryText=$('p','summary-copy');appendFormattedText(summaryText,`계정 ${item.account} · 피해 추정일 ${item.incident_date} · 피해 아이템 ${item.item_names.join(', ')||'기재 없음'}`);summary.append(summaryText);right.append(summary);const human=$('section','panel notice review-box');human.append($('p','human-line','조치 실행은 사람이 합니다'));human.append($('h3','section-title','사람 최종 확인 지점'));addList(human,item.human_review,'사람 최종 확인이 필요합니다.');right.append(human);addPanel(right,'조치안',item.action_plan,'제안할 조치안이 없습니다.');addPanel(right,'유저 답변 초안',[item.response_draft],'답변 초안이 없습니다.');layout.append(left,right);renderTimeline(layout,item.timeline);body.append(layout);card.append(body);return card;}
    function renderResults(items){results.replaceChildren();items.forEach(item=>results.append(renderFullCard(item)));}
    function makeStageCard(item,index){const card=$('article','stage-scenario');const head=$('header','stage-scenario-head');head.append($('h3','',stageNames[index]));head.append($('span','',item.scenario_label));card.append(head);const body=$('div','stage-inner');if(index===0)renderReportStage(item,body);else if(index===1)renderLogStage(item,body);else if(index===2)renderTimeline(body,item.timeline);else if(index===3)renderConditionStage(item,body);else if(index===4)renderActionStage(item,body);else renderHumanStage(item,body);card.append(body);return card;}
    function renderReportStage(item,parent){const report=item.stage_data.report;const panel=$('section','stage-panel');panel.append($('h4','','신고 요약'));const table=$('table','report-table');const body=$('tbody');const missing=report.missing_items.map(entry=>`${entry.name} (${entry.item_id})`).join(', ')||'기재 없음';[['계정',report.account],['신고 시각',report.reported_at],['신고 내용',report.report_text],['피해 추정일',report.suspected_incident_date],['피해 아이템',missing]].forEach(([label,value])=>{const row=$('tr');row.append($('th','',label));const cell=$('td');appendFormattedText(cell,value);row.append(cell);body.append(row);});table.append(body);panel.append(table);parent.append(panel);}
    function renderRawTable(parent,records,emptyText){if(!records||records.length===0){parent.append($('p','empty',emptyText));return;}const keys=[...new Set(records.flatMap(record=>Object.keys(record)))];const wrap=$('div','raw-table-wrap');const table=$('table','raw-table');const thead=$('thead');const header=$('tr');keys.forEach(key=>header.append($('th','',key)));thead.append(header);table.append(thead);const body=$('tbody');records.forEach(record=>{const row=$('tr');keys.forEach(key=>{const cell=$('td');const value=record[key];cell.textContent=value!==null&&typeof value==='object'?JSON.stringify(value):String(value??'');row.append(cell);});body.append(row);});table.append(body);wrap.append(table);parent.append(wrap);}
    function renderLogStage(item,parent){const window=item.stage_data.lookup_window;const range=$('section','stage-panel');range.append($('h4','','조회 구간'));range.append($('p','',`${window.start.replace('T',' ')} ~ ${window.end.replace('T',' ')} · 피해 추정일 전후 1일 · 종료 시각 미포함`));parent.append(range);item.stage_data.log_files.forEach(file=>{const detail=$('details','file-details');const summary=$('summary');summary.append($('code','',file.file));summary.append($('span','file-count',`전체 ${file.total_count}건 · 구간 안 ${file.in_window_count}건`));detail.append(summary);const body=$('div','file-body');body.append($('p','file-note',file.note));body.append($('h5','',`구간 안 원본 기록 (${file.in_window_count}건)`));renderRawTable(body,file.records_in_window,'조회 구간 안의 원본 기록이 없습니다.');if(file.reference_records.length){body.append($('h5','',`판단 참조 원본 기록 (${file.reference_records.length}건)`));renderRawTable(body,file.reference_records,'판단 참조 기록이 없습니다.');}detail.append(body);parent.append(detail);});}
    function renderConditionStage(item,parent){const groups=item.stage_data.condition_checks;parent.append($('p','condition-explainer','모든 조건을 충족한 라벨을 판단 라벨로 선택합니다. 어느 라벨도 모든 조건을 충족하지 않으면 사람 검토 필요로 보냅니다.'));const grid=$('div','condition-grid');Object.entries(groups).forEach(([label,result])=>{const group=$('section',`condition-group ${label===item.label?'selected':''}`);const header=$('div','condition-head');header.append($('h4','',label));header.append($('span',`condition-total ${result.all_met?'pass':''}`,result.all_met?'모든 조건 충족':'조건 미충족'));group.append(header);const list=$('ul','condition-list');result.conditions.forEach(condition=>{const row=$('li','condition-item');row.append($('span',`check-mark ${condition.met?'met':''}`,condition.met?'✓':'✗'));row.append($('span','',condition.name));list.append(row);});group.append(list);grid.append(group);});parent.append(grid);addEvidencePanel(parent,'핵심 근거',item.core_evidence,'판정을 확정할 핵심 근거가 부족합니다.');addEvidencePanel(parent,'다른 라벨이 아닌 이유',item.other_label_reasons,'추가 확인이 필요합니다.',item.core_evidence);const log=$('section','stage-panel log-check');log.append($('h4','','오판 시 확인할 로그'));const text=$('p','');appendFormattedText(text,item.logs_to_check||'로그를 추가 대조해 판정을 재검토합니다.');log.append(text);parent.append(log);}
    function renderActionStage(item,parent){addPanel(parent,'조치안',item.action_plan,'제안할 조치안이 없습니다.');const reply=$('section','stage-panel');reply.append($('h4','','유저 답변 초안'));reply.append($('p','',item.response_draft));parent.append(reply);parent.append($('p','stage-footnote','에이전트는 제안만 하고 실행하지 않습니다.'));}
    function addChecklist(parent,items){const list=$('ul','checklist');items.forEach(text=>{const row=$('li');row.append($('span','check-square'));row.append($('span','',text));list.append(row);});parent.append(list);}
    function renderHumanStage(item,parent){const human=$('section','stage-panel notice review-box');human.append($('p','human-line','조치 실행은 사람이 합니다'));human.append($('h4','','사람 최종 확인 지점'));addChecklist(human,item.human_review);parent.append(human);const log=$('section','stage-panel log-check');log.append($('h4','','오판 시 확인할 로그'));addChecklist(log,[item.logs_to_check||'로그를 추가 대조해 판정을 재검토합니다.']);parent.append(log);}
    function renderCurrentStage(){stageContent.replaceChildren(...stagedResults.map(item=>makeStageCard(item,activeStage)));stageCounter.textContent=`${activeStage+1} / 6 · ${stageNames[activeStage]}`;stepTabs.querySelectorAll('[data-stage]').forEach(tab=>{const selected=Number(tab.dataset.stage)===activeStage;tab.setAttribute('aria-selected',selected?'true':'false');tab.tabIndex=selected?0:-1;});document.querySelector('#previous-stage').disabled=activeStage===0;document.querySelector('#next-stage').disabled=activeStage===5;}
    function showStage(index){if(!stagedResults.length)return;activeStage=Math.max(0,Math.min(5,index));stepTabs.classList.remove('hidden');stepNavigation.classList.remove('hidden');stagedView.classList.remove('hidden');fullView.classList.add('hidden');renderCurrentStage();}
    function showFullView(){stagedView.classList.add('hidden');fullView.classList.remove('hidden');}
    function renderStageRun(items){stagedResults=items;stepTabs.classList.remove('hidden');showStage(0);}
    async function runOne(){setBusy(true,'조사 중…');comparison.classList.add('hidden');try{const data=await api(`/api/run?scenario=${encodeURIComponent(scenarioSelect.value)}`);renderResults([data]);renderStageRun([data]);statusNode.textContent='조사가 완료됐습니다.';}catch(error){statusNode.textContent=error.message;statusNode.classList.add('error');}finally{document.querySelectorAll('button').forEach(button=>button.disabled=false);}}
    async function runAll(){setBusy(true,'조사 중…');try{const data=await api('/api/run_all');renderComparison(data.summary);renderResults(data.results);renderStageRun(data.results);statusNode.textContent='세 시나리오 조사가 완료됐습니다.';}catch(error){statusNode.textContent=error.message;statusNode.classList.add('error');}finally{document.querySelectorAll('button').forEach(button=>button.disabled=false);}}
    document.querySelector('#run-one').addEventListener('click',runOne);document.querySelector('#run-all').addEventListener('click',runAll);document.querySelector('#previous-stage').addEventListener('click',()=>showStage(activeStage-1));document.querySelector('#next-stage').addEventListener('click',()=>showStage(activeStage+1));document.querySelector('#show-full-view').addEventListener('click',showFullView);
    stepTabs.querySelectorAll('[data-stage]').forEach(tab=>{tab.addEventListener('click',()=>showStage(Number(tab.dataset.stage)));tab.addEventListener('keydown',event=>{if(event.key==='ArrowRight'){event.preventDefault();const next=Math.min(5,activeStage+1);showStage(next);stepTabs.querySelector(`[data-stage="${next}"]`).focus();}else if(event.key==='ArrowLeft'){event.preventDefault();const previous=Math.max(0,activeStage-1);showStage(previous);stepTabs.querySelector(`[data-stage="${previous}"]`).focus();}});});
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
    report_time = datetime.fromisoformat(report["reported_at"])
    incident_midnight = datetime.combine(incident_day, time.min, tzinfo=report_time.tzinfo)
    window_start = incident_midnight - timedelta(days=1)
    window_end = incident_midnight + timedelta(days=1)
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
        "stage_data": {
            "report": {
                "account": report["account"],
                "reported_at": report["reported_at"],
                "report_text": report.get("report_text", ""),
                "suspected_incident_date": report["suspected_incident_date"],
                "missing_items": report.get("missing_items", []),
            },
            "lookup_window": {
                "start": window_start.isoformat(),
                "end": window_end.isoformat(),
                "end_inclusive": False,
            },
            "log_files": _stage_log_files(scenario_dir, incident_day, window_start, window_end),
            "condition_checks": decision["condition_checks"],
        },
    }


def _stage_log_files(scenario_dir: Path, incident_day: date, window_start: datetime, window_end: datetime) -> list[dict[str, Any]]:
    source_files = [
        ("logins.json", "records", "timestamp"),
        ("account_events.json", "records", "timestamp"),
        ("item_transfers.json", "records", "timestamp"),
        ("access_summary.json", "ip_device_access_counts", None),
        ("relations.json", "records", "start_date"),
    ]
    result = []
    for file_name, records_key, time_key in source_files:
        path = scenario_dir / file_name
        records = read_json(path).get(records_key, []) if path.exists() else []
        in_window = []
        reference_records = []
        for record in records:
            if time_key == "timestamp":
                stamp = datetime.fromisoformat(record["timestamp"])
                if window_start <= stamp < window_end:
                    in_window.append(record)
            elif time_key == "start_date":
                start_day = date.fromisoformat(record["start_date"])
                start_stamp = datetime.combine(start_day, time.min, tzinfo=window_start.tzinfo)
                if window_start <= start_stamp < window_end:
                    in_window.append(record)
                elif start_day <= incident_day:
                    reference_records.append(record)
            else:
                reference_records.append(record)
        if time_key is None:
            note = "시간 정보가 없는 30일 접근 요약 참조 자료"
        elif file_name == "relations.json":
            note = "관계 시작일 기준 · 조회 구간 밖의 유효 관계는 참조 자료"
        else:
            note = "기록 시각 기준으로 조회 구간에 포함"
        result.append({
            "file": file_name,
            "total_count": len(records),
            "in_window_count": len(in_window),
            "records_in_window": in_window,
            "reference_records": reference_records,
            "note": note,
        })
    return result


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
