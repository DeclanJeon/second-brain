# Second Brain v2.0.0 설계 문서 (크로스플랫폼 + 에이전트 세컨드브레인)

## 1. v1.1.0의 한계와 v2.0.0 목표

### 한계
1. **OS 종속성**:
   - `log_agent_run.py`가 POSIX 전용 `fcntl`에 의존해 Windows에서 즉시 크래시(`ModuleNotFoundError`).
   - `install.sh`가 Bash 4+ `declare -A` 및 GNU `readlink -f`/`rsync`/`tar`에 의존해 Windows 네이티브 및 macOS 기본 Bash 3.2에서 실패.
   - `scaffold_vault.sh`와 `dependency_scan.sh`가 Linux 셸 환경(`/proc`, `xdg-user-dir`, `systemctl --user`)에만 맞춰져 Windows·macOS 지원 불가.
2. **Write-only 작업일지 구조**:
   - 에이전트가 작업 시작 전 과거 결정·실패 교훈·프로젝트 맥락을 조회(Recall)하는 도구와 지침이 없음.
   - 작업 중 발견한 재사용 지식·결정·트러블슈팅을 PARA 폴더(`01_Projects`/`02_Areas`/`03_Resources`)로 승격 저장(Capture)하는 도구가 없음.

### v2.0.0 목표
1. **Windows · macOS · Linux 100% 호환**: 핵심 로직을 Python 3.10+ 표준 라이브러리 기반 단일 코어(`_platform.py`, `install.py`, `scaffold_vault.py`, `dependency_scan.py`)로 통합하고, 기존 `.sh`는 macOS Bash 3.2에서도 동작하는 얇은 래퍼로 유지한다.
2. **에이전트 세컨드브레인 4단계 루프 (`Recall → Work → Capture → Log`)**:
   - **Recall**: `brain_recall.py --brief --query "<주제>"`로 활성 프로젝트, 관련 지식 노트, 주의할 실패 교훈, 최근 세션을 컨텍스트로 로드.
   - **Work**: 기존 결정·제약을 참고해 작업 수행.
   - **Capture**: `capture_note.py`로 재사용 가치 있는 지식·결정·교훈을 PARA 폴더에 저장하고 `[[위키링크]]`로 연결.
   - **Log**: `log_agent_run.py --decisions ... --lessons ... --next ... --related ... --build`로 원장·세션 노트·대장 갱신.
3. **하위 호환성**: `06_Agents/00_Ledger/agent-worklog.csv` 14열 스키마를 그대로 유지해 기존 볼트 데이터를 무변경 호환한다.

## 2. 아키텍처

### 크로스플랫폼 공통 계층 (`scripts/_platform.py`)
- `configure_stdio()`: Windows 콘솔(`cp949`)에서도 UTF-8 출력을 깨뜨리지 않도록 `reconfigure(encoding="utf-8", errors="replace")` 적용.
- `detect_os()`: `windows` / `macos` / `linux` 반환.
- `default_vault()`: `$SECOND_BRAIN_VAULT` 환경변수 우선, 미설정 시 `Path.home() / "brain"`.
- `posix_rel(path, base)`: 모든 저장/출력 상대 경로를 `/` 구분자(`.as_posix()`)로 통일.
- `file_lock(lock_path, timeout=15.0)`: POSIX(`fcntl.flock`), Windows(`msvcrt.locking` 1바이트 논블로킹 재시도), 폴백(`O_CREAT|O_EXCL`) 지원.
- `yaml_scalar()`, `slugify()`: 공용 이스케이프/슬러그 헬퍼.

### 에이전트 읽기/쓰기 경계
| 영역 | 에이전트 권한 | 비고 |
|---|---|---|
| `00_Inbox` | 읽기 + 쓰기 (`capture_note.py --kind inbox`) | 임시 캡처 |
| `01_Projects`, `02_Areas`, `03_Resources` | 읽기 + 추가 (`capture_note.py`) | 기존 사용자 노트 무단 덮어쓰기 금지(`--update-if-exists` 시 `## 메모` 보존) |
| `04_Journal` | 읽기 전용 | 사람 개인 저널 |
| `05_Meta` | 읽기 전용 (`scaffold_vault.py` 최초 생성 제외) | 템플릿·Obsidian 설정 |
| `06_Agents` | 읽기 + 쓰기 (`log_agent_run.py`, `daily_rollup.py`, `build_ledger.py`, `brain_recall.py --write-index`) | 에이전트 전용 원장/세션/인덱스 |
| `99_Archive` | 기본 검색 제외 (`--include-archive` 시만 조회) | 종료/보관 자료 |

## 3. 테스트 및 배포 전략
- 모든 테스트(`tests/test_second_brain.py`)는 `tmp_path`와 격리된 `HOME`에서 실행해 실제 `~/brain`과 사용자 홈을 절대 수정하지 않는다.
- 배포: `python3 scripts/install.py --refresh-rules`로 9개 런타임 복사본 및 `## Second Brain` 지침 섹션(타 섹션 무변경)을 갱신하고 `python3 scripts/install.py --dry-run`으로 검증한다.
