# 설치 트러블슈팅

"에이전트가 second-brain을 안 읽는다"의 원인은 거의 항상 셋 중 하나다: **설치본이 없다 · 설치본이 원본과 다르다 · 지침이 옛 경로를 가리킨다.** 아래 순서대로 확인하면 3분 안에 갈린다.

## 1. 3줄 진단

```bash
cd <원본 경로>/second-brain            # 원본에서 실행
bash scripts/install.sh --dry-run      # 설치본이 원본과 같은지
head -8 ~/.agents/skills/second-brain/SKILL.md   # 실제로 읽히는지
grep -rn "second-brain/SKILL.md" ~/.agents/DEVELOPMENT-WORKFLOWS.md ~/.free-pi/agent/AGENTS.md
```

| `--dry-run` 결과 | 뜻 | 조치 |
|---|---|---|
| `정상 9` | 모두 원본과 동일 | 문제는 설치가 아니라 지침·런타임 쪽 |
| `갱신 N` | 설치본이 낡음 | `bash scripts/install.sh` |
| `교체 N` | 심볼릭 링크가 남아 있음 | `bash scripts/install.sh` (자동 교체) |
| `건너뜀 N` | 런타임 없음 또는 원본 자신 | 아래 해당 항목 |

## 2. 증상별

### 스킬이 목록에 아예 안 보인다
런타임이 스킬 디렉터리를 스캔하는데 그 안에 `second-brain`이 없거나, 읽을 수 없는 상태다.

```bash
ls -l ~/.agents/skills/second-brain      # 있어야 함
ls -L ~/.agents/skills/second-brain/     # 내용이 보여야 함
```

- 없으면: `bash scripts/install.sh`
- `SYMLINK`이고 대상이 사라졌으면(깨진 링크): `bash scripts/install.sh` — 복사본으로 교체된다
- 런타임을 새로 설치했다면 `install.sh`가 그 경로를 모를 수 있다 → 3절

### 파일을 열 수 없다는 오류 / 빈 스킬
깨진 심볼릭 링크의 전형이다. 원본을 옮긴 뒤 링크를 다시 만들지 않은 경우다.

```bash
find ~ -maxdepth 5 -xtype l 2>/dev/null | grep second-brain   # 깨진 링크만 출력
```

→ 원본에서 `bash scripts/install.sh`.

### 지침이 옛 경로를 가리킨다
원본을 옮기면 `install.sh`를 다시 실행할 때 `## Second Brain` 섹션 내부의 `SKILL.md` 경로를 새 위치로 자동 갱신한다(다른 규칙 섹션은 건드리지 않음). 수동으로 확인하려면 아래 명령을 쓴다.

```bash
grep -rn "second-brain" ~/.free-pi/agent/AGENTS.md ~/.agents/DEVELOPMENT-WORKFLOWS.md
```

- 경로를 손으로 고치거나, 규칙 블록을 지운 뒤 `bash scripts/install.sh`를 다시 돌린다.
- 규칙 블록은 `## Second Brain`으로 시작한다. 하나만 남긴다.

### 설치본을 고쳤는데 다음 설치에서 되돌아간다
정상 동작이다. 설치본은 **읽기 전용 사본**이다. 수정은 원본에서 하고 `install.sh`로 배포한다.

```bash
diff -r -x __pycache__ -x .git <원본>/second-brain ~/.agents/skills/second-brain
```

### `건너뜀`이 나온다
- **원본 자신**: 그 경로가 원본이면 아무것도 하지 않는다(정상).
- **런타임 없음**: 그 런타임용 디렉터리가 없다. 새 런타임이면 3절.
- **같은 이름의 파일이 있음**: 디렉터리가 아닌 파일이 자리를 잡고 있다. 확인 후 치운다.

### 새 에이전트 런타임을 추가하고 싶다
`scripts/install.sh`의 `RUNTIMES` 배열에 `이름|스킬 디렉터리|지침 파일(없으면 -)` 한 줄을 넣는다. 런타임 목록은 README의 "지원 런타임" 표와 맞춘다.

### 링크 방식으로 되돌리고 싶다
```bash
bash scripts/install.sh --symlink
```
복사본이 있는 상태에서 실행하면 링크로 바꾸지 않고 "실제 디렉터리가 있음 → 덮어쓰지 않음"으로 건너뛴다. 먼저 해당 `skills/second-brain` 디렉터리를 지운 뒤 실행한다.

### 기존 폴더에 파일이 섞여 있으면
`rsync --delete`는 원본에 없는 파일을 설치본에서 지운다. 설치본에만 두고 싶은 파일이 있으면 원본에 넣는다.

## 3. 런타임 경로 확인

| 런타임 | 스킬 디렉터리 | 지침 파일 |
|---|---|---|
| pi (free-pi) | `~/.agents/skills/` | `~/.free-pi/agent/AGENTS.md` |
| pi agent | `~/.pi/agent/skills/` | `~/.pi/agent/AGENTS.md` |
| Codex | `~/.codex/skills/` | `~/.codex/AGENTS.md` |
| Claude | `~/.claude/skills/` | `~/.claude/CLAUDE.md` |
| Gemini | `~/.gemini/skills/`, `~/.gemini/config/skills/` | `~/.gemini/GEMINI.md` |
| OpenCode | `~/.config/opencode/skills/` | `~/.config/opencode/AGENTS.md` |
| Hermes | `~/.hermes/skills/` | — |
| omo | `~/.omo/agent/skills/` | — |

새 런타임이 생기면 위 표에 추가하고 `install.sh`의 `RUNTIMES`도 같이 고친다.

## 4. 기록이 안 될 때

| 증상 | 확인 |
|---|---|
| `원장이 없습니다` (daily_rollup·build_ledger) | 볼트/원장이 아직 없다 → `bash scripts/scaffold_vault.sh ~/brain` |
| 볼트 구조가 없다 | `log_agent_run.py`는 원장 폴더를 새로 만들지만, 볼트 골격·템플릿은 `scaffold_vault.sh`가 만든다 |
| `--vault` 위치가 다름 | `--vault <볼트 경로>` 또는 환경변수 `SECOND_BRAIN_VAULT` 지정 (기본 `~/brain`) |
| Windows/macOS 실행 | Bash 3.2/Windows에서는 `install.py`, `scaffold_vault.py`, `dependency_scan.py`를 `python3` (Windows: `py`)로 직접 실행 |
| 모델명이 `(미기록)` | `$PI_MODEL` / `$PI_PROVIDER`가 비어 있다. `--model` / `--provider`로 넘긴다 |
| 대장(xlsx)만 갱신됨 | 일일 요약은 별도다 → `python3 scripts/daily_rollup.py` |
| 같은 세션이 두 번 | 원장은 append-only다. CSV에서 중복 행을 지우고 `--build`로 대장을 재생성한다 |

## 5. 최종 확인

```bash
bash scripts/install.sh --dry-run | tail -12   # 정상 9
for d in ~/.agents/skills ~/.pi/agent/skills ~/.codex/skills ~/.claude/skills ~/.gemini/skills ~/.gemini/config/skills ~/.config/opencode/skills ~/.hermes/skills ~/.omo/agent/skills; do
  head -1 "$d/second-brain/SKILL.md" >/dev/null 2>&1 && echo "OK   $d" || echo "FAIL $d"
done
```

전부 `OK`이고 `--dry-run`이 `정상 9`면 설치 문제는 없다. 그 다음은 각 런타임의 지침 파일이 실제로 로드되는지 확인한다.
