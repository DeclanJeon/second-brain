# Second Brain v1.1.0 설계 문서

## 1. 개요 및 목표

`second-brain` 스킬 및 자동화 스크립트(v1.0.1 기준)에 대한 전체 감사에서 발견된 P0~P3 결함, 문서 드리프트, 동시성/경계값 취약점을 해결하고, 회귀 테스트(`pytest`)와 볼트 무결성 감사 도구(`vault_audit.py`)를 추가해 v1.1.0으로 정비한다.

## 2. 감사에서 발견된 문제점 (P0 ~ P3)

### P0 (치명 / 데이터·보안·정확성)
1. **`scaffold_vault.sh`**: 초기 `agent-worklog.csv` 헤더가 13열(`provider` 누락)이고 UTF-8 BOM이 없어 `log_agent_run.py`의 14열 스키마와 불일치.
2. **`dependency_scan.sh`**:
   - systemd 유닛 검사 시 `%h`/`$HOME` 치환에 `$HOME`이 이중 접두어로 붙고, `${n%.*}`가 `.timer`/`.service` 구분 없이 확장자를 제거해 `systemctl --user is-enabled` 오동작 가능.
   - `/tmp/.depscan_links$$`, `/tmp/.depscan_cfg$$` 예측 가능한 임시 파일 사용(심볼릭 링크 공격/충돌 위험).
   - `--wine` 검사에서 `found=1`만 설정하고 최종 `판정`에 반영하지 않음.
   - `$HOME` 보호 분기가 `XDG_HIT -eq 1`일 때만 동작해 XDG 미매칭 시 `$HOME` 자체 경고가 누락됨.
3. **`build_ledger.py`**:
   - `style_header(dash, m0, 2)`가 1~2열에 적용되어 `m0` 모델 표(6~7열) 헤더 서식이 어긋나는 버그.
   - `wb.save(out)`이 비원자적이어서 중단 시 `.xlsx` 파일 손상 위험.
   - `openpyxl` 미설치 시 raw `ModuleNotFoundError` 대신 친절한 설치 안내 필요 (`requirements.txt` 부재).

### P1 (기능·동시성·무결성)
1. **`log_agent_run.py`**:
   - `parse_hhmm`이 `00:00~23:59` 범위 검증 없이 문자열을 슬라이싱/계산.
   - `--date` 형식(`YYYY-MM-DD`) 검증 부재.
   - 파일 락(`fcntl.flock`) 없이 CSV 읽기/쓰기 수행, `seq = len(existing) + 1` 방식이라 행 삭제 후 ID 중복 가능.
   - 기존 세션 노트 덮어쓰기 방지(no-clobber) 및 `--update RUN_ID`(기존 `## 메모` 섹션 보존) 기능 부재.
   - `$PI_MODEL` / `$PI_PROVIDER` 외 런타임(`agy`, `claude`, `codex` 등) 환경변수 폴백 부재.
   - YAML frontmatter 및 Markdown 표 셀(`|`) 이스케이프 미처리, 빈 태그 시 불필요한 따옴표/공백.
2. **`install.sh`**:
   - `.pytest_cache` 제외 누락으로 테스트 실행 후 배포/검증 시 원본 불일치 발생 가능.
   - 죽은 분기(`if [ "$instr" != "-" ] && [ -e "$instr" ]` 양쪽 동일 출력) 및 미사용 변수(`ok_rule=1`).
   - 지침 파일에 이미 `second-brain`이 있으나 `SKILL.md` 경로가 바뀐 경우 자동 갱신하지 않음 (`## Second Brain` 섹션 범위로 한정해 안전하게 갱신 필요).
   - 검증 루프에서 `copy, 원본과 다름` 출력만 하고 exit 0 반환.
3. **`daily_rollup.py`**:
   - `keep_memo`가 `^## `에서 멈춰 `## 메모` 하위에 `## ` 소제목이 있으면 이후 내용 유실 가능.
   - 0건일 때 상단 요약에 후행 ` · `가 남고 빈 모델 표가 생성됨.
   - 타임라인 정렬에 `id` 타이브레이커 부재, `--date` 검증 부재, Markdown 이스케이프 부재.

### P2 (레이아웃·도구·테스트)
1. **`build_ledger.py`**:
   - `F`열 너비 `18`이 모델명 표시에 좁음(`34`로 확대), 차트 위치 `F15`가 모델 행 수 증가 시 겹칠 수 있음(`I8`로 이동).
   - `recent` 정렬에 `id` 타이브레이커 누락.
   - `wrap_text` 열 인덱스가 `provider` 추가 전 기준(`8, 9, 10`)으로 남아 `요구사항/작업/산출물`(`9, 10, 11`)과 1열 어긋남.
2. **신규 `scripts/vault_audit.py`**:
   - 볼트 폴더 깊이(>5), 최상위 번호(>99), CSV 14열 스키마, 중복 ID, 날짜/시간 유효성, 누락/고아 세션 노트, `(미기록)` 모델 경고를 점검하는 읽기 전용 감사 스크립트 필요.
3. **자동 회귀 테스트(`tests/test_second_brain.py`) 부재**.

### P3 (문서 정합성)
- `SKILL.md` 오탈자(`교첌한다` → `교체한다`), `기존 6개` → `기존 7개(00~06)`/`99` 반영, 파일명 표기(`YYYY-MM-DD-제목.md` 표준화 + `YYYY-MM-DD 제목.md` 레거시 안내).
- `README.md` 배지(`1.0.1` → `1.1.0`)와 푸터(`v1.0.0` → `v1.1.0`) 불일치, `기존 6개` 수정, `vault_audit.py`/`--update` 반영.
- `references/taxonomy.md` `6개(00~05, 99)` 및 한자 오타(`末尾` → `끝부분`), `02_Daily` 작성 주체(사람+에이전트 롤업), 파일명 규칙 통일.
- `docs/troubleshooting.md` L45(`규칙 블록은 자동으로 고쳐지지 않는다`)와 `SKILL.md` 간 충돌 해소.

