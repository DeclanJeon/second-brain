# Changelog

## v2.0.0 — 2026-12-01

### Windows · macOS · Linux 크로스플랫폼 + 에이전트 세컨드브레인 전환

- **크로스플랫폼 코어 (`_platform.py`, `install.py`, `scaffold_vault.py`, `dependency_scan.py`)**:
  - POSIX(`fcntl`) / Windows(`msvcrt`) / 폴백(`O_EXCL`) 파일 락, UTF-8 콘솔 출력(`configure_stdio`), `$SECOND_BRAIN_VAULT` 기본 볼트 지원, `.as_posix()` 상대경로 정규화.
  - 기존 `.sh` 파일은 macOS Bash 3.2에서도 동작하는 얇은 POSIX 래퍼로 전환.
  - `dependency_scan.py`에 macOS(`LaunchAgents`, `lsof`, 표준 폴더) 및 Windows(`Startup`, `AppData`, 정션/심볼릭 링크) 검사 추가.
- **에이전트 세컨드브레인 루프 (`Recall → Work → Capture → Log`)**:
  - `scripts/brain_recall.py` 추가 — 키워드/태그/스코프별 검색, `--scope lessons` 실패·교훈 조회, `--brief` 컨텍스트 브리핑, `--write-index`(`06_Agents/03_Reports/brain-index.md`) 생성.
  - `scripts/capture_note.py` 추가 — `inbox`/`project`/`area`/`resource`/`decision`/`lesson` 노트 생성, 깊이 5·경로 탈출 검증, `--update-if-exists` 시 `## 메모` 보존.
  - `scripts/log_agent_run.py`에 `--decisions`, `--lessons`, `--next`, `--related` 옵션 추가(14열 CSV 스키마 하위 호환 유지).
  - `scaffold_vault.py`에 `05_Meta/templates/decision.md` 및 `lesson.md` 템플릿 추가.
- **문서·테스트**: `docs/design-v2.0.md` 작성, `SKILL.md`/`README.md`/`references/taxonomy.md`/`docs/troubleshooting.md` v2.0 반영, `tests/test_second_brain.py` 크로스플랫폼 및 Recall/Capture 테스트 확장.

## v1.1.0 — 2026-12-01

### 안정성·감사·테스트 보강 (P0~P3 일괄 개선)

- **`scaffold_vault.sh`** — 초기 `agent-worklog.csv`를 UTF-8 BOM 포함 14열(`provider` 포함) 스키마로 통일.
- **`dependency_scan.sh`** — `mktemp -d` + `trap` 정리, systemd `%h`/`$HOME` 치환 및 유닛명 보존, `--wine` 결과의 `PROTECTED` 판정 반영, `$HOME` 보호 분기 독립.
- **`build_ledger.py` & `requirements.txt`** — `openpyxl` 미설치 시 안내 후 종료, `style_header(..., start_col=1)`로 `m0` 모델 표 헤더 버그 수정, `F`열 너비 `34` 및 차트 위치 `I8` 조정, `recent` 정렬에 `id` 타이브레이커 추가, `wrap_text` 열 인덱스(`9, 10, 11`) 보정, 임시 파일 + `os.replace()` 원자적 저장.
- **`install.sh`** — `.pytest_cache` 제외, `## Second Brain` 섹션 내부 `SKILL.md` 경로 자동 갱신, 검증 실패 시 non-zero 종료.
- **`log_agent_run.py`** — `--date`·`HH:MM` 범위 검증, 다중 런타임 환경변수 폴백, YAML/Markdown 이스케이프, `fcntl.flock` 동시성 잠금, `max+1` ID 채번 및 노트 덮어쓰기 방지, `--update RUN_ID`(`## 메모` 보존) 추가.
- **`daily_rollup.py`** — `--date` 검증, `## 메모` EOF까지 보존, 0건 출력 정돈, `id` 타이브레이커 및 Markdown 이스케이프.
- **`vault_audit.py` & `tests/test_second_brain.py`** — 읽기 전용 볼트 감사 도구 및 격리된 `pytest` 회귀 테스트 스위트 추가.
- **문서** — `docs/design-v1.1.md` 작성 및 `SKILL.md`·`README.md`·`references/taxonomy.md`·`docs/troubleshooting.md` 정합성 수정.

## v1.0.1 — 2026-12-01

### 설치 방식을 복사 설치로 변경

