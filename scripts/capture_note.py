#!/usr/bin/env python3
"""Second Brain 지식 노트 캡처 도구 (에이전트가 작업 중 얻은 지식을 PARA 폴더에 저장).

사용:
  python3 scripts/capture_note.py --kind lesson --title "Windows 파일 락" --summary "..." --body "원인;해법"
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, default_vault, posix_rel, slugify, yaml_scalar  # noqa: E402

KINDS = ("inbox", "project", "area", "resource", "decision", "lesson")


def validate_date(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return datetime.now().strftime("%Y-%m-%d")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise SystemExit(f"날짜 형식 오류: {value} (YYYY-MM-DD)")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise SystemExit(f"유효하지 않은 날짜: {value} (YYYY-MM-DD)") from exc
    return value


def sanitize_subdir(subdir: str) -> str:
    s = (subdir or "").strip().replace("\\", "/")
    if not s:
        return ""
    parts = [p for p in s.split("/") if p]
    if any(p in (".", "..") for p in parts):
        raise SystemExit(f"허용되지 않는 경로 세그먼트: {subdir}")
    return "/".join(parts)


def resolve_target(vault: Path, kind: str, title: str, subdir: str, date: str) -> Path:
    slug = slugify(title, limit=50)
    sub = sanitize_subdir(subdir)
    if kind == "inbox":
        rel = Path("00_Inbox") / f"{date}-{slug}.md"
    elif kind == "project":
        folder = sub or slug
        rel = Path("01_Projects") / folder / f"{slug}.md"
    elif kind == "area":
        folder = sub or slug
        rel = Path("02_Areas") / folder / f"{slug}.md"
    elif kind == "resource":
        folder = sub or slug
        rel = Path("03_Resources") / folder / f"{slug}.md"
    elif kind == "decision":
        if sub:
            rel = Path("01_Projects") / sub / f"{date}-{slug}.md"
        else:
            rel = Path("02_Areas") / "decisions" / f"{date}-{slug}.md"
    elif kind == "lesson":
        if sub:
            rel = Path("01_Projects") / sub / f"{date}-{slug}.md"
        else:
            rel = Path("03_Resources") / "lessons" / f"{date}-{slug}.md"
    else:
        raise SystemExit(f"지원하지 않는 kind: {kind}")

    target = (vault / rel).resolve()
    vault_res = vault.resolve()
    try:
        rel_resolved = target.relative_to(vault_res)
    except ValueError as exc:
        raise SystemExit(f"볼트 외부 경로는 허용되지 않습니다: {target}") from exc

    # 디렉터리 깊이 <= 5 (파일명 제외 부모 디렉터리 depth)
    dir_depth = len(rel_resolved.parent.parts)
    if dir_depth > 5:
        raise SystemExit(f"폴더 깊이 제한 초과 ({dir_depth} > 5): {rel_resolved.parent.as_posix()}")
    return target


def extract_memo(note_path: Path) -> str:
    if not note_path.exists():
        return "- "
    text = note_path.read_text(encoding="utf-8")
    m = re.search(r"^## 메모\s*\n(.*)\Z", text, re.M | re.S)
    if not m:
        return "- "
    body = m.group(1).strip("\n")
    return body if body.strip() else "- "


def format_wikilink(item: str) -> str:
    s = item.strip()
    if s.startswith("[[") and s.endswith("]]"):
        return s
    if s.endswith(".md"):
        s = Path(s).stem
    return f"[[{s}]]"


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser(description="Second Brain 지식 노트 캡처")
    p.add_argument("--kind", required=True, choices=KINDS)
    p.add_argument("--title", required=True)
    p.add_argument("--summary", default="")
    p.add_argument("--body", default="", help="본문 항목 (; 구분)")
    p.add_argument("--judgment", default="", help="내 판단/결론")
    p.add_argument("--source", default="", help="출처 URL 또는 파일 경로")
    p.add_argument("--tags", default="", help="태그 (, 구분)")
    p.add_argument("--related", default="", help="관련 노트 (,/ ; 구분)")
    p.add_argument("--subdir", default="", help="하위 폴더 (예: 01_프로젝트명)")
    p.add_argument("--status", default="active")
    p.add_argument("--date", default="")
    p.add_argument("--update-if-exists", action="store_true", help="기존 노트가 있으면 덮어쓰되 ## 메모 보존")
    p.add_argument("--vault", default=str(default_vault()))
    a = p.parse_args()

    vault = Path(a.vault).expanduser().resolve()
    vault.mkdir(parents=True, exist_ok=True)
    date = validate_date(a.date)
    target = resolve_target(vault, a.kind, a.title, a.subdir, date)

    if target.exists() and not a.update_if_exists:
        stem = target.stem
        suffix = 2
        while target.exists():
            target = target.with_name(f"{stem}-{suffix}.md")
            suffix += 1

    memo_body = extract_memo(target) if (target.exists() and a.update_if_exists) else "- "

    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    if a.kind not in tags:
        tags.insert(0, a.kind)
    related = [x.strip() for x in re.split(r"[,;]", a.related) if x.strip()]
    body_items = [x.strip() for x in a.body.split(";") if x.strip()]

    fm_lines = [
        "---",
        f"type: {yaml_scalar(a.kind)}",
        f"date: {yaml_scalar(date)}",
        f"status: {yaml_scalar(a.status)}",
    ]
    if a.source.strip():
        fm_lines.append(f"source: {yaml_scalar(a.source.strip())}")
    fm_lines.append(f"tags: [{', '.join(yaml_scalar(t) for t in tags)}]")
    if related:
        fm_lines.append(f"related: [{', '.join(yaml_scalar(format_wikilink(r)) for r in related)}]")
    fm_lines.append("---")

    md = fm_lines + ["", f"# {a.title}", ""]
    if a.summary.strip():
        md += ["## 한 줄 요약", f"- {a.summary.strip()}", ""]
    if body_items:
        sec_title = "## 결정 / 내용" if a.kind == "decision" else ("## 교훈 / 주의사항" if a.kind == "lesson" else "## 내용")
        md += [sec_title] + [f"- {b}" for b in body_items] + [""]
    if a.judgment.strip():
        md += ["## 내 판단", f"- {a.judgment.strip()}", ""]
    if related:
        md += ["## 관련 노트"] + [f"- {format_wikilink(r)}" for r in related] + [""]
    md += ["## 메모", memo_body, ""]

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(md), encoding="utf-8")

    rel_str = posix_rel(target, vault)
    print(f"캡처: {rel_str}")
    print(f"링크: [[{target.stem}]]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
