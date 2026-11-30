#!/usr/bin/env bash
# Obsidian 세컨드브레인 볼트 골격 생성 (멱등)
# 사용: bash scripts/scaffold_vault.sh [볼트경로]
#   기본값 ~/brain
# 기존 폴더·파일은 절대 덮어쓰지 않는다. 없는 것만 만든다.
set -euo pipefail

VAULT="${1:-$HOME/brain}"
VAULT="${VAULT/#\~/$HOME}"

if [ -e "$VAULT" ] && [ ! -d "$VAULT" ]; then
  echo "중단: $VAULT 는 폴더가 아닙니다." >&2
  exit 1
fi

mkdir -p "$VAULT"
cd "$VAULT"

# ---------------------------------------------------------------- 폴더 골격
# 00-99 번호 규칙: 낮을수록 자주 쓰는 곳, 99는 아카이브 전용
DIRS=(
  "00_Inbox"
  "01_Projects"
  "02_Areas"
  "03_Resources"
  "04_Journal/daily"
  "04_Journal/weekly"
  "05_Meta/templates"
  "05_Meta/attachments"
  "06_Agents/00_Ledger"
  "06_Agents/01_Sessions"
  "06_Agents/02_Daily"
  "06_Agents/03_Reports"
  "99_Archive"
)

CREATED=()
for d in "${DIRS[@]}"; do
  if [ ! -d "$d" ]; then mkdir -p "$d"; CREATED+=("$d"); fi
done

# ------------------------------------------------------- Obsidian 설정 파일
# 이미 있으면 건드리지 않는다(사용자가 앱에서 바꾼 값 보존).
write_if_absent() {
  local path="$1"
  if [ -e "$path" ]; then return 0; fi
  mkdir -p "$(dirname "$path")"
  cat > "$path"
  CREATED+=("$path")
}

write_if_absent ".obsidian/app.json" <<'JSON'
{
  "newFileLocation": "folder",
  "newFileFolderPath": "00_Inbox",
  "attachmentFolderPath": "05_Meta/attachments",
  "alwaysUpdateLinks": true,
  "newLinkFormat": "shortest",
  "useMarkdownLinks": false,
  "showUnsupportedFiles": true,
  "promptDelete": true
}
JSON

write_if_absent ".obsidian/appearance.json" <<'JSON'
{
  "baseFontSize": 16,
  "interfaceFontFamily": "",
  "translucency": false
}
JSON

write_if_absent ".obsidian/daily-notes.json" <<'JSON'
{
  "folder": "04_Journal/daily",
  "format": "YYYY-MM-DD",
  "template": "05_Meta/templates/daily"
}
JSON

write_if_absent ".obsidian/templates.json" <<'JSON'
{
  "folder": "05_Meta/templates",
  "dateFormat": "YYYY-MM-DD",
  "timeFormat": "HH:mm"
}
JSON

# ------------------------------------------------------------------- 템플릿
write_if_absent "05_Meta/templates/daily.md" <<'MD'
---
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
MD

write_if_absent "05_Meta/templates/project.md" <<'MD'
---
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
MD

write_if_absent "05_Meta/templates/area.md" <<'MD'
---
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
MD

write_if_absent "05_Meta/templates/note.md" <<'MD'
---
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
MD

# --------------------------------------------------------- 볼트 안내 문서
write_if_absent "README.md" <<'MD'
# 세컨드브레인 볼트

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
| `06_Agents` | 에이전트 작업일지 | 세션 노트·원장·대장(xlsx) | 내 생각 노트 |
| `99_Archive` | 끝난 것 | 종료된 프로젝트·안 쓰는 자료 | 지금 하는 일 |

## 규칙
1. 캡처는 무조건 `00_Inbox`. 넣으면서 분류하지 않는다.
2. 주 1회 `00_Inbox`를 비운다: `01`/`02`/`03`/`04`로 보내거나 지운다.
3. 끝난 프로젝트는 삭제하지 않고 `99_Archive`로 내린다.
4. 파일명 날짜는 `YYYY-MM-DD` 하나만 쓴다.
5. 파일명에 공백 대신 `-`, `&`·`|`·`/`는 쓰지 않는다.
6. 폴더 안 파일이 99개를 넘으면 하위 폴더(01_…, 02_…)로 쪼갠다.
7. 에이전트 작업은 `06_Agents`에 남긴다. 산출물이 아니라 **기록**이 자산이다.

## 에이전트 대장

- `06_Agents/00_Ledger/agent-worklog.xlsx` — 전체를 한 화면에서 보는 대시보드
- 원본은 `agent-worklog.csv`. xlsx는 `scripts/build_ledger.py`로 CSV에서 생성한다.
- 세션 노트: `06_Agents/01_Sessions/YYYY-MM-DD/`

## 연결
- 노트 연결은 `[[위키링크]]`. 폴더는 "어디 있나"를, 링크는 "무엇과 관련 있나"를 담당한다.
- 폴더를 더 파지 말고 링크를 쓴다. 깊이 3단계에서 답이 안 나오면 폴더가 아니라 태그 문제다.
MD

write_if_absent "00_Inbox/README.md" <<'MD'
# Inbox

여기 있는 것은 **아직 내 것이 아니다.** 주 1회 비운다.

비우는 순서:
1. 버린다 (대부분)
2. `01_Projects` — 마감이 있는 일이면
3. `02_Areas` — 계속 관리할 주제면
4. `03_Resources` — 나중에 볼 참고자료면
5. `04_Journal/daily` — 그날 기록이면
MD

# --------------------------------------------------- 에이전트 작업일지 원장
write_if_absent "06_Agents/00_Ledger/agent-worklog.csv" <<'CSV'
id,date,start,end,minutes,agent,model,requirement,tasks,output,status,tags,note
CSV

write_if_absent "06_Agents/README.md" <<'MD'
# 에이전트 작업일지

에이전트가 일을 시작할 때 기록하고, 끝나면 갱신한다. 사람이 나중에 "그날 무슨 일을 누가 했나"를
되찾기 위한 히스토리다.

| 폴더 | 내용 |
|---|---|
| `00_Ledger/agent-worklog.csv` | 원장(append-only). 진짜 데이터는 여기에만 있다 |
| `00_Ledger/agent-worklog.xlsx` | 대시보드. CSV에서 생성되는 결과물 — 직접 고치지 않는다 |
| `01_Sessions/YYYY-MM-DD/` | 세션 1건 = 노트 1개 (에이전트·모델·요구사항·처리내용) |
| `02_Daily/` | 하루 요약 (여러 세션을 하나로) |
| `03_Reports/` | 주간·월간 집계 |

## 기록

```bash
python3 scripts/log_agent_run.py \
  --agent pi --model claude-sonnet-4.5 \
  --requirement "한 줄 요구사항" \
  --tasks "한 일1; 한 일2" --output "산출물 경로" \
  --status 완료 --tags 태그1,태그2 \
  --start 14:00 --end 15:20 --build
```

`--build`를 주면 대장(xlsx)까지 갱신된다.
MD

# --------------------------------------------------------------------- 요약
echo "볼트: $VAULT"
if [ ${#CREATED[@]} -eq 0 ]; then
  echo "새로 만든 것 없음 (이미 완성된 볼트)"
else
  echo "새로 만든 것 ${#CREATED[@]}개:"
  printf '  %s\n' "${CREATED[@]}"
fi
echo
echo "Obsidian에서 열기: 폴더 추가 → $VAULT"
