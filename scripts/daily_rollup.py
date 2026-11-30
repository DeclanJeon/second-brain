#!/usr/bin/env python3
"""하루치 에이전트 작업을 한 장으로 묶는다 (06_Agents/02_Daily/YYYY-MM-DD.md).

원장 CSV에서 생성한다. 사람이 쓴 "## 메모" 블록은 재생성해도 보존된다.
사용: python3 scripts/daily_rollup.py [--date 2026-12-01] [--vault ~/brain]
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

STATUS_ORDER = {"완료": 0, "부분": 1, "진행": 2, "중단": 3, "실패": 4}


def to_int(v: str) -> int:
    try:
        return int(float(str(v).strip() or 0))
    except ValueError:
        return 0


def split_cell(v: str) -> list[str]:
    return [x.strip() for x in (v or "").split(";") if x.strip()]


def keep_memo(path: Path) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^## 메모\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return ""
    body = m.group(1).strip()
    return "" if body in ("", "- ") or body == "-" else body


def render(date: str, rows: list[dict], memo: str) -> str:
    total = sum(to_int(r.get("minutes", "")) for r in rows)
    agents = Counter(r.get("agent", "").strip() for r in rows if r.get("agent", "").strip())
    models = Counter(
        r.get("model", "").strip() + (f" ({r['provider'].strip()})" if (r.get("provider") or "").strip() else "")
        for r in rows if r.get("model", "").strip()
    )
    statuses = Counter(r.get("status", "").strip() for r in rows if r.get("status", "").strip())

    out = [
        "---",
        "type: agent-daily",
        f"date: {date}",
        f"sessions: {len(rows)}",
        f"minutes: {total}",
        "tags: [agent-log, daily]",
        "---",
        "",
        f"# {date} 에이전트 작업일지",
        "",
        f"**{len(rows)}건 · {total // 60}시간 {total % 60}분** · "
        + " · ".join(f"{a} {c}건" for a, c in agents.most_common()),
        "",
        "| 모델 | 세션 |",
        "|---|---|",
    ]
    for m, c in models.most_common():
        out.append(f"| {m} | {c} |")
    out.append("")
    if statuses:
        out.append("상태: " + " · ".join(f"{s} {c}" for s, c in
                                        sorted(statuses.items(), key=lambda x: STATUS_ORDER.get(x[0], 9))))
        out.append("")

    out += ["## 타임라인", "", "| 시간 | 소요 | 에이전트 | 모델 | 요구사항 | 상태 |", "|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: r.get("start", "") or "99:99"):
        span = f"{r.get('start') or '?'}–{r.get('end') or '?'}"
        req = r.get("requirement", "") or "(미기록)"
        note = r.get("note", "")
        if note:
            stem = Path(note).stem
            req = f"[[{stem}|{req}]]"
        status = r.get("status", "")
        mark = {"완료": "✅", "부분": "🟡", "진행": "▶", "중단": "⏸", "실패": "❌"}.get(status, "")
        out.append(f"| {span} | {to_int(r.get('minutes', ''))}분 | {r.get('agent', '')} | "
                   f"{r.get('model', '')} | {req} | {mark} {status} |")

    outputs = []
    for r in rows:
        for o in split_cell(r.get("output", "")):
            if o not in outputs:
                outputs.append(o)
    out += ["", "## 산출물", ""]
    out += [f"- `{o}`" for o in outputs] or ["- "]

    out += ["", "## 처리 내용", ""]
    for r in rows:
        tasks = split_cell(r.get("tasks", ""))
        if not tasks:
            continue
        out.append(f"**{r.get('requirement', '(미기록)')}**")
        out += [f"- {t}" for t in tasks]
        out.append("")

    out += ["## 메모", "", memo if memo else "- ", ""]
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    p.add_argument("--vault", default=str(Path.home() / "brain"))
    a = p.parse_args()

    vault = Path(a.vault).expanduser()
    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    if not csv_path.exists():
        raise SystemExit(f"원장이 없습니다: {csv_path}")

    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if (r.get("date") or "").strip() == a.date and (r.get("id") or "").strip()]

    out = vault / "06_Agents" / "02_Daily" / f"{a.date}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(a.date, rows, keep_memo(out)), encoding="utf-8")
    print(f"일일 요약: {out} ({len(rows)}건)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
