---
name: second-brain
description: Use at the start and end of every agent task or session (any model, any harness) to record who worked on what, when, with which model and requirement into the agent work ledger and Obsidian vault; also use when capturing notes, deciding where a file or note belongs, organizing or re-organizing folders (Documents, home, archives), maintaining an Obsidian vault, or before moving any existing folder a program, systemd unit, symlink or Wine app may reference.
---

# Second Brain — 번호 기반 폴더 체계 + 에이전트 작업일지

> **원본 위치**: `~/Documents/Projects/Products/01_Persnal_Work/second-brain/`
> 각 런타임의 `skills/second-brain`은 이 폴더의 **복사본**이다. 고칠 것은 원본에서 고치고 `scripts/install.sh`를 다시 돌려 배포한다. 복사본을 직접 고치면 다음 설치에서 되돌아간다.
> 원본을 옮겼다면 같은 명령을 다시 돌린다. 설치본과 지침 경로가 새 위치를 따라 갱신된다.

## 설치 — 시스템의 모든 에이전트에 설치 (Windows·macOS·Linux)

스킬을 새로 복제했거나, 폴더를 옮겼거나, 원본을 고쳤거나, 새 에이전트를 설치했으면 이것만 돌린다.

```bash
python3 scripts/install.py                 # 복사 설치 + 상시발동 규칙 (Windows: py scripts/install.py)
python3 scripts/install.py --refresh-rules # 기존 ## Second Brain 규칙을 v2.0으로 갱신
python3 scripts/install.py --dry-run       # 바뀔 것만 확인
python3 scripts/install.py --skills-only   # 스킬 설치만 (지침 규칙 등록 안 함)
python3 scripts/install.py --symlink       # 심볼릭 링크 방식이 필요할 때
```

- Linux·macOS에서는 `bash scripts/install.sh` 래퍼도 동일하게 동작한다(macOS Bash 3.2 포함).
- 설치된 런타임을 자동으로 찾아 `skills/second-brain`에 **실제 파일을 복사**한다(pi·codex·claude·gemini·opencode·hermes·omo).
- 원본과 내용이 같으면 아무것도 하지 않고, 다르면 원본 기준으로 동기화한다(대상에만 있는 파일은 제거).
- 심볼릭 링크가 걸려 있으면 실제 복사본으로 교체한다.
- 원본 폴더 자신은 건드리지 않는다.
- 상시 발동 규칙을 각 에이전트 지침 파일에 넣는다. 여러 런타임이 같은 지침 파일을 공유하면 **한 번만** 쓴다(중복 삽입 없음).
- 에이전트는 복사본 경로에서도 스크립트를 그대로 실행할 수 있다(볼트 기본 경로 `$SECOND_BRAIN_VAULT` 또는 `~/brain` 기준).

## 에이전트 세컨드브레인 루프 (`Recall → Work → Capture → Log`)

이 스킬은 단순 작업일지가 아니라 에이전트가 **과거 기억을 조회하고 새 지식을 축적하는 세컨드브레인**이다.

| 단계 | 하는 일 | 명령 |
|---|---|---|
| 1. **Recall (작업 전)** | 과거 결정·실패 교훈·프로젝트 맥락 조회 | `python3 scripts/brain_recall.py --brief --query "<주제>"` |
| 2. **Work (작업 중)** | 기존 결정·제약을 참고해 작업 수행 | — |
| 3. **Capture (발견 시)** | 재사용할 지식·결정·교훈을 PARA 폴더에 저장 | `python3 scripts/capture_note.py --kind lesson --title "..."` |
| 4. **Log (작업 종료)** | 원장(CSV) + 세션 노트 + 대장(xlsx) 갱신 | `python3 scripts/log_agent_run.py ... --decisions ... --lessons ... --build` |
| 하루 종료 | 여러 세션을 `06_Agents/02_Daily/YYYY-MM-DD.md` 한 장으로 묶는다 | `python3 scripts/daily_rollup.py` |
| 주기 점검 | 볼트 깊이·파일 수·원장·세션 노트 정합성 점검 및 인덱스 갱신 | `python3 scripts/vault_audit.py` / `brain_recall.py --write-index` |

### 에이전트 읽기/쓰기 경계

| 영역 | 권한 | 비고 |
|---|---|---|
| `00_Inbox` | 읽기 + 쓰기 | `capture_note.py --kind inbox` |
| `01_Projects` / `02_Areas` / `03_Resources` | 읽기 + 추가 | 기존 사용자 노트 무단 덮어쓰기 금지 (`--update-if-exists` 시 `## 메모` 보존) |
| `04_Journal`, `05_Meta` | 읽기 전용 | 사람 개인 저널 및 템플릿(`scaffold_vault.py` 최초 생성 제외) |
| `06_Agents` | 읽기 + 쓰기 | 원장·세션 노트·일일 요약·`brain-index.md` |
| `99_Archive` | 기본 검색 제외 | `--include-archive` 지정 시만 조회 |