## 3. 스크립트별 수정 계약

### `scripts/scaffold_vault.sh`
- `06_Agents/00_Ledger/agent-worklog.csv` 생성 시 UTF-8 BOM(`\xef\xbb\xbf`) + 14열 헤더(`id,date,start,end,minutes,agent,provider,model,requirement,tasks,output,status,tags,note`) 작성.

### `scripts/dependency_scan.sh`
- `TMPDIR_SCAN=$(mktemp -d)` + `trap 'rm -rf "$TMPDIR_SCAN"' EXIT INT TERM`.
- 미사용 `HITS` 변수 제거.
- systemd 검사: `%h` 또는 `$HOME` 접두어를 한 번만 치환해 절대경로 정규화, `systemctl --user is-enabled "$n"` (전체 유닛명 유지).
- `--wine` 매칭 시 `WINE_HIT=1` 설정 후 `PROTECTED` 판정에 포함.
- `[ "${TARGET%/}" = "$HOME" ]` 보호 분기를 최상위 조건으로 분리.

### `scripts/build_ledger.py` & `requirements.txt`
- `requirements.txt` 생성 (`openpyxl>=3.1`).
- `openpyxl` 임포트 실패 시 설치 명령(`pip install -r requirements.txt`) 안내 후 exit 1.
- `style_header(ws, row: int, ncols: int, start_col: int = 1)` 확장; `m0` 테이블에 `style_header(dash, m0, 2, start_col=6)` 적용.
- `recent` 정렬 키: `(r.get("date", ""), r.get("start", ""), r.get("id", ""))`.
- `dash` 열 너비 `F: 34`, 차트 앵커 `I8`.
- `det` `wrap_text = j in (9, 10, 11)`.
- 동일 디렉터리 임시 파일에 저장 후 `os.replace()`로 원자적 교체.

### `scripts/install.sh`
- `same_as_src` 및 `sync_copy`에 `--exclude=.pytest_cache` 추가.
- 죽은 `if/else` 및 미사용 `ok_rule` 제거, `sync_copy` 실패 추적.
- 지침 파일 갱신 시 `## Second Brain` 섹션 내부의 `SKILL.md` 경로만 현재 설치 경로로 안전하게 업데이트 (타 섹션 무변경 보장).
- 최종 검증 루프에서 `copy, 원본과 다름` 발견 시 비정상 종료 코드(`exit 1`) 반환.

### `scripts/log_agent_run.py`
- `--date` (`YYYY-MM-DD`) 및 `parse_hhmm` (`00<=H<=23`, `00<=M<=59`) 엄격 검증.
- 모델/프로바이더 자동 탐지: CLI 인자 > `PI_MODEL`/`PI_PROVIDER` > 범용/런타임 환경변수(`AGENT_MODEL`, `AGENT_PROVIDER`, `ANTHROPIC_MODEL`, `OPENAI_MODEL`, `GEMINI_MODEL`, `MODEL`, `PROVIDER`) > `(미기록)`.
- `fcntl.flock`으로 원장 디렉터리 락 파일 잠금 후 읽기/쓰기.
- `seq`: 당일 기존 ID의 최대 순번 + 1 (`max + 1`). 노트 경로 충돌 시 접미사 부여로 기존 노트 덮어쓰기 방지.
- `--update RUN_ID`: 기존 행 갱신 및 해당 세션 노트의 `## 메모` 이하 사용자 작성 내용 보존.
- YAML frontmatter 값 이스케이프 및 빈 태그 처리, Markdown 표 셀 `|` 이스케이프.

### `scripts/daily_rollup.py`
- `--date` (`YYYY-MM-DD`) 검증.
- `keep_memo`: `^## 메모\s*$` 시작점부터 파일 끝(EOF)까지 보존.
- 0건일 때 깔끔한 빈 상태 문구 출력(후행 ` · ` 및 빈 모델 표 제거).
- 타임라인 정렬에 `id` 타이브레이커 추가, Markdown 표 셀 이스케이프.

### `scripts/vault_audit.py`
- CLI: `--vault` (기본 `~/brain`), `--max-depth` (기본 `5`), `--max-files` (기본 `99`), `--json`.
- 검사 항목: 볼트/원장 존재 여부, 폴더 깊이 초과, 최상위 번호 초과, CSV 14열 헤더/행 열 수, 중복 `id`, `date`/`start`/`end` 유효성, 누락/고아 세션 노트, `(미기록)` 모델 경고.
- 오류(error) 존재 시 exit 1, 경고(warning)만 있거나 정상일 시 exit 0.

## 4. 테스트 및 배포 전략

- `tests/test_second_brain.py`: 모든 테스트는 `pytest`의 `tmp_path`와 격리된 `HOME` 환경변수를 사용해 실제 `~/brain` 및 사용자 홈 설정을 절대 수정하지 않는다.
- 검증 순서:
  1. `bash -n scripts/*.sh`
  2. `python3 -m py_compile scripts/*.py`
  3. `pytest -q tests/`
  4. `bash scripts/install.sh && bash scripts/install.sh --dry-run` (`정상 9`)
  5. `python3 scripts/vault_audit.py --vault ~/brain` (읽기 전용 감사)
  6. `python3 scripts/log_agent_run.py --agent agy ... --build` (작업 기록)