- **`install.sh`** — 기본 동작을 심볼릭 링크에서 **실제 파일 복사**로 바꿨다.
  - 런타임마다 독립된 `skills/second-brain` 디렉터리를 만든다.
  - 원본과 내용이 같으면 아무것도 하지 않고, 다르면 원본 기준으로 동기화한다(`rsync --delete`, 대상에만 있는 파일 제거).
  - 심볼릭 링크가 걸려 있으면 실제 복사본으로 교체한다.
  - 예전 동작이 필요하면 `--symlink`.
  - `--links-only`는 `--skills-only`의 별칭으로 유지.
- **지침 규칙의 경로**를 하드코딩에서 설치 시점의 원본 경로 기반으로 바꿈 — 스킬을 옮겨도 지침이 깨지지 않은 경로를 가리킨다.
- **README** — 한 줄 설치(clone + install.sh) 안내 추가, 버전 배지를 1.0.1로 갱신.
- **원본 위치 표기 정정** — `04_Skills/Skills-and-Automation/second-brain` → `01_Persnal_Work/second-brain`.

## v1.0.0 — 2026-12-01

첫 릴리스. 폴더 분류 체계와 에이전트 작업일지를 한 스킬로 묶었다.

### 추가

- **`install.sh`** — 설치된 에이전트 런타임을 자동으로 찾아 `skills/second-brain` 심볼릭 링크를 걸고, 각 지침 파일에 상시 발동 규칙을 넣는다.
  - 멱등: 이미 올바른 링크면 아무것도 하지 않는다.
  - 같은 이름의 실제 디렉터리는 덮어쓰지 않고 경고만 낸다.
  - 여러 런타임이 공유하는 지침 파일은 실제 경로 기준으로 중복을 감지해 한 번만 쓴다.
  - `--dry-run`, `--links-only` 지원.
- **`scaffold_vault.sh`** — Obsidian 볼트 골격(`00_Inbox` ~ `99_Archive`, `06_Agents`)과 `.obsidian` 설정, 노트 템플릿을 만든다. 기존 파일은 건드리지 않는다.
- **`log_agent_run.py`** — 세션 1건을 원장(CSV)에 append하고 세션 노트를 만든다. 세션 ID는 `YYYYMMDD-NN`.
- **`build_ledger.py`** — CSV에서 Excel 대장을 생성한다. `Dashboard`(KPI·에이전트별·모델별·상태별·최근 10건·막대 차트), `Ledger`(14컬럼 상세), `Daily` 시트.
- **`daily_rollup.py`** — 하루치 세션을 한 장으로 묶는다. 타임라인·산출물·처리 내용은 원장에서 재생성되고, `## 메모` 블록은 보존된다.
- **`dependency_scan.sh`** — 폴더 이동 전 XDG·실행 프로세스·systemd·심볼릭 링크·앱 설정·Wine 매핑을 검사하고 `PROTECTED` / `CAUTION` / `SAFE`로 판정한다.
- **`SKILL.md`** — 발동 조건, 기록 프로토콜, 배치 판단표, 운영 사이클, 흔한 실수.
- **`references/taxonomy.md`** — 번호 배정 절차, 명명 규칙, 깊이 규칙의 예외 경계, PARA 매핑, 근거.
- **`LICENSE`** — MIT.

### 설계 원칙

- **원본은 하나.** 각 런타임의 스킬 경로는 원본 디렉터리를 가리키는 심볼릭 링크다. 사본을 만들지 않는다.
- **원본은 CSV.** 대장(xlsx)은 생성물이므로 직접 고치지 않는다.
- **모델명은 환경에서 읽는다.** `$PI_MODEL` / `$PI_PROVIDER`. 확인할 수 없으면 `(미기록)`.
- **이동 전에 확인한다.** 폴더 정리는 이동이 아니라 의존성 확인에서 시작한다.

### 검증

- 볼트 생성 멱등성(재실행 시 생성 0건)
- `install.sh` 멱등성(2회차 링크 생성 0 · 규칙 추가 0), 링크 삭제 후 재생성 복구
- 의존성 판정: 시스템 경로 → `PROTECTED`, 일반 작업 폴더 → `SAFE`
- 대장 생성 후 외부 XLSX 도구로 시트·차트·값 재검증
- 일일 요약 재생성 시 `## 메모` 보존, 세션 0건 날짜에서도 정상 생성