```bash
python3 scripts/log_agent_run.py \
  --agent pi --model claude-sonnet-4.5 \
  --requirement "한 줄 요구사항" \
  --tasks "한 일1; 한 일2" --output "산출물 경로" \
  --decisions "핵심 결정1" --lessons "주의할 점1" \
  --next "다음 할 일1" --related "[[관련-노트]]" \
  --status 완료 --tags 태그1,태그2 \
  --start 14:00 --end 15:20 --build
```

- `--status`: `완료` `부분` `중단` `실패` `진행`. 실패·중단도 기록한다(그게 히스토리의 값이다).
- 기록은 **요약만**. 대화 전문·토큰 수·프롬프트 원문은 넣지 않는다.
- **모델·제공자는 환경에서 읽는다.** `--model`/`--provider` 생략 시 `$PI_MODEL`·`$PI_PROVIDER`가 들어간다. 기억이나 추측으로 모델명을 적지 않는다 — 확인할 수 없으면 `(미기록)`으로 남긴다. 틀린 모델명은 기록 전체를 쓸모없게 만든다.
- **원본은 `06_Agents/00_Ledger/agent-worklog.csv`(append-only).** xlsx는 여기서 생성되는 결과물이므로 직접 고치지 않는다.

## 대장(엑셀) 구조

`06_Agents/00_Ledger/agent-worklog.xlsx` — 열면 바로 전체가 보인다.

| 시트 | 내용 |
|---|---|
| `Dashboard` | 총 세션·총 시간·에이전트 수·모델 수 / 에이전트별 표 + 막대 차트 / 모델별 / 상태별 / 최근 10건 |
| `Ledger` | ID·날짜·시작·종료·소요(분)·에이전트·제공자·모델·요구사항·처리내용·산출물·상태·태그·노트경로 |
| `Daily` | 날짜별 세션 수·시간·사용한 에이전트·모델 |

원장만 고쳤으면: `python3 scripts/build_ledger.py ~/brain`

## 하루 마감

```bash
python3 scripts/daily_rollup.py --date 2026-12-01   # 기본값 = 오늘
```

→ `06_Agents/02_Daily/YYYY-MM-DD.md` 생성: 총 건수·시간, 모델·상태 집계, **타임라인 표**, 산출물, 처리내용, 메모.
세션 노트는 위키링크(`[[20261201-01-…]]`)로 연결된다.

- 이 파일은 **생성물**이다. 재생성하면 타임라인·산출물은 원장 기준으로 덮어서 갱신된다.
- 단, **`## 메모` 블록은 사람이 쓰는 자리이므로 보존된다.** 판단·결정은 여기에 남긴다.

## 핵심 원칙

**폴더는 "어디 있나"를 담당하고, 링크는 "무엇과 관련 있나"를 담당한다.**
분류를 완벽하게 만들려 하지 않는다. 규칙 두 개만 지키고 계속 쓴다.

| 규칙 | 내용 |
|---|---|
| **5단계** | 내가 만든 폴더는 최대 5단계. 6단계부터는 파일만. git 저장소·node_modules 내부는 예외(남의 구조는 건드리지 않는다). |
| **2자리 번호** | 모든 단계의 폴더 앞에 `00`~`99`. 자주 쓰는 것일수록 낮은 번호. `99`는 아카이브 전용. |
| **PARA 역할** | 최상위는 진행중·상시·참고·보관 4역할로 나눈다. |

번호를 붙이는 순간 "이름 알파벳 순"이 아니라 **내가 정한 중요도 순**으로 항상 위에 고정되고, 이름 짓기 고민이 사라진다.

## 표준 골격

```
00_Inbox          캡처. 아직 내 것이 아닌 것
01_Projects       마감이 있는 일 (끝낼 수 있는 단위)
02_Areas          계속 관리하는 영역 (건강·재무·커리어·관계)
03_Resources      참고 자료 (조사·강의·레퍼런스)
04_Journal        시간축 (daily/weekly)
05_Meta           볼트 운영 (templates/attachments)
06_Agents         에이전트 작업일지 (00_Ledger / 01_Sessions / 02_Daily / 03_Reports)
99_Archive        끝난 것 (삭제 대신 여기로)
```

하위 단계도 같은 규칙: `01_Projects/01_성경릴스-시즌2/01_대본/`.

볼트 생성은 스크립트로 한다(크로스플랫폼, 멱등, 기존 파일 보존):

```bash
python3 scripts/scaffold_vault.py ~/brain   # Linux/macOS는 bash scripts/scaffold_vault.sh 가능
```

Obsidian: 폴더 열기 → `~/brain`. 첨부는 `05_Meta/attachments`, 새 노트는 `00_Inbox`로 이미 설정된다.

## 어디에 넣을까 — 판단표

