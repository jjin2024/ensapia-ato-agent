#!/usr/bin/env python3
"""모든 시나리오를 순서대로 실행하고 라벨 일치 표를 출력한다."""

import json
import subprocess
import sys
from pathlib import Path

from agent.timeline import read_json


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    scenario_dirs = [
        project_root / "data" / name
        for name in ("scenario_takeover", "scenario_shared", "scenario_false_report")
        if (project_root / "data" / name / "report.json").exists()
        and (project_root / "data" / name / "expected.json").exists()
    ]
    if not scenario_dirs:
        print("실행할 시나리오를 찾지 못했습니다.", file=sys.stderr)
        raise SystemExit(1)

    summary = []
    for scenario_dir in scenario_dirs:
        print(f"\n{'=' * 12} {scenario_dir.name} {'=' * 12}", flush=True)
        subprocess.run(
            [sys.executable, "-m", "agent.run", str(scenario_dir)],
            cwd=project_root,
            check=True,
        )
        expected = read_json(scenario_dir / "expected.json")["label"]
        # run.py가 방금 저장한 결과를 읽어 같은 판단 결과를 요약한다.
        result = json.loads((project_root / "output/result.json").read_text(encoding="utf-8"))
        summary.append((scenario_dir.name, expected, result["label"], "일치" if expected == result["label"] else "불일치"))

    print("\n[시나리오별 판단 결과]")
    headers = ("시나리오", "기대 라벨", "판단 결과", "일치 여부")
    rows = [headers, *summary]
    widths = [max(len(row[index]) for row in rows) for index in range(len(headers))]
    print(" | ".join(value.ljust(widths[index]) for index, value in enumerate(headers)))
    print("-+-".join("-" * width for width in widths))
    for row in summary:
        print(" | ".join(value.ljust(widths[index]) for index, value in enumerate(row)))


if __name__ == "__main__":
    main()
