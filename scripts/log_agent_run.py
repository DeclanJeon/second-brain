#!/usr/bin/env python3
"""에이전트 작업 1건을 원장(CSV)에 기록하고 Obsidian 세션 노트를 만든다.

예)
  python3 scripts/log_agent_run.py \
    --agent pi --model claude-sonnet-4.5 \
    --requirement "Documents 폴더 정리 제안" \
    --tasks "flucto 조사;의존성 점검;제안서 작성" \
    --output "artifacts/reports/documents-folder-proposal.html" \
    --status 완료 --tags 폴더정리,조사 \
    --start 03:06 --end 03:54 --build
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from datetime import datetime
from pathlib import Path

COLUMNS = ["id", "date", "start", "end", "minutes", "agent", "provider", "model",
           "requirement", "tasks", "output", "status", "tags", "note"]

NOTE_TEMPLATE = """---
type: agent-session
id: {id}
date: {date}
start: {start}
end: {end}
minutes: {minutes}
agent: {agent}
provider: {provider}
model: {model}
status: {status}
tags: [agent-log, {tag_list}]
---

# {requirement}

| 항목 | 값 |
|---|---|
| 날짜 | {date} {start}–{end} ({minutes}분) |
| 에이전트 | {agent} |
| 제공자 | {provider} |
| 모델 | {model} |
| 상태 | {status} |

## 요구사항
{requirement}

## 처리 내용
{tasks_md}

## 산출물
{output_md}

## 메모
- 
"""


def parse_hhmm(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    m = re.fullmatch(r"(\d{1,2}):?(\d{2})", value)
    if not m:
        raise SystemExit(f"시각 형식 오류: {value} (HH:MM)")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def minutes_between(start: str, end: str) -> int:
    if not start or not end:
        return 0
    t0 = datetime.strptime(start, "%H:%M")
    t1 = datetime.strptime(end, "%H:%M")
    delta = int((t1 - t0).total_seconds() // 60)
    return delta if delta >= 0 else delta + 24 * 60


def slug(text: str, limit: int = 40) -> str:
    s = re.sub(r"[^\w가-힣]+", "-", text.strip())[:limit].strip("-")
    return s or "session"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--agent", required=True)
    # 모델·제공자는 기억으로 쓰지 않는다. 실행 환경에서 읽고, 없으면 (미기록).
    p.add_argument("--model", default=os.environ.get("PI_MODEL", ""),
                   help="기본값: $PI_MODEL")
    p.add_argument("--provider", default=os.environ.get("PI_PROVIDER", ""),
                   help="기본값: $PI_PROVIDER")
    p.add_argument("--requirement", required=True)
    p.add_argument("--tasks", default="")
    p.add_argument("--output", default="")
    p.add_argument("--status", default="완료", choices=["완료", "부분", "중단", "실패", "진행"])
    p.add_argument("--tags", default="")
    p.add_argument("--start", default="")
    p.add_argument("--end", default="")
    p.add_argument("--date", default="")
    p.add_argument("--vault", default=str(Path.home() / "brain"))
    p.add_argument("--build", action="store_true", help="기록 후 대장(xlsx) 재생성")
    a = p.parse_args()

    vault = Path(a.vault).expanduser()
    ledger_dir = vault / "06_Agents" / "00_Ledger"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    csv_path = ledger_dir / "agent-worklog.csv"

    if not csv_path.exists():
        with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerow(COLUMNS)

    date = a.date or datetime.now().strftime("%Y-%m-%d")
    started = parse_hhmm(a.start)
    ended = parse_hhmm(a.end)
    minutes = minutes_between(started, ended)

    existing: list[dict] = []
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        existing = [r for r in csv.DictReader(fh) if (r.get("id") or "").strip()]
    seq = len([r for r in existing if r.get("date") == date]) + 1
    run_id = f"{date.replace('-', '')}-{seq:02d}"

    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    tasks = [t.strip() for t in a.tasks.split(";") if t.strip()]
    outputs = [o.strip() for o in a.output.split(";") if o.strip()]
    model = (a.model or "").strip() or "(미기록)"
    provider = (a.provider or "").strip() or "(미기록)"

    note_rel = f"06_Agents/01_Sessions/{date}/{run_id}-{slug(a.requirement)}.md"
    note_path = vault / note_rel
    note_path.parent.mkdir(parents=True, exist_ok=True)
    note_path.write_text(
        NOTE_TEMPLATE.format(
            id=run_id, date=date, start=started or "-", end=ended or "-", minutes=minutes,
            agent=a.agent, provider=provider, model=model, status=a.status,
            tag_list=", ".join(tags),
            requirement=a.requirement,
            tasks_md="\n".join(f"- {t}" for t in tasks) or "- ",
            output_md="\n".join(f"- `{o}`" for o in outputs) or "- ",
        ),
        encoding="utf-8",
    )

    row = {
        "id": run_id, "date": date, "start": started, "end": ended, "minutes": minutes,
        "agent": a.agent, "provider": provider, "model": model, "requirement": a.requirement,
        "tasks": "; ".join(tasks), "output": "; ".join(outputs),
        "status": a.status, "tags": ", ".join(tags), "note": note_rel,
    }
    with csv_path.open("a", encoding="utf-8-sig", newline="") as fh:
        csv.DictWriter(fh, fieldnames=COLUMNS).writerow(row)

    print(f"기록: {run_id} · {a.agent} / {provider} / {model} · {minutes}분 · {a.status}")
    print(f"노트: {note_rel}")
    print(f"원장: {csv_path}")

    if a.build:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_ledger import build  # type: ignore
        print(f"대장: {build(vault)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
