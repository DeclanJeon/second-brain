#!/usr/bin/env python3
"""Obsidian 세컨드브레인 볼트 골격 생성 (크로스플랫폼, 멱등).

사용:
  python3 scripts/scaffold_vault.py [볼트경로]
  기본값: $SECOND_BRAIN_VAULT 또는 ~/brain
기존 폴더·파일은 절대 덮어쓰지 않는다. 없는 것만 만든다.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, default_vault  # noqa: E402

DIRS = [
    "00_Inbox",
    "01_Projects",
    "02_Areas",
    "03_Resources",
    "04_Journal/daily",
    "04_Journal/weekly",
    "05_Meta/templates",
    "05_Meta/attachments",
    "06_Agents/00_Ledger",
    "06_Agents/01_Sessions",
    "06_Agents/02_Daily",
    "06_Agents/03_Reports",
    "99_Archive",
]

FILES: dict[str, str] = {
    ".obsidian/app.json": """{
  "newFileLocation": "folder",
  "newFileFolderPath": "00_Inbox",
  "attachmentFolderPath": "05_Meta/attachments",
  "alwaysUpdateLinks": true,
  "newLinkFormat": "shortest",
  "useMarkdownLinks": false,
  "showUnsupportedFiles": true,
  "promptDelete": true
}
""",
    ".obsidian/appearance.json": """{
  "baseFontSize": 16,
  "interfaceFontFamily": "",
  "translucency": false
}
""",
    ".obsidian/daily-notes.json": """{
  "folder": "04_Journal/daily",
  "format": "YYYY-MM-DD",
  "template": "05_Meta/templates/daily"
}
""",
    ".obsidian/templates.json": """{
  "folder": "05_Meta/templates",
  "dateFormat": "YYYY-MM-DD",
  "timeFormat": "HH:mm"
}
""",
    "05_Meta/templates/daily.md": """---
type: daily
date: {{date}}
tags: [journal]
---

## 캡처
- 

## 결정한 것
- 

## 내일 할 것
- 
""",
    "05_Meta/templates/project.md": """---
type: project
status: active
started: {{date}}
due: 
area: 
tags: [project]
---

## 목표 (한 문장)
- 

## 완료 조건
- [ ] 

## 로그
- {{date}} — 시작
""",
    "05_Meta/templates/area.md": """---
type: area
owner: me
review: monthly
tags: [area]
---

## 이 영역이란
- 

## 상시 기준 (지키고 있는지 매달 확인)
- 

## 연결된 프로젝트
- 
""",
    "05_Meta/templates/note.md": """---
type: note
created: {{date}}
source: 
tags: []
---

## 한 줄 요약
- 

## 내용
- 

## 내 판단
- 
""",
    "05_Meta/templates/decision.md": """---
type: decision
date: {{date}}
status: accepted
tags: [decision]
related: []
---

## 맥락
- 

## 선택지
- 

## 결정
- 

## 근거
- 

## 관련 노트
- 
""",
    "05_Meta/templates/lesson.md": """---
type: lesson
date: {{date}}
tags: [lesson]
related: []
---

## 상황 / 증상
- 

## 원인
- 

## 해법
- 

## 재발 방지 규칙
- 

## 관련 노트
- 
""",
    "README.md": """# 세컨드브레인 볼트

번호 규칙: **낮을수록 자주 쓰는 곳, 99는 아카이브 전용.**
폴더는 최대 5단계, 한 단계에 폴더 99개를 넘기지 않는다.

| 폴더 | 역할 | 넣는 것 | 넣지 않는 것 |
|---|---|---|---|
| `00_Inbox` | 캡처 | 떠오른 것, 받은 자료, 링크 | 정리된 글 |
| `01_Projects` | 마감이 있는 일 | 끝낼 수 있는 단위(목표·기한 있음) | 계속 이어지는 관리 |
| `02_Areas` | 계속 관리하는 영역 | 건강·재무·커리어·관계 기준과 기록 | 기한 있는 일 |
| `03_Resources` | 참고 자료 | 조사·강의·레퍼런스·남의 글 | 내가 결정한 것 |
| `04_Journal` | 시간축 기록 | 데일리/주간 노트 | 주제별 글 |
| `05_Meta` | 볼트 운영 | 템플릿, 첨부파일 | 내용 노트 |
| `06_Agents` | 에이전트 작업일지 | 세션 노트·원장·대장(xlsx)·인덱스 | 내 개인 저널 |
| `99_Archive` | 끝난 것 | 종료된 프로젝트·안 쓰는 자료 | 지금 하는 일 |

