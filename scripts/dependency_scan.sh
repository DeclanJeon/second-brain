#!/usr/bin/env bash
# 이동 전 의존성 검사 — 이 폴더를 옮기면 무엇이 깨지는지 실제 시스템에서 확인한다.
# 사용: bash scripts/dependency_scan.sh <대상경로>
# 출력: 각 검사 결과 + 마지막에 판정(PROTECTED / CAUTION / SAFE)
set -uo pipefail

TARGET="${1:-}"
if [ -z "$TARGET" ]; then echo "사용법: bash scripts/dependency_scan.sh <대상경로>" >&2; exit 2; fi
TARGET="$(readlink -f "${TARGET/#\~/$HOME}" 2>/dev/null || echo "$TARGET")"
[ -e "$TARGET" ] || { echo "없는 경로: $TARGET" >&2; exit 2; }

HITS=0
hit() { HITS=$((HITS+1)); printf '  %s\n' "$1"; }

echo "대상: $TARGET"
echo

# 1) XDG 표준 폴더 — 타깃이 "그 폴더 자체"와 같은가?
#    ~/Documents/하위폴더는 옮겨도 XDG 설정은 깨지지 않는다(정확히 일치할 때만 보호).
echo "[1] XDG 표준 폴더"
XDG_HIT=0
XDG_PARENT=""
for k in DESKTOP DOWNLOAD TEMPLATES PUBLICSHARE DOCUMENTS MUSIC PICTURES VIDEOS; do
  d=$(xdg-user-dir "$k" 2>/dev/null) || continue
  [ -n "$d" ] || continue
  if [ "${TARGET%/}" = "${d%/}" ]; then hit "XDG_${k} = $d (경로 자체가 표준 폴더)"; XDG_HIT=1; fi
  case "$TARGET" in "$d"/*) XDG_PARENT="$d" ;; esac
done
if [ "$XDG_HIT" -eq 0 ]; then
  if [ -n "$XDG_PARENT" ]; then
    echo "  해당 없음 (상위 $XDG_PARENT 안이지만 하위 폴더 이동은 XDG 설정과 무관)"
  else
    echo "  해당 없음"
  fi
fi

# 2) 실행 중 프로세스의 작업 디렉터리 / 열린 파일
echo "[2] 실행 중 프로세스"
PROC_HIT=0
for p in /proc/[0-9]*; do
  c=$(readlink "$p/cwd" 2>/dev/null) || continue
  case "$c" in "$TARGET"|"$TARGET"/*) hit "cwd  $(basename "$p") $(tr '\0' ' ' < "$p/cmdline" 2>/dev/null | cut -c1-70)"; PROC_HIT=1 ;; esac
done
if [ "$PROC_HIT" -eq 0 ] && command -v lsof >/dev/null 2>&1; then
  n=$(lsof +D "$TARGET" 2>/dev/null | tail -n +2 | wc -l)
  [ "$n" -gt 0 ] && { hit "lsof: 열린 파일 $n개"; PROC_HIT=1; }
fi
[ "$PROC_HIT" -eq 0 ] && echo "  해당 없음"

# 3) systemd 사용자 유닛 (%h 확장 후 비교)
echo "[3] systemd user 유닛"
SVC_HIT=0
for f in "$HOME/.config/systemd/user/"*.service "$HOME/.config/systemd/user/"*.timer; do
  [ -e "$f" ] || continue
  n=$(basename "$f")
  while read -r p; do
    [ -z "$p" ] && continue
    p="${p#%h}"; p="${p#\$HOME}"; p="$HOME$p"
    case "$(readlink -f "$p" 2>/dev/null || echo "$p")" in
      "$TARGET"|"$TARGET"/*) hit "$n → $p ($(systemctl --user is-enabled "${n%.*}" 2>/dev/null))"; SVC_HIT=1 ;;
    esac
  done < <(grep -oE "(%h|\\\$HOME|$HOME)/[^ \"']*" "$f" 2>/dev/null)
done
[ "$SVC_HIT" -eq 0 ] && echo "  해당 없음"

# 4) 외부에서 이 경로를 가리키는 심볼릭 링크
echo "[4] 심볼릭 링크"
LINK_HIT=0
find "$HOME" -maxdepth 5 -type l 2>/dev/null | while read -r l; do
  t=$(readlink -f "$l" 2>/dev/null) || continue
  case "$t" in "$TARGET"|"$TARGET"/*) printf '  %s -> %s\n' "${l#"$HOME"/}" "${t#"$HOME"/}" ;; esac
done | head -20 | tee /tmp/.depscan_links$$
[ -s /tmp/.depscan_links$$ ] && LINK_HIT=1
rm -f /tmp/.depscan_links$$
[ "$LINK_HIT" -eq 0 ] && echo "  해당 없음"

# 5) 앱 설정 파일의 경로 참조 (최근 수정된 설정만, 로그·세션 제외)
echo "[5] 앱·도구 설정 참조 (최근 90일)"
CFG_HIT=0
find "$HOME/.config" "$HOME/.local/share/applications" \
     -type f \( -name '*.json' -o -name '*.toml' -o -name '*.yaml' -o -name '*.yml' \
     -o -name '*.conf' -o -name '*.cfg' -o -name '*.ini' -o -name '*.env' -o -name '*.desktop' \) \
     -mtime -90 -size -1M 2>/dev/null \
  | grep -vE "node_modules|/logs?/|/sessions?/|session-snapshots|/Cache/|/brain/" \
  | while read -r f; do
      grep -qF "$TARGET" "$f" 2>/dev/null && printf '  %s\n' "${f#"$HOME"/}"
    done | head -15 | tee /tmp/.depscan_cfg$$
[ -s /tmp/.depscan_cfg$$ ] && CFG_HIT=1
rm -f /tmp/.depscan_cfg$$

echo
if [ "${2:-}" = "--wine" ] || [ "${WINE_CHECK:-0}" = "1" ]; then
  echo "[6] Wine 프리픽스 매핑"
  found=0
  for p in "$HOME"/.local/share/*/prefix*/drive_c/users/* "$HOME"/.wine/drive_c/users/*; do
    [ -d "$p" ] || continue
    for e in "$p"/*; do
      [ -L "$e" ] || continue
      t=$(readlink -f "$e" 2>/dev/null) || continue
      case "$t" in "$TARGET"|"$TARGET"/*) printf '  %s -> %s\n' "$e" "$t"; found=1 ;; esac
    done
  done
  [ "$found" -eq 0 ] && echo "  해당 없음"
  echo
fi

echo "──────────────────────────────────────────"
if [ "$XDG_HIT" -eq 1 ] && [ "${TARGET%/}" = "$HOME" ]; then
  echo "판정: PROTECTED — 홈 디렉터리 자체는 옮길 수 없습니다."
elif [ "$XDG_HIT" -eq 1 ] || [ "$PROC_HIT" -eq 1 ] || [ "$SVC_HIT" -eq 1 ]; then
  echo "판정: PROTECTED — 시스템/프로그램/실행 프로세스가 이 경로를 사용합니다. 옮기지 마세요."
elif [ "$LINK_HIT" -eq 1 ] || [ "$CFG_HIT" -eq 1 ]; then
  echo "판정: CAUTION — 심볼릭 링크나 앱 설정이 가리킵니다. 이동 후 링크·설정을 갱신해야 합니다."
else
  echo "판정: SAFE — 확인된 의존성 없음."
fi
