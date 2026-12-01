#!/usr/bin/env python3
"""이동 전 의존성 검사 (크로스플랫폼: Windows·macOS·Linux).

사용:
  python3 scripts/dependency_scan.py <대상경로> [--wine] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, detect_os  # noqa: E402


def _is_under(candidate: Path, target: Path) -> bool:
    try:
        candidate.relative_to(target)
        return True
    except ValueError:
        return False


def scan_dependencies(target_raw: str, wine: bool = False) -> dict:
    os_name = detect_os()
    home = Path.home().resolve()
    target = Path(target_raw).expanduser().resolve()
    if not target.exists():
        raise SystemExit(f"없는 경로: {target}")

    xdg_hits: list[str] = []
    proc_hits: list[str] = []
    svc_hits: list[str] = []
    link_hits: list[str] = []
    cfg_hits: list[str] = []
    wine_hits: list[str] = []

    # 1) 표준 폴더 검사
    std_dirs: list[tuple[str, Path]] = []
    if os_name == "linux" and shutil.which("xdg-user-dir"):
        for k in ("DESKTOP", "DOWNLOAD", "TEMPLATES", "PUBLICSHARE", "DOCUMENTS", "MUSIC", "PICTURES", "VIDEOS"):
            r = subprocess.run(["xdg-user-dir", k], capture_output=True, text=True)
            val = (r.stdout or "").strip()
            if val:
                std_dirs.append((f"XDG_{k}", Path(val).resolve()))
    elif os_name == "macos":
        for k in ("Desktop", "Downloads", "Documents", "Pictures", "Movies", "Music", "Library", "Applications"):
            std_dirs.append((f"MAC_{k.upper()}", (home / k).resolve()))
    elif os_name == "windows":
        for k in ("Desktop", "Downloads", "Documents", "Pictures", "Videos", "Music", "AppData", "OneDrive"):
            std_dirs.append((f"WIN_{k.upper()}", (home / k).resolve()))

    for label, d in std_dirs:
        if target == d:
            xdg_hits.append(f"{label} = {d} (경로 자체가 표준 폴더)")

    # 2) 실행 중 프로세스
    if os_name == "linux":
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                cwd = (entry / "cwd").resolve()
                if _is_under(cwd, target):
                    cmd = (entry / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")[:70]
                    proc_hits.append(f"cwd  {entry.name} {cmd}")
            except OSError:
                continue
    if not proc_hits and os_name in ("linux", "macos") and shutil.which("lsof"):
        r = subprocess.run(["lsof", "+D", str(target)], capture_output=True, text=True)
        lines = [ln for ln in (r.stdout or "").splitlines()[1:] if ln.strip()]
        if lines:
            proc_hits.append(f"lsof: 열린 파일 {len(lines)}개")

    # 3) 서비스 / 자동실행
    if os_name == "linux":
        unit_dir = home / ".config" / "systemd" / "user"
        if unit_dir.is_dir():
            for f in list(unit_dir.glob("*.service")) + list(unit_dir.glob("*.timer")):
                try:
                    txt = f.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for m in re.finditer(rf"(%h|\$HOME|{re.escape(str(home))})/[^\s\"']+", txt):
                    raw_p = m.group(0)
                    if raw_p.startswith("%h/"):
                        p = home / raw_p[3:]
                    elif raw_p.startswith("$HOME/"):
                        p = home / raw_p[6:]
                    else:
                        p = Path(raw_p)
                    try:
                        rp = p.resolve()
                    except OSError:
                        rp = p
                    if _is_under(rp, target):
                        st = ""
                        if shutil.which("systemctl"):
                            sr = subprocess.run(["systemctl", "--user", "is-enabled", f.name], capture_output=True, text=True)
                            st = (sr.stdout or "").strip()
                        svc_hits.append(f"{f.name} → {raw_p} ({st})")
    elif os_name == "macos":
        la_dir = home / "Library" / "LaunchAgents"
        if la_dir.is_dir():
            for plist in la_dir.glob("*.plist"):
                try:
                    if str(target) in plist.read_text(encoding="utf-8", errors="ignore"):
                        svc_hits.append(f"LaunchAgent: {plist.name}")
                except OSError:
                    continue
    elif os_name == "windows":
        appdata = (os.environ.get("APPDATA") or "").strip()
        if appdata:
            startup = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
            if startup.is_dir():
                for item in startup.iterdir():
                    try:
                        if item.is_symlink() and _is_under(item.resolve(), target):
                            svc_hits.append(f"Startup: {item.name} → {item.resolve()}")
                    except OSError:
                        continue

    # 4) 심볼릭 링크 / 정션 (깊이 5, 최대 20건)
    is_junction = getattr(os.path, "isjunction", lambda _p: False)
    for cur, dirs, files in os.walk(home, followlinks=False):
        cur_p = Path(cur)
        try:
            depth = len(cur_p.relative_to(home).parts)
        except ValueError:
            depth = 0
        if depth >= 5:
            dirs[:] = []
        # 링크인 디렉터리는 하위로 내려가지 않음
        kept_dirs = []
        for d in dirs:
            dp = cur_p / d
            if dp.is_symlink() or is_junction(str(dp)):
                try:
                    dest = dp.resolve()
                    if _is_under(dest, target) and len(link_hits) < 20:
                        link_hits.append(f"{dp.relative_to(home)} -> {dest}")
                except OSError:
                    pass
            else:
                kept_dirs.append(d)
        dirs[:] = kept_dirs
        for fn in files:
            fp = cur_p / fn
            if fp.is_symlink() and len(link_hits) < 20:
                try:
                    dest = fp.resolve()
                    if _is_under(dest, target):
                        link_hits.append(f"{fp.relative_to(home)} -> {dest}")
                except OSError:
                    pass

    # 5) 최근 90일 앱·도구 설정 참조
    cfg_roots: list[Path] = [home / ".config"]
    if os_name == "linux":
        cfg_roots.append(home / ".local" / "share" / "applications")
    elif os_name == "macos":
        cfg_roots.extend([home / "Library" / "Preferences", home / "Library" / "Application Support"])
    elif os_name == "windows":
        for envk in ("APPDATA", "LOCALAPPDATA"):
            val = (os.environ.get(envk) or "").strip()
            if val:
                cfg_roots.append(Path(val))

    cutoff = time.time() - 90 * 86400
    exts = {".json", ".toml", ".yaml", ".yml", ".conf", ".cfg", ".ini", ".env", ".desktop", ".plist"}
    skip_re = re.compile(r"(node_modules|[/\\]logs?[/\\]|[/\\]sessions?[/\\]|session-snapshots|[/\\]Cache[/\\]|[/\\]brain[/\\])")
    target_str = str(target)
    for root in cfg_roots:
        if not root.is_dir():
            continue
        for cur, dirs, files in os.walk(root):
            cur_p = Path(cur)
            try:
                if len(cur_p.relative_to(root).parts) >= 3:
                    dirs[:] = []
            except ValueError:
                pass
            if skip_re.search(cur):
                dirs[:] = []
                continue
            for fn in files:
                if len(cfg_hits) >= 15:
                    break
                fp = cur_p / fn
                if fp.suffix.lower() not in exts or skip_re.search(str(fp)):
                    continue
                try:
                    st = fp.stat()
                    if st.st_mtime < cutoff or st.st_size > 1_000_000:
                        continue
                    if target_str in fp.read_text(encoding="utf-8", errors="ignore"):
                        cfg_hits.append(str(fp))
                except OSError:
                    continue

    # 6) Wine 프리픽스 (Linux 옵션)
    if wine and os_name == "linux":
        patterns = list((home / ".local" / "share").glob("*/prefix*/drive_c/users/*")) + list(
            (home / ".wine" / "drive_c" / "users").glob("*")
        )
        for p in patterns:
            if not p.is_dir():
                continue
            for entry in p.iterdir():
                if entry.is_symlink():
                    try:
                        dest = entry.resolve()
                        if _is_under(dest, target):
                            wine_hits.append(f"{entry} -> {dest}")
                    except OSError:
                        pass

    if target == home:
        verdict = "PROTECTED"
        reason = "홈 디렉터리 자체는 옮길 수 없습니다."
    elif xdg_hits or proc_hits or svc_hits or wine_hits:
        verdict = "PROTECTED"
        reason = "시스템/프로그램/실행 프로세스가 이 경로를 사용합니다. 옮기지 마세요."
    elif link_hits or cfg_hits:
        verdict = "CAUTION"
        reason = "심볼릭 링크나 앱 설정이 가리킵니다. 이동 후 링크·설정을 갱신해야 합니다."
    else:
        verdict = "SAFE"
        reason = "확인된 의존성 없음."

    return {
        "os": os_name,
        "target": str(target),
        "verdict": verdict,
        "reason": reason,
        "standard_dirs": xdg_hits,
        "processes": proc_hits,
        "services": svc_hits,
        "links": link_hits,
        "configs": cfg_hits,
        "wine": wine_hits,
    }


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser(description="이동 전 의존성 검사")
    p.add_argument("target", help="검사할 대상 경로")
    p.add_argument("--wine", action="store_true", help="Wine 프리픽스 매핑까지 검사(Linux)")
    p.add_argument("--json", action="store_true", help="JSON 형식으로 출력")
    a = p.parse_args()

    wine = a.wine or os.environ.get("WINE_CHECK") == "1"
    res = scan_dependencies(a.target, wine=wine)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    print(f"대상: {res['target']} ({res['os']})\n")
    sections = [
        ("[1] 표준 폴더", res["standard_dirs"]),
        ("[2] 실행 중 프로세스", res["processes"]),
        ("[3] 서비스 / 자동실행", res["services"]),
        ("[4] 심볼릭 링크 / 정션", res["links"]),
        ("[5] 앱·도구 설정 참조 (최근 90일)", res["configs"]),
    ]
    if wine:
        sections.append(("[6] Wine 프리픽스 매핑", res["wine"]))
    for title, items in sections:
        print(title)
        if items:
            for item in items:
                print(f"  {item}")
        else:
            print("  해당 없음")
    print("\n──────────────────────────────────────────")
    print(f"판정: {res['verdict']} — {res['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
