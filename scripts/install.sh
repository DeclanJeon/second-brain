#!/usr/bin/env bash
# 이 스킬을 시스템에 설치된 모든 에이전트 런타임에 설치한다 (멱등).
#
#   bash scripts/install.sh               # 스킬 복사 설치 + 상시발동 규칙 등록
#   bash scripts/install.sh --skills-only # 스킬 설치만 (지침 규칙 등록 안 함)
#   bash scripts/install.sh --symlink     # 심볼릭 링크 방식 (예전 동작)
#   bash scripts/install.sh --dry-run     # 바꿀 것만 보여주고 실행 안 함
#
# 원칙
# - 기본은 실제 복사 설치다. 런타임 쪽에는 독립 사본이 생기고, 원본을 고친 뒤
#   다시 돌리면 사본이 원본과 동일하게 갱신된다(rsync --delete).
# - 원본(이 스크립트가 있는 폴더)은 절대 건드리지 않는다.
# - 이미 같은 내용이면 아무것도 하지 않는다.
# - 복사본은 읽기 전용 사본으로 본다. 고칠 것은 원본에서 고치고 다시 설치한다.
set -uo pipefail

SELF="$(readlink -f "$0")"
SRC="$(cd "$(dirname "$SELF")/.." && pwd)"
[ -f "$SRC/SKILL.md" ] || { echo "중단: 스킬 원본을 찾을 수 없음 ($SRC)" >&2; exit 1; }

DRY=0
LINKS_ONLY=0
COPY=1
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --symlink) COPY=0 ;;
    --skills-only|--links-only) LINKS_ONLY=1 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "알 수 없는 옵션: $a" >&2; exit 2 ;;
  esac
done

run() { if [ "$DRY" -eq 1 ]; then echo "  [dry] $*"; else "$@"; fi; }

# 원본과 같은 내용인지 (캐시·git 메타는 무시)
same_as_src() { diff -r -x __pycache__ -x .git -x '*.pyc' "$SRC" "$1" >/dev/null 2>&1; }

# 원본 → 대상으로 복사 동기화 (대상에만 있는 파일은 제거)
sync_copy() {
  mkdir -p "$1"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a --delete --exclude=__pycache__ --exclude=.git --exclude='*.pyc' "$SRC/" "$1/"
  else
    find "$1" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
    tar -C "$SRC" --exclude=__pycache__ --exclude=.git --exclude='*.pyc' -cf - . | tar -C "$1" -xf -
  fi
}

CREATED=0; FIXED=0; UPDATED=0; OKC=0; SKIPPED=0; RULE=0
declare -A SEEN_INSTR=()

# name|skills 디렉터리|상시발동 규칙을 넣을 지침 파일(없으면 -)
RUNTIMES=(
  "pi (free-pi)|$HOME/.agents/skills|$HOME/.free-pi/agent/AGENTS.md"
  "pi agent|$HOME/.pi/agent/skills|$HOME/.pi/agent/AGENTS.md"
  "codex|$HOME/.codex/skills|$HOME/.codex/AGENTS.md"
  "claude|$HOME/.claude/skills|$HOME/.claude/CLAUDE.md"
  "gemini|$HOME/.gemini/skills|$HOME/.gemini/GEMINI.md"
  "gemini (config)|$HOME/.gemini/config/skills|-"
  "opencode|$HOME/.config/opencode/skills|$HOME/.config/opencode/AGENTS.md"
  "hermes|$HOME/.hermes/skills|-"
  "omo|$HOME/.omo/agent/skills|-"
)

echo "원본: $SRC"
echo

