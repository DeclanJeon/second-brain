<div align="center">

<img src="docs/banner.jpg" alt="Second Brain" width="100%" />

# 🧠 Second Brain

### 번호로 분류하고, 에이전트의 모든 작업을 기록한다

**5단계 깊이 · 2자리 번호 · PARA 역할** 로 폴더를 고정하고,
**Obsidian 볼트 + Excel 대장** 으로 에이전트가 무엇을 했는지 남기는 스킬

[![Obsidian](https://img.shields.io/badge/Obsidian-1.15.1-7C3AED?logo=obsidian&logoColor=white)](#-폴더-체계)
[![Version](https://img.shields.io/badge/Version-2.0.0-1F6FEB)](CHANGELOG.md)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-4EAA25)](#-스크립트)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#-스크립트)
[![Runtimes](https://img.shields.io/badge/Runtimes-9-0F766E)](#-지원-런타임)
[![Ledger](https://img.shields.io/badge/Ledger-XLSX-217346?logo=microsoftexcel&logoColor=white)](#-대장-dashboard)
[![License](https://img.shields.io/badge/License-MIT-22863A?logo=opensourceinitiative&logoColor=white)](LICENSE)

[🚀 빠른 시작](#-빠른-시작) · [📁 폴더 체계](#-폴더-체계) · [📊 대장](#-대장-dashboard) · [🤖 런타임](#-지원-런타임) · [📚 스크립트](#-스크립트) · [🧰 문제 해결](docs/troubleshooting.md)

</div>

---

## 💡 무엇을 하는 스킬인가

두 가지 일을 한 곳에서 처리합니다.

**1. 폴더 분류 — 어디에 넣을지 더 이상 고민하지 않기**
모든 폴더에 두 자리 번호를 붙이고, 깊이를 5단계로 제한합니다. 번호를 붙이는 순간 "이름 알파벳 순"이 아니라 **내가 정한 중요도 순서**로 항상 위에 고정되고, 이름 짓기·분류 고민이 사라집니다.

**2. 에이전트 작업일지 — 그날 누가 무슨 일을 했는지**
에이전트가 일을 시작하면 요구사항을, 끝나면 결과를 남깁니다. **어떤 에이전트가 · 어떤 모델로 · 무엇을 요구받아 · 언제부터 언제까지 · 무엇을 했는지**가 세션 노트와 Excel 대장에 쌓입니다.

> 산출물은 다시 만들 수 있지만, 그날의 맥락은 기록하지 않으면 사라집니다.

---

## 📁 폴더 체계

| 규칙 | 내용 |
|---|---|
| **5단계** | 내가 만든 폴더는 최대 5단계. git 저장소·`node_modules` 내부는 예외 |
| **2자리 번호** | 모든 단계에 `00`~`99`. 자주 쓰는 것일수록 낮은 번호, `99`는 아카이브 전용 |
| **PARA 역할** | 최상위는 진행중 · 상시 · 참고 · 보관 4역할로 나눈다 |

```text
brain/
├─ 00_Inbox          캡처. 아직 내 것이 아닌 것
├─ 01_Projects       마감이 있는 일 (끝낼 수 있는 단위)
├─ 02_Areas          계속 관리하는 영역 (건강·재무·커리어·관계)
├─ 03_Resources      참고 자료 (조사·강의·레퍼런스)
├─ 04_Journal        시간축 (daily / weekly)
├─ 05_Meta           볼트 운영 (templates / attachments)
├─ 06_Agents         에이전트 작업일지
│  ├─ 00_Ledger        원장 CSV + Excel 대장
│  ├─ 01_Sessions      세션 1건 = 노트 1개
│  ├─ 02_Daily         하루 요약
│  └─ 03_Reports       주간·월간 집계
└─ 99_Archive        끝난 것 (삭제 대신 여기로)
```

### 어디에 넣을까

| 대상 | 위치 | 판단 기준 |
|---|---|---|
| 방금 떠오른 생각, 받은 링크 | `00_Inbox` | **분류하면서 캡처하지 않는다** |
| 기한과 "끝"이 있는 일 | `01_Projects/<프로젝트>/` | 완료 조건을 한 문장으로 쓸 수 있는가 |
| 끝이 없고 계속 관리하는 것 | `02_Areas/<영역>/` | 매달 "지키고 있나"를 물을 수 있는가 |
| 나중에 볼 남의 자료 | `03_Resources/<주제>/` | 내 판단이 아니라 인용 대상인가 |
| 그날/그 주 기록 | `04_Journal/` | 날짜가 유일한 식별자인가 |
| 에이전트가 한 작업 | `06_Agents/01_Sessions/<날짜>/` | 누가·무슨 모델로·무엇을 했는가 |
| 끝났거나 안 쓰는 것 | `99_Archive/` | 지우기 아깝지만 지금 안 쓰는가 |

애매하면 **더 낮은 번호(더 자주 쓰는 곳)** 에 넣습니다. 잘못 넣은 것은 주 1회 비울 때 고치면 되고, 안 넣은 것은 사라집니다.

---

## 🚀 빠른 시작

### 1. 한 줄 설치 (clone + 런타임 연결)

```bash
DIR="$HOME/Documents/Projects/Products/01_Persnal_Work/second-brain"
git clone https://github.com/DeclanJeon/second-brain.git "$DIR" && bash "$DIR/scripts/install.sh"
```

클론 위치는 원하는 곳으로 바꿔도 된다. `install.sh`는 자기 위치를 원본으로 잡고 설치된 런타임을 모두 찾아 복사 설치한다. 기존 클론이 있으면 `git pull` 후 `install.sh`만 다시 돌린다.

### 2. 시스템의 모든 에이전트에 설치

`install.sh`가 이미 한 일이지만, 원본을 고친 뒤 배포할 때는 이 두 줄만 다시 돌린다.

```bash
bash scripts/install.sh --dry-run   # 바뀔 것만 확인
bash scripts/install.sh             # 스킬 복사 설치 + 상시 발동 규칙
```

설치된 런타임을 자동으로 찾아 `skills/second-brain`에 **실제 파일을 복사**하고, 각 에이전트 지침 파일에 상시 발동 규칙을 넣습니다.
**원본과 내용이 같으면 건드리지 않고**, 다르면 원본 기준으로 동기화하며(대상에만 있는 파일은 제거), 심볼릭 링크가 걸려 있으면 실제 복사본으로 교체합니다. 여러 런타임이 지침 파일을 공유하면 **한 번만** 씁니다.

고칠 것은 항상 원본에서 고치고 `install.sh`를 다시 돌려 배포합니다. 복사본을 직접 고치면 다음 설치에서 되돌아갑니다.
`--skills-only`는 지침 규칙 등록을 건너뜁니다. 심볼릭 링크 방식이 필요하면 `--symlink`.

### 3. 볼트 만들기

```bash
bash scripts/scaffold_vault.sh ~/brain
```

멱등입니다. 기존 파일은 덮어쓰지 않고 없는 것만 만듭니다. Obsidian에서 **폴더 열기 → `~/brain`**.

### 4. 작업 기록

```bash
python3 scripts/log_agent_run.py \
  --agent pi \
  --requirement "Documents 폴더 정리 제안" \
  --tasks "레퍼런스 조사; 현 상태 진단; 제안서 작성" \
  --output "artifacts/reports/proposal.html" \
  --status 완료 --tags 폴더정리,조사 \
  --start 03:02 --end 03:20 --build
```

```text
기록: 20261201-01 · pi / free-pi / deepseek-v4.1-flash · 18분 · 완료
노트: 06_Agents/01_Sessions/2026-12-01/20261201-01-Documents-폴더-정리-제안.md
원장: 06_Agents/00_Ledger/agent-worklog.csv
대장: 06_Agents/00_Ledger/agent-worklog.xlsx
```

**모델·제공자는 기억으로 적지 않습니다.** `--model` / `--provider`를 생략하면 `$PI_MODEL` / `$PI_PROVIDER`에서 읽고, 확인할 수 없으면 `(미기록)`으로 남깁니다. 틀린 모델명은 기록 전체를 쓸모없게 만듭니다.

### 5. 하루 마감

```bash
python3 scripts/daily_rollup.py --date 2026-12-01
```

`06_Agents/02_Daily/YYYY-MM-DD.md` — 총 건수·시간, 모델·상태 집계, **타임라인 표**, 산출물, 처리 내용.
세션 노트는 위키링크(`[[20261201-01-…]]`)로 연결됩니다. `## 메모` 블록은 사람이 쓰는 자리이므로 **재생성해도 보존**됩니다.

---

## 📊 대장 (Dashboard)

`06_Agents/00_Ledger/agent-worklog.xlsx` — 열면 전체가 한눈에 보입니다.

| 시트 | 내용 |
|---|---|
| **Dashboard** | 총 세션 · 총 작업시간 · 에이전트/모델 수 · **에이전트별 표 + 막대 차트** · 상태별 · 최근 10건 |
| **Ledger** | ID · 날짜 · 시작 · 종료 · 소요(분) · 에이전트 · 제공자 · 모델 · 요구사항 · 처리내용 · 산출물 · 상태 · 태그 · 노트경로 |
| **Daily** | 날짜별 세션 수 · 시간 · 사용한 에이전트 · 모델 |

```text
원장(CSV, append-only)  ──build_ledger.py──▶  대장(XLSX)
```

**원본은 CSV입니다.** xlsx는 생성물이므로 직접 고치지 않고, CSV를 고친 뒤 재생성합니다.

```bash
python3 scripts/build_ledger.py ~/brain
```

---

## 🔒 기존 폴더를 옮기기 전 — 의존성 검사

폴더 정리는 이동이 아니라 **무엇이 그 경로를 쓰는지 확인하는 일**에서 시작합니다. 추측하지 않고 실제 시스템에서 확인합니다.

```bash
bash scripts/dependency_scan.sh "/path/to/folder"
bash scripts/dependency_scan.sh "$HOME/Documents" --wine   # Wine 앱 매핑까지
```

| 검사 | 확인 대상 |
|---|---|
| XDG 표준 폴더 | OS가 문서/다운로드로 등록한 경로인가 |
| 실행 중 프로세스 | 현재 그 폴더에서 돌고 있는 작업이 있는가 |
| systemd 유닛 | 서비스의 `WorkingDirectory`·`ExecStart`가 그 경로인가 |
| 심볼릭 링크·복사본 | 다른 도구가 그 경로를 원본으로 물고 있는가 |
| 앱 설정 | 최근 수정된 설정 파일이 경로를 저장하고 있는가 |
| Wine (선택) | Windows 앱의 `내 문서`가 그 경로로 매핑돼 있는가 |

| 판정 | 의미 | 조치 |
|---|---|---|
| `PROTECTED` | 시스템·프로그램·실행 프로세스가 사용 | **옮기지 않는다** |
| `CAUTION` | 심볼릭 링크나 앱 설정이 경로를 저장 | 옮긴 뒤 링크·설정 갱신 |
| `SAFE` | 확인된 의존성 없음 | 이동 가능 |

예: 카카오톡(Windows 앱, Wine)은 `내 문서`가 `~/Documents`로 매핑돼 있어 `KakaoTalk Downloads/`를 자동 생성합니다. 이름을 바꿔도 다시 만들어지므로 **비우기만** 해야 합니다.

---

## 🤖 지원 런타임

`install.sh`가 자동으로 찾아 연결하는 경로입니다.

| 런타임 | 스킬 경로 | 지침 파일 |
|---|---|---|
| pi (free-pi) | `~/.agents/skills/` | `~/.free-pi/agent/AGENTS.md` |
| pi agent | `~/.pi/agent/skills/` | `~/.pi/agent/AGENTS.md` |
| Codex | `~/.codex/skills/` | `~/.codex/AGENTS.md` |
| Claude | `~/.claude/skills/` | `~/.claude/CLAUDE.md` |
| Gemini | `~/.gemini/skills/`, `~/.gemini/config/skills/` | `~/.gemini/GEMINI.md` |
| OpenCode | `~/.config/opencode/skills/` | `~/.config/opencode/AGENTS.md` |
| Hermes | `~/.hermes/skills/` | — |
| omo | `~/.omo/agent/skills/` | — |

여러 런타임이 같은 지침 파일을 심볼릭 링크로 공유하면 실제 경로 기준으로 중복을 감지해 **한 번만** 씁니다.

스킬이 목록에 안 보이거나, 지침이 옛 경로를 가리키거나, 설치본이 자꾸 되돌아가면 **[설치 트러블슈팅](docs/troubleshooting.md)** 을 본다.

---

## 📚 스크립트

| 스크립트 | 역할 |
|---|---|
| `install.py` (`install.sh`) | Windows·macOS·Linux 런타임에 복사 설치 + 상시 발동 규칙 (`--refresh-rules`, `--dry-run`, `--skills-only`, `--symlink`) |
| `scaffold_vault.py` (`scaffold_vault.sh`) | Obsidian 볼트 골격 및 템플릿(`decision.md`, `lesson.md` 포함) 생성 (멱등) |
| `brain_recall.py` | 에이전트용 과거 지식·결정·실패 교훈 조회 및 브리핑 (`--brief`, `--scope lessons`, `--write-index`) |
| `capture_note.py` | 에이전트 발견 지식을 PARA 폴더(`00`~`03`)에 저장·연결 |
| `log_agent_run.py` | 세션 1건 기록·수정(`--update`, `--decisions`, `--lessons`, `--next`, `--related`) → 원장 CSV + 세션 노트 |
| `build_ledger.py` | CSV → Excel 대장 (`Dashboard`·`Ledger`·`Daily` + 차트) |
| `daily_rollup.py` | 하루 요약 노트 생성 (메모 블록 보존) |
| `vault_audit.py` | 볼트 깊이·파일 수·원장·세션 노트 무결성 감사 (`--json`) |
| `dependency_scan.py` (`dependency_scan.sh`) | 이동 전 의존성 검사 (`PROTECTED` / `CAUTION` / `SAFE`, `--json`) |

---

## 🧭 운영 사이클

1. **캡처 (항상)** — `00_Inbox`에만 넣는다. 폴더를 새로 만들지 않는다.
2. **기록 (작업마다)** — 시작 시 요구사항, 종료 시 결과를 `06_Agents`에 남긴다.
3. **비우기 (주 1회)** — Inbox를 순서대로: 버린다 → `01` → `02` → `03` → `04`.
4. **내리기 (프로젝트 종료 시)** — 삭제하지 않고 `99_Archive/YYYY/`로 이동.
5. **점검 (분기 1회)** — 5단계 초과 폴더, 파일 99개 초과 폴더.

### 흔한 실수

| 실수 | 왜 문제인가 | 대신 |
|---|---|---|
| 캡처하면서 분류 | 캡처가 느려져 안 하게 된다 | Inbox에 던지고 주 1회 정리 |
| 폴더를 더 만든다 | 깊이·개수가 늘어 찾기 어려워진다 | 기존 7개(`00`~`06`)·`99` 하위로 넣거나 링크·태그 사용 |
| 끝난 일을 삭제 | 판단 비용이 크고 복구가 안 된다 | `99_Archive`로 내린다 |
| 코드 저장소를 템플릿에 맞춤 | 빌드·스크립트·절대경로가 깨진다 | 저장소 내부 구조는 그대로 |
| 실패한 작업을 기록하지 않음 | 같은 실수를 반복한다 | 상태 `실패`로 남긴다 |
| 모델명을 기억으로 적기 | 틀린 모델명은 히스토리의 신뢰를 깬다 | 환경변수에서 읽고, 모르면 `(미기록)` |

---

## 📖 근거

폴더 체계는 공개된 방법들을 조합한 것입니다.

- **Jeff Su** — *This Simple File Management System Changed My Life!* : 5단계 깊이, 단계별 2자리 번호, `99` 아카이브 전용, 날짜 해상도 4단계
- **떼끄** — *2025 현재 가장 효율적인 폴더 정리 방법* : 위 방법의 2년 적용 사례, 종료 프로젝트를 99로 내리는 운영
- **PARA (Tiago Forte)** — 상위 4역할(Projects / Areas / Resources / Archive)
- **Johnny Decimal** — 영역→범주 2단계 번호로 파일에 고유 주소 부여

---

<div align="center">

**v2.0.0** · [CHANGELOG](CHANGELOG.md) · [MIT License](LICENSE) · Copyright © 2026 Declan Jeon

</div>
