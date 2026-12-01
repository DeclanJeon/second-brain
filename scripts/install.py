#!/usr/bin/env python3
"""Second Brain 크로스플랫폼 설치기 (Windows·macOS·Linux).

사용:
  python3 scripts/install.py               # 복사 설치 + 상시발동 규칙
  python3 scripts/install.py --refresh-rules # 기존 ## Second Brain 규칙을 v2.0으로 갱신
  python3 scripts/install.py --dry-run     # 바뀔 것만 확인
  python3 scripts/install.py --skills-only # 스킬 설치만 (지침 규칙 등록 안 함)
  python3 scripts/install.py --symlink     # 심볼릭 링크 방식이 필요할 때
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, detect_os, posix_rel  # noqa: E402

EXCLUDED_NAMES = {"__pycache__", ".git", ".pytest_cache"}

RULE_TEMPLATE = """## Second Brain

Every task or session: apply the `second-brain` skill. Read
`{skill_md}`.
Before starting, recall prior decisions, lessons, and project context via
`scripts/brain_recall.py --brief --query "<topic>"`. During/after work, capture
reusable knowledge via `scripts/capture_note.py` and log the session via
`scripts/log_agent_run.py ... --build` to `~/brain/06_Agents`. Use its numbered
folder taxonomy for any file or folder decision. Model and provider come from
environment variables (`$PI_MODEL` / `$AGENT_MODEL`), never from memory.
"""


def _iter_tree(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for cur, dirs, filenames in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_NAMES)
        cur_p = Path(cur)
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            full = cur_p / fn
            files[posix_rel(full, root)] = full
    return files


def same_as_src(src: Path, dst: Path) -> bool:
    if not dst.is_dir():
        return False
    src_files = _iter_tree(src)
    dst_files = _iter_tree(dst)
    if set(src_files.keys()) != set(dst_files.keys()):
        return False
    for rel, s_path in src_files.items():
        d_path = dst_files[rel]
        try:
            if s_path.read_bytes() != d_path.read_bytes():
                return False
        except OSError:
            return False
    return True


def sync_copy(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    src_files = _iter_tree(src)
    # 대상에만 있는 파일/폴더 정리
    for cur, dirs, filenames in os.walk(dst, topdown=False):
        cur_p = Path(cur)
        for fn in filenames:
            full = cur_p / fn
            rel = posix_rel(full, dst)
            if fn.endswith(".pyc") or rel not in src_files:
                full.unlink(missing_ok=True)
        for d in dirs:
            d_path = cur_p / d
            if d in EXCLUDED_NAMES:
                shutil.rmtree(d_path, ignore_errors=True)
            else:
                try:
                    if not any(d_path.iterdir()):
                        d_path.rmdir()
                except OSError:
                    pass
    # 소스 복사
    for rel, s_path in src_files.items():
        d_path = dst / rel
        d_path.parent.mkdir(parents=True, exist_ok=True)
        if not d_path.exists() or s_path.read_bytes() != d_path.read_bytes():
            shutil.copy2(s_path, d_path)


def build_runtimes(home: Path) -> list[tuple[str, Path, Path | None]]:
    runtimes: list[tuple[str, Path, Path | None]] = [
        ("pi (free-pi)", home / ".agents" / "skills", home / ".free-pi" / "agent" / "AGENTS.md"),
        ("pi agent", home / ".pi" / "agent" / "skills", home / ".pi" / "agent" / "AGENTS.md"),
        ("codex", home / ".codex" / "skills", home / ".codex" / "AGENTS.md"),
        ("claude", home / ".claude" / "skills", home / ".claude" / "CLAUDE.md"),
        ("gemini", home / ".gemini" / "skills", home / ".gemini" / "GEMINI.md"),
        ("gemini (config)", home / ".gemini" / "config" / "skills", None),
        ("opencode", home / ".config" / "opencode" / "skills", home / ".config" / "opencode" / "AGENTS.md"),
        ("hermes", home / ".hermes" / "skills", None),
        ("omo", home / ".omo" / "agent" / "skills", None),
    ]
    if detect_os() == "windows":
        appdata = (os.environ.get("APPDATA") or "").strip()
        if appdata:
            win_oc = Path(appdata) / "opencode" / "skills"
            if win_oc.is_dir():
                runtimes.append(("opencode (win)", win_oc, Path(appdata) / "opencode" / "AGENTS.md"))
    return runtimes


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser(description="Second Brain 스킬 크로스플랫폼 설치")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--skills-only", "--links-only", action="store_true", dest="skills_only")
    p.add_argument("--symlink", action="store_true")
    p.add_argument("--refresh-rules", action="store_true", help="기존 ## Second Brain 섹션을 v2.0 규칙으로 갱신")
    p.add_argument("--home", default="", help="대상 홈 디렉터리 재정의 (테스트용)")
    a = p.parse_args()

    src = Path(__file__).resolve().parent.parent
    if not (src / "SKILL.md").is_file():
        print(f"중단: 스킬 원본을 찾을 수 없음 ({src})", file=sys.stderr)
        return 1

    home = Path(a.home).expanduser().resolve() if a.home else Path.home().resolve()
    copy_mode = not a.symlink
    runtimes = build_runtimes(home)

    created = fixed = updated = okc = skipped = rule = failed = 0
    seen_instr: set[Path] = set()
    skill_md_str = str(src / "SKILL.md")
    rule_block = RULE_TEMPLATE.format(skill_md=skill_md_str)

    print(f"원본: {src}\n")

    for name, skillsdir, instr in runtimes:
        prefix = f"{name:<16}"
        if not skillsdir.is_dir():
            print(f"{prefix}런타임 없음 → 건너뜀")
            skipped += 1
            continue

        link = skillsdir / "second-brain"
        if copy_mode:
            try:
                if link.is_symlink():
                    print(f"{prefix}심볼릭 링크 → 실제 복사본으로 교체")
                    if a.dry_run:
                        print(f"  [dry] remove symlink & sync_copy {link}")
                    else:
                        link.unlink()
                        sync_copy(src, link)
                    fixed += 1
                elif link.is_dir() and link.resolve() == src.resolve():
                    print(f"{prefix}설치 위치가 원본 자신 → 건너뜀")
                    skipped += 1
                elif link.is_dir():
                    if same_as_src(src, link):
                        print(f"{prefix}설치 정상(원본과 동일)")
                        okc += 1
                    else:
                        print(f"{prefix}설치본 갱신")
                        if a.dry_run:
                            print(f"  [dry] sync_copy {link}")
                        else:
                            sync_copy(src, link)
                        updated += 1
                elif link.exists():
                    print(f"{prefix}같은 이름의 파일이 있음 → 덮어쓰지 않음 ({link})", file=sys.stderr)
                    skipped += 1
                else:
                    if a.dry_run:
                        print(f"{prefix}  [dry] sync_copy {link}")
                    else:
                        sync_copy(src, link)
                        print(f"{prefix}설치(복사)")
                    created += 1
            except OSError as exc:
                print(f"{prefix}실패: {exc}", file=sys.stderr)
                failed += 1
        else:
            try:
                if link.is_symlink():
                    cur = link.resolve()
                    if cur == src.resolve():
                        print(f"{prefix}링크 정상")
                        okc += 1
                    else:
                        print(f"{prefix}링크 대상 수정: {cur} → {src}")
                        if not a.dry_run:
                            link.unlink()
                            os.symlink(src, link)
                        fixed += 1
                elif link.exists():
                    print(f"{prefix}기존 파일/폴더 있음 → 덮어쓰지 않음 ({link})", file=sys.stderr)
                    skipped += 1
                else:
                    if a.dry_run:
                        print(f"{prefix}  [dry] symlink {link} -> {src}")
                    else:
                        os.symlink(src, link)
                        print(f"{prefix}링크 생성")
                    created += 1
            except OSError as exc:
                print(f"{prefix}링크 실패: {exc}", file=sys.stderr)
                failed += 1

        if not a.skills_only and instr is not None and instr.exists():
            real = instr.resolve()
            try:
                rel_real = str(real.relative_to(home))
            except ValueError:
                rel_real = str(real)

            if real in seen_instr:
                print(f"{'':16} 지침 공유 파일 → 이미 처리")
                continue
            seen_instr.add(real)

            text = real.read_text(encoding="utf-8")
            if "second-brain" in text:
                m_sec = re.search(r"(^## Second Brain\b.*?)(?=^## |\Z)", text, flags=re.M | re.S)
                if m_sec:
                    sec = m_sec.group(1)
                    if a.refresh_rules:
                        new_sec = rule_block.rstrip() + "\n"
                        if sec.rstrip() + "\n" != new_sec:
                            if a.dry_run:
                                print(f"{'':16} [dry] 규칙 v2.0 갱신 → {rel_real}")
                            else:
                                new_text = text[: m_sec.start(1)] + new_sec + text[m_sec.end(1) :]
                                real.write_text(new_text, encoding="utf-8")
                                print(f"{'':16} 규칙 v2.0 갱신 → {rel_real}")
                            updated += 1
                    else:
                        m_path = re.search(
                            r"((?:~/|/|~\\|[A-Za-z]:[\\/])[^\s`'\"]*[\\/]SKILL\.md)", sec
                        )
                        if m_path and m_path.group(1) != skill_md_str:
                            if a.dry_run:
                                print(f"{'':16} [dry] 규칙 경로 갱신 → {rel_real}")
                            else:
                                new_sec = sec[: m_path.start(1)] + skill_md_str + sec[m_path.end(1) :]
                                new_text = text[: m_sec.start(1)] + new_sec + text[m_sec.end(1) :]
                                real.write_text(new_text, encoding="utf-8")
                                print(f"{'':16} 규칙 경로 갱신 → {rel_real}")
                            updated += 1
            else:
                if a.dry_run:
                    print(f"{'':16} [dry] 규칙 추가 → {rel_real}")
                else:
                    sep = "\n\n" if text and not text.endswith("\n\n") else ("\n" if text and not text.endswith("\n") else "")
                    real.write_text(text + sep + rule_block, encoding="utf-8")
                    print(f"{'':16} 규칙 추가 → {rel_real}")
                rule += 1

    mode_str = "복사 설치" if copy_mode else "심볼릭 링크"
    dry_str = " (dry-run)" if a.dry_run else ""
    print()
    print("──────────────────────────────────────────")
    print(f"설치 {created} · 교체 {fixed} · 갱신 {updated} · 정상 {okc} · 건너뜀 {skipped} · 규칙 추가 {rule} ({mode_str}){dry_str}")

    if not a.dry_run:
        print("\n검증:")
        verify_fail = 0
        for _, skillsdir, _ in runtimes:
            t = skillsdir / "second-brain"
            if not (t / "SKILL.md").is_file():
                continue
            try:
                rel_sd = str(skillsdir.relative_to(home))
            except ValueError:
                rel_sd = str(skillsdir)
            status_label = "OK"
            if t.is_symlink():
                kind = "link"
            elif same_as_src(src, t):
                kind = "copy, 원본과 동일"
            else:
                kind = "copy, 원본과 다름"
                status_label = "FAIL"
                verify_fail += 1
            print(f"  {status_label:<4} {rel_sd:<28} {kind}")
        if verify_fail or failed:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