for row in "${RUNTIMES[@]}"; do
  IFS='|' read -r name skillsdir instr <<< "$row"
  printf '%-16s' "$name"

  # 런타임이 없으면 건너뛴다 (스킬 디렉터리가 없고 지침 파일도 없음)
  if [ ! -d "$skillsdir" ]; then
    if [ "$instr" != "-" ] && [ -e "$instr" ]; then
      echo "런타임 없음 → 건너뜀"
    else
      echo "런타임 없음 → 건너뜀"
    fi
    SKIPPED=$((SKIPPED+1))
    continue
  fi

  link="$skillsdir/second-brain"
  if [ "$COPY" -eq 1 ]; then
    if [ -L "$link" ]; then
      echo "심볼릭 링크 → 실제 복사본으로 교체"
      run rm -f "$link"; run sync_copy "$link"; FIXED=$((FIXED+1))
    elif [ -d "$link" ] && [ "$(readlink -f "$link" 2>/dev/null)" = "$SRC" ]; then
      echo "설치 위치가 원본 자신 → 건너뜀"; SKIPPED=$((SKIPPED+1))
    elif [ -d "$link" ]; then
      if same_as_src "$link"; then
        echo "설치 정상(원본과 동일)"; OKC=$((OKC+1))
      else
        echo "설치본 갱신"; run sync_copy "$link"; UPDATED=$((UPDATED+1))
      fi
    elif [ -e "$link" ]; then
      echo "같은 이름의 파일이 있음 → 덮어쓰지 않음 ($link)" >&2
      SKIPPED=$((SKIPPED+1))
    else
      run sync_copy "$link"; echo "설치(복사)"; CREATED=$((CREATED+1))
    fi
  elif [ -L "$link" ]; then
    cur="$(readlink "$link")"
    if [ "$cur" = "$SRC" ]; then
      echo "링크 정상"; OKC=$((OKC+1))
    else
      echo "링크 대상 수정: $cur → $SRC"
      run rm -f "$link"; run ln -s "$SRC" "$link"; FIXED=$((FIXED+1))
    fi
  elif [ -d "$link" ]; then
    echo "실제 디렉터리가 있음 → 덮어쓰지 않음 ($link)" >&2
    SKIPPED=$((SKIPPED+1))
  elif [ -e "$link" ]; then
    echo "다른 파일이 있음 → 덮어쓰지 않음 ($link)" >&2
    SKIPPED=$((SKIPPED+1))
  else
    run ln -s "$SRC" "$link" && echo "링크 생성"
    CREATED=$((CREATED+1))
  fi

  # 상시 발동 규칙 (같은 파일을 여러 런타임이 공유할 수 있으므로 실제 경로 기준 1회만)
  if [ "$LINKS_ONLY" -eq 0 ] && [ "$instr" != "-" ] && [ -e "$instr" ]; then
    real="$(readlink -f "$instr")"
    if [ -n "${SEEN_INSTR[$real]:-}" ]; then
      printf '%-16s 지침 공유 파일 → 이미 처리\n' ""
      continue
    fi
    SEEN_INSTR[$real]=1
    if grep -q "second-brain" "$real" 2>/dev/null; then
      ok_rule=1
    else
      if [ "$DRY" -eq 1 ]; then
        printf '%-16s [dry] 규칙 추가 → %s\n' "" "${real#"$HOME"/}"
      else
        sed "s|@@SKILL_MD@@|${SRC}/SKILL.md|" >> "$real" <<'RULE'

## Second Brain

Every task or session: apply the `second-brain` skill. Read
`@@SKILL_MD@@`.
Log the requirement at start and the result at the end to `~/brain/06_Agents`
(ledger CSV + session note via `scripts/log_agent_run.py ... --build`), and use its
numbered folder taxonomy for any file or folder decision. Model and provider come
from `$PI_MODEL` / `$PI_PROVIDER`, never from memory.
RULE
        printf '%-16s 규칙 추가 → %s\n' "" "${real#"$HOME"/}"
      fi
      RULE=$((RULE+1))
    fi
  fi
done

echo
echo "──────────────────────────────────────────"
echo "설치 $CREATED · 교체 $FIXED · 갱신 $UPDATED · 정상 $OKC · 건너뜀 $SKIPPED · 규칙 추가 $RULE ($([ "$COPY" -eq 1 ] && echo '복사 설치' || echo '심볼릭 링크'))$([ "$DRY" -eq 1 ] && echo ' (dry-run)')"

if [ "$DRY" -eq 0 ]; then
  echo
  echo "검증:"
  for row in "${RUNTIMES[@]}"; do
    IFS='|' read -r name skillsdir _ <<< "$row"
    t="$skillsdir/second-brain"
    [ -r "$t/SKILL.md" ] || continue
    if [ -L "$t" ]; then kind="link"
    elif same_as_src "$t"; then kind="copy, 원본과 동일"
    else kind="copy, 원본과 다름"; fi
    printf '  OK   %-28s %s\n' "${skillsdir#"$HOME"/}" "$kind"
  done
fi