| 대상 | 위치 | 판단 기준 |
|---|---|---|
| 방금 떠오른 생각, 받은 링크·파일 | `00_Inbox` | **분류하면서 캡처하지 않는다** |
| 기한과 "끝"이 있는 일 | `01_Projects/<프로젝트>/` | 완료 조건을 한 문장으로 쓸 수 있는가 |
| 끝이 없고 계속 관리하는 것 | `02_Areas/<영역>/` | 매달 "지키고 있나"를 물을 수 있는가 |
| 나중에 볼 남의 자료 | `03_Resources/<주제>/` | 내 판단이 아니라 인용 대상인가 |
| 그날/그 주 기록 | `04_Journal/` | 날짜가 유일한 식별자인가 |
| 에이전트가 한 작업 | `06_Agents/01_Sessions/<날짜>/` | 누가·무슨 모델로·무엇을 했는가 |
| 끝났거나 안 쓰는 것 | `99_Archive/` | 지우기 아깝지만 지금 안 쓰는가 |

애매하면 **더 낮은 번호(=더 자주 쓰는 곳)** 로 넣는다. 잘못 넣은 것은 주 1회 비울 때 고치면 되고, 안 넣은 것은 사라진다.

## 운영 사이클

1. **캡처 (항상)** — `00_Inbox`에만 넣는다. 폴더를 새로 만들지 않는다.
2. **비우기 (주 1회)** — Inbox를 순서대로: 버린다 → `01` → `02` → `03` → `04`.
3. **내리기 (프로젝트 종료 시)** — 삭제하지 않고 `99_Archive/YYYY/`로 이동.
4. **점검 (분기 1회)** — 5단계 초과 폴더, 파일 99개 초과 폴더, `04_Journal` 백업.

## 기존 폴더를 옮길 때 — 반드시 의존성 검사 먼저

옮기기 전에 **시스템이 그 경로를 쓰고 있는지** 실제로 확인한다. 추측하지 않는다.

```bash
python3 scripts/dependency_scan.py "/path/to/folder"
python3 scripts/dependency_scan.py "/home/user/Documents" --wine   # Linux Wine 앱 매핑까지
```

| 판정 | 의미 | 조치 |
|---|---|---|
| `PROTECTED` | XDG 표준 폴더 자체, 실행 중 프로세스, systemd 유닛, Wine 매핑이 사용 | **옮기지 않는다.** 필요하면 앱 설정을 먼저 바꾼다 |
| `CAUTION` | 심볼릭 링크나 앱 설정이 경로를 저장 | 옮긴 뒤 링크·설정을 갱신 |
| `SAFE` | 확인된 의존성 없음 | 이동 가능 |

`SAFE`여도 이동 후 **대상 경로에서 한 번 열어 확인**하고, 이동한 위치를 사용자에게 보고한다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 |
|---|---|---|
| 캡처하면서 분류 | 캡처가 느려져서 안 하게 된다 | Inbox에 던지고 주 1회 정리 |
| 폴더를 더 만든다 | 깊이·개수가 늘어 찾기가 어려워진다 | 기존 7개(`00`~`06`) 또는 `99` 하위로 넣거나 태그·링크 사용 |
| 새 분류 체계를 또 도입 | 이미 하던 사람이 멈춘 지점 | 번호 규칙 유지, 이름만 조정 |
| 끝난 일을 삭제 | 판단 비용이 크고 복구가 안 된다 | `99_Archive`로 내린다 |
| 코드 저장소를 템플릿에 맞춤 | 빌드·스크립트·절대경로가 깨진다 | 저장소 내부 구조는 그대로 둔다 |
| 이름에 공백·`&`·`|` 사용 | 스크립트·백업에서 깨진다 | `-` 또는 `_` |
| 날짜 형식 혼용 | 정렬이 깨진다 | `YYYY-MM-DD` 하나만 |
| 실패한 작업을 기록하지 않음 | 같은 실수를 반복하고, 시도 횟수가 보이지 않는다 | 상태 `실패`로 남긴다 |
| 모델명을 기억으로 적기 | 틀린 모델명은 히스토리의 신뢰를 깬다 | `$PI_MODEL`·`$AGENT_MODEL` 등 환경변수에서 읽는다. 모르면 `(미기록)` |
| xlsx를 직접 편집 | 다음 생성 때 덮어써진다 | CSV를 고치고 재생성 |

## 빠른 참조

- 파일명: `YYYY-MM-DD-제목.md` (저널, 레거시 `YYYY-MM-DD 제목.md` 허용), `제목.md` (그 외)
- 노트 연결: `[[위키링크]]` — 폴더를 더 파지 말고 링크를 쓴다
- 폴더 안 파일이 99개를 넘으면 → 하위 폴더 `01_…`, `02_…`로 쪼갠다
- 상세 명명 규칙·번호 배정 절차·근거: `references/taxonomy.md`