## 규칙
1. 캡처는 무조건 `00_Inbox`. 넣으면서 분류하지 않는다.
2. 주 1회 `00_Inbox`를 비운다: `01`/`02`/`03`/`04`로 보내거나 지운다.
3. 끝난 프로젝트는 삭제하지 않고 `99_Archive`로 내린다.
4. 파일명 날짜는 `YYYY-MM-DD` 하나만 쓴다.
5. 파일명에 공백 대신 `-`, `&`·`|`·`/`는 쓰지 않는다.
6. 폴더 안 파일이 99개를 넘으면 하위 폴더(01_…, 02_…)로 쪼갠다.
7. 에이전트 작업은 `06_Agents`에 남기고, 재사용 지식·결정·교훈은 `capture_note.py`로 지식 폴더에 승격한다.

## 에이전트 세컨드브레인
- 조회(Recall): `python3 scripts/brain_recall.py --brief --query "<주제>"`
- 지식 캡처: `python3 scripts/capture_note.py --kind lesson --title "..."`
- 세션 기록: `python3 scripts/log_agent_run.py ... --build`
- 대장(xlsx): `06_Agents/00_Ledger/agent-worklog.xlsx` (`scripts/build_ledger.py`로 생성)
""",
    "00_Inbox/README.md": """# Inbox

여기 있는 것은 **아직 내 것이 아니다.** 주 1회 비운다.

비우는 순서:
1. 버린다 (대부분)
2. `01_Projects` — 마감이 있는 일이면
3. `02_Areas` — 계속 관리할 주제면
4. `03_Resources` — 나중에 볼 참고자료면
5. `04_Journal/daily` — 그날 기록이면
""",
    "06_Agents/README.md": """# 에이전트 작업일지 & 세컨드브레인

에이전트가 작업 전에 과거 맥락·결정·실패 교훈을 조회(`brain_recall.py`)하고,
작업 중 얻은 지식을 저장(`capture_note.py`)하며, 작업 시작·종료를 원장에 남긴다.

| 폴더 | 내용 |
|---|---|
| `00_Ledger/agent-worklog.csv` | 원장(append-only). 진짜 데이터는 여기에만 있다 |
| `00_Ledger/agent-worklog.xlsx` | 대시보드. CSV에서 생성되는 결과물 — 직접 고치지 않는다 |
| `01_Sessions/YYYY-MM-DD/` | 세션 1건 = 노트 1개 (에이전트·모델·요구사항·결정·교훈) |
| `02_Daily/` | 하루 요약 (여러 세션을 하나로) |
| `03_Reports/` | `brain-index.md` 및 주간·월간 집계 |
""",
}

CSV_HEADER = "id,date,start,end,minutes,agent,provider,model,requirement,tasks,output,status,tags,note\n"


def scaffold(vault: Path) -> list[str]:
    if vault.exists() and not vault.is_dir():
        raise SystemExit(f"중단: {vault} 는 폴더가 아닙니다.")
    vault.mkdir(parents=True, exist_ok=True)
    created: list[str] = []

    for d in DIRS:
        p = vault / d
        if not p.is_dir():
            p.mkdir(parents=True, exist_ok=True)
            created.append(d)

    for rel, content in FILES.items():
        p = vault / rel
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            created.append(rel)

    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    if not csv_path.exists():
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text(CSV_HEADER, encoding="utf-8-sig")
        created.append("06_Agents/00_Ledger/agent-worklog.csv")

    return created


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser(description="Obsidian 세컨드브레인 볼트 골격 생성")
    p.add_argument("vault_pos", nargs="?", default="")
    p.add_argument("--vault", default="")
    a = p.parse_args()

    raw = a.vault or a.vault_pos
    vault = Path(raw).expanduser() if raw else default_vault()
    created = scaffold(vault)
    print(f"볼트: {vault}")
    if not created:
        print("새로 만든 것 없음 (이미 완성된 볼트)")
    else:
        print(f"새로 만든 것 {len(created)}개:")
        for item in created:
            print(f"  {item}")
    print(f"\nObsidian에서 열기: 폴더 추가 → {vault}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
