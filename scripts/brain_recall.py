#!/usr/bin/env python3
"""Second Brain 에이전트 조회·컨텍스트 브리핑·인덱스 생성기.

사용:
  python3 scripts/brain_recall.py --brief --query "키워드"
  python3 scripts/brain_recall.py --scope lessons --limit 10
  python3 scripts/brain_recall.py --write-index
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, default_vault, posix_rel  # noqa: E402

SKIP_DIRS = {".obsidian", ".git", ".trash", "05_Meta", "__pycache__", ".pytest_cache"}


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)\Z", text, re.S)
    if not m:
        return {}, text
    raw_fm, body = m.group(1), m.group(2)
    meta: dict[str, object] = {}
    for line in raw_fm.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            items = [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()] if inner else []
            meta[k] = items
        else:
            meta[k] = v.strip('"').strip("'")
    return meta, body


def extract_sections(body: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    cur_name = "_intro"
    cur_lines: list[str] = []
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            sections[cur_name] = "\n".join(cur_lines).strip()
            cur_name = m.group(1)
            cur_lines = []
        else:
            cur_lines.append(line)
    sections[cur_name] = "\n".join(cur_lines).strip()
    return sections


def extract_title(body: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+?)\s*$", body, re.M)
    return m.group(1).strip() if m else fallback


def first_excerpt(text: str, max_len: int = 120) -> str:
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("|") or s in ("-", "- "):
            continue
        s = re.sub(r"^[-*]\s+", "", s)
        return s[:max_len] + ("…" if len(s) > max_len else "")
    return ""


def note_bucket(rel: str) -> str:
    top = rel.split("/", 1)[0]
    if top == "01_Projects":
        return "projects"
    if top == "02_Areas":
        return "areas"
    if top == "03_Resources":
        return "resources"
    if top == "00_Inbox":
        return "inbox"
    if top == "04_Journal":
        return "journal"
    if top.startswith("06_Agents/01_Sessions") or top == "06_Agents":
        return "sessions"
    if top == "99_Archive":
        return "archive"
    return "other"


def scan_notes(vault: Path, include_archive: bool = False) -> list[dict]:
    notes: list[dict] = []
    if not vault.is_dir():
        return notes
    for cur, dirs, files in os.walk(vault):
        cur_p = Path(cur)
        rel_cur = "" if cur_p == vault else posix_rel(cur_p, vault)
        pruned = []
        for d in sorted(dirs):
            if d in SKIP_DIRS:
                continue
            if not include_archive and rel_cur == "" and d == "99_Archive":
                continue
            pruned.append(d)
        dirs[:] = pruned
        for fn in sorted(files):
            if not fn.endswith(".md") or fn == "README.md":
                continue
            fp = cur_p / fn
            rel = posix_rel(fp, vault)
            if rel == "06_Agents/03_Reports/brain-index.md":
                continue
            try:
                text = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            meta, body = parse_frontmatter(text)
            sections = extract_sections(body)
            title = extract_title(body, fp.stem)
            tags = [str(t) for t in meta.get("tags", [])] if isinstance(meta.get("tags"), list) else []
            ntype = str(meta.get("type", "") or "")
            status = str(meta.get("status", "") or "")
            date_val = str(meta.get("date", "") or meta.get("created", "") or meta.get("started", "") or "")
            lesson_text = sections.get("교훈 / 주의사항", "") or sections.get("재발 방지 규칙", "")
            decision_text = sections.get("결정사항", "") or sections.get("결정", "")
            excerpt_src = (
                lesson_text
                or decision_text
                or sections.get("한 줄 요약", "")
                or sections.get("요구사항", "")
                or body
            )
            notes.append({
                "path": rel,
                "wikilink": f"[[{fp.stem}]]",
                "stem": fp.stem,
                "bucket": note_bucket(rel),
                "type": ntype,
                "status": status,
                "date": date_val,
                "title": title,
                "tags": tags,
                "has_lesson": bool(lesson_text.strip() or ntype == "lesson"),
                "has_decision": bool(decision_text.strip() or ntype == "decision"),
                "lesson_text": lesson_text,
                "decision_text": decision_text,
                "excerpt": first_excerpt(excerpt_src),
                "body": body,
            })
    return notes


def read_ledger_rows(vault: Path) -> list[dict]:
    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    if not csv_path.is_file():
        return []
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        return [r for r in csv.DictReader(fh) if (r.get("id") or "").strip()]


def match_scope(note: dict, scope: str) -> bool:
    if scope == "all":
        return True
    if scope == "knowledge":
        return note["bucket"] in ("inbox", "projects", "areas", "resources")
    if scope == "lessons":
        return note["has_lesson"] or note["status"] in ("실패", "중단", "부분")
    return note["bucket"] == scope


def score_note(note: dict, tokens: list[str]) -> int:
    if not tokens:
        return 1
    score = 0
    title_l = f"{note['title']} {note['stem']} {note['path']}".lower()
    tags_l = " ".join(note["tags"]).lower()
    hi_l = f"{note['decision_text']} {note['lesson_text']}".lower()
    body_l = note["body"].lower()
    for tok in tokens:
        if tok in title_l:
            score += 4
        if tok in tags_l:
            score += 4
        if tok in hi_l:
            score += 3
        if tok in body_l:
            score += 1
    return score


def query_notes(notes: list[dict], query: str, tag: str, scope: str, limit: int) -> list[dict]:
    tokens = [t.lower() for t in re.split(r"\s+", (query or "").strip()) if t]
    tag_l = (tag or "").strip().lower()
    scored: list[tuple[int, str, dict]] = []
    for n in notes:
        if not match_scope(n, scope):
            continue
        if tag_l and not any(tag_l == t.lower() for t in n["tags"]):
            continue
        sc = score_note(n, tokens)
        if tokens and sc == 0:
            continue
        scored.append((sc, n["date"] or "", n))
    scored.sort(key=lambda x: (x[0], x[1], x[2]["path"]), reverse=True)
    return [x[2] for x in scored[:limit]]


def build_brief(vault: Path, notes: list[dict], ledger_rows: list[dict], query: str, tag: str, limit: int) -> dict:
    active_projects = [
        n for n in notes
        if n["bucket"] == "projects" and n["status"].lower() not in ("done", "archived", "완료")
    ]
    if query or tag:
        active_projects = query_notes(active_projects, query, tag, "all", limit)
    else:
        active_projects = sorted(active_projects, key=lambda n: (n["date"], n["path"]), reverse=True)[:limit]

    knowledge_pool = [n for n in notes if n["bucket"] in ("areas", "resources", "inbox")]
    knowledge = query_notes(knowledge_pool, query, tag, "all", limit)

    lesson_notes = query_notes(notes, query, tag, "lessons", limit)
    tokens = [t.lower() for t in re.split(r"\s+", (query or "").strip()) if t]
    failed_runs = []
    for r in reversed(ledger_rows):
        if r.get("status") not in ("실패", "중단", "부분"):
            continue
        blob = f"{r.get('requirement', '')} {r.get('tasks', '')} {r.get('tags', '')}".lower()
        if tokens and not any(t in blob for t in tokens):
            continue
        failed_runs.append({
            "id": r.get("id", ""),
            "date": r.get("date", ""),
            "status": r.get("status", ""),
            "requirement": r.get("requirement", ""),
            "note": (r.get("note") or "").replace("\\", "/"),
        })
        if len(failed_runs) >= limit:
            break

    sessions = query_notes([n for n in notes if n["bucket"] == "sessions"], query, tag, "all", limit)
    return {
        "vault": str(vault),
        "query": query,
        "tag": tag,
        "active_projects": [_slim(n) for n in active_projects],
        "knowledge": [_slim(n) for n in knowledge],
        "lessons": [_slim(n) for n in lesson_notes],
        "failed_runs": failed_runs,
        "sessions": [_slim(n) for n in sessions],
    }


def _slim(n: dict) -> dict:
    return {
        "path": n["path"],
        "wikilink": n["wikilink"],
        "title": n["title"],
        "type": n["type"],
        "status": n["status"],
        "date": n["date"],
        "tags": n["tags"],
        "excerpt": n["excerpt"],
    }


def write_index(vault: Path, notes: list[dict], ledger_rows: list[dict]) -> Path:
    out = vault / "06_Agents" / "03_Reports" / "brain-index.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    counts = Counter(n["bucket"] for n in notes)
    tag_counts = Counter(t for n in notes for t in n["tags"] if t != "agent-log")
    projects = [n for n in notes if n["bucket"] == "projects"]
    knowledge = [n for n in notes if n["bucket"] in ("areas", "resources", "inbox")]
    lessons = [n for n in notes if n["has_lesson"] or n["has_decision"]]
    recent_sessions = sorted(ledger_rows, key=lambda r: (r.get("date", ""), r.get("start", ""), r.get("id", "")), reverse=True)[:10]

    lines = [
        "---",
        "type: brain-index",
        f"updated: {now}",
        f"notes: {len(notes)}",
        f"ledger_rows: {len(ledger_rows)}",
        "tags: [agent-log, brain-index]",
        "---",
        "",
        "# Second Brain 인덱스",
        "",
        f"갱신: {now} · 전체 노트 {len(notes)}개 · 원장 세션 {len(ledger_rows)}건",
        "",
        "| 영역 | 노트 수 |",
        "|---|---|",
        f"| `01_Projects` | {counts['projects']} |",
        f"| `02_Areas` | {counts['areas']} |",
        f"| `03_Resources` | {counts['resources']} |",
        f"| `00_Inbox` | {counts['inbox']} |",
        f"| `06_Agents/01_Sessions` | {counts['sessions']} |",
        "",
        "## 활성 프로젝트",
        "",
    ]
    lines += [f"- {n['wikilink']} (`{n['path']}`) — {n['excerpt'] or n['title']}" for n in projects[:15]] or ["- (없음)"]
    lines += ["", "## 주요 지식 노트 (Areas / Resources / Inbox)", ""]
    lines += [f"- {n['wikilink']} (`{n['path']}`) — {n['excerpt'] or n['title']}" for n in knowledge[:20]] or ["- (없음)"]
    lines += ["", "## 최근 결정 · 교훈", ""]
    lines += [f"- {n['wikilink']} (`{n['path']}`) — {n['excerpt'] or n['title']}" for n in lessons[:15]] or ["- (없음)"]
    lines += ["", "## 상위 태그", ""]
    lines += [f"- `{t}` ({c})" for t, c in tag_counts.most_common(15)] or ["- (없음)"]
    lines += ["", "## 최근 에이전트 세션 (10건)", ""]
    for r in recent_sessions:
        note_rel = (r.get("note") or "").replace("\\", "/")
        link = f"[[{Path(note_rel).stem}]]" if note_rel else r.get("id", "")
        lines.append(f"- `{r.get('date', '')}` {link} ({r.get('agent', '')}/{r.get('status', '')}) — {r.get('requirement', '')}")
    lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser(description="Second Brain 조회 및 컨텍스트 브리핑")
    p.add_argument("--query", default="", help="검색 키워드")
    p.add_argument("--tag", default="", help="태그 필터")
    p.add_argument("--scope", default="all",
                   choices=["all", "knowledge", "projects", "areas", "resources", "sessions", "lessons"])
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--brief", action="store_true", help="세션 시작용 컴팩트 컨텍스트 브리핑 출력")
    p.add_argument("--include-archive", action="store_true", help="99_Archive 포함")
    p.add_argument("--write-index", action="store_true", help="06_Agents/03_Reports/brain-index.md 생성/갱신")
    p.add_argument("--json", action="store_true", help="JSON 출력")
    p.add_argument("--vault", default=str(default_vault()))
    a = p.parse_args()

    vault = Path(a.vault).expanduser()
    notes = scan_notes(vault, include_archive=a.include_archive)
    ledger_rows = read_ledger_rows(vault)

    index_path: Path | None = None
    if a.write_index:
        index_path = write_index(vault, notes, ledger_rows)

    if a.brief:
        brief = build_brief(vault, notes, ledger_rows, a.query, a.tag, a.limit)
        if index_path is not None:
            brief["index"] = posix_rel(index_path, vault)
        if a.json:
            print(json.dumps(brief, ensure_ascii=False, indent=2))
            return 0
        print(f"=== Second Brain 브리핑 ({vault}) ===")
        if a.query or a.tag:
            print(f"조건: query={a.query!r} tag={a.tag!r}")
        for label, key in [
            ("활성 프로젝트", "active_projects"),
            ("관련 지식 노트", "knowledge"),
            ("과거 교훈 / 주의사항", "lessons"),
            ("관련/최근 세션", "sessions"),
        ]:
            items = brief[key]
            print(f"\n[{label}] ({len(items)}건)")
            for it in items:
                print(f"  - {it['wikilink']} ({it['path']}) — {it['excerpt'] or it['title']}")
        if brief["failed_runs"]:
            print(f"\n[실패·중단 원장 기록] ({len(brief['failed_runs'])}건)")
            for fr in brief["failed_runs"]:
                print(f"  - {fr['id']} ({fr['date']}, {fr['status']}) {fr['requirement']}")
        if index_path is not None:
            print(f"\n인덱스 갱신: {posix_rel(index_path, vault)}")
        return 0

    matched = query_notes(notes, a.query, a.tag, a.scope, a.limit)
    payload = {
        "vault": str(vault),
        "count": len(matched),
        "results": [_slim(n) for n in matched],
    }
    if index_path is not None:
        payload["index"] = posix_rel(index_path, vault)

    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"검색 결과: {len(matched)}건 (vault={vault}, scope={a.scope})")
    for n in matched:
        tag_str = f" [{', '.join(n['tags'])}]" if n["tags"] else ""
        print(f"  - {n['wikilink']} ({n['path']}){tag_str} — {n['excerpt'] or n['title']}")
    if index_path is not None:
        print(f"인덱스 갱신: {posix_rel(index_path, vault)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
