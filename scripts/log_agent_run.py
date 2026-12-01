#!/usr/bin/env python3
"""에이전트 작업 1건을 원장(CSV)에 기록하고 Obsidian 세션 노트를 만든다.

예)
  python3 scripts/log_agent_run.py \
    --agent pi --model claude-sonnet-4.5 \
    --requirement "Documents 폴더 정리 제안" \
    --tasks "flucto 조사;의존성 점검;제안서 작성" \
    --output "artifacts/reports/documents-folder-proposal.html" \
    --status 완료 --tags 폴더정리,조사 \
    --start 03:06 --end 03:54 --build
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, default_vault, file_lock, slugify, yaml_scalar  # noqa: E402

COLUMNS = ["id", "date", "start", "end", "minutes", "agent", "provider", "model",
           "requirement", "tasks", "output", "status", "tags", "note"]

MODEL_ENV_KEYS = ("PI_MODEL", "AGENT_MODEL", "ANTHROPIC_MODEL", "OPENAI_MODEL", "GEMINI_MODEL", "MODEL")
PROVIDER_ENV_KEYS = ("PI_PROVIDER", "AGENT_PROVIDER", "PROVIDER")

NOTE_TEMPLATE = """---
type: agent-session
id: {id}
date: {date}
start: {start}
end: {end}
minutes: {minutes}
agent: {agent}
provider: {provider}
model: {model}
status: {status}
tags: [{tag_list}]{related_yaml}
---

# {requirement}

| 항목 | 값 |
|---|---|
| 날짜 | {date} {start}–{end} ({minutes}분) |
| 에이전트 | {agent_cell} |
| 제공자 | {provider_cell} |
| 모델 | {model_cell} |
| 상태 | {status_cell} |

## 요구사항
{requirement}

## 처리 내용
{tasks_md}

## 산출물
{output_md}
{extra_sections}
## 메모
{memo_body}
"""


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


def parse_hhmm(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    m = re.fullmatch(r"(\d{1,2}):?(\d{2})", value)
    if not m:
        raise SystemExit(f"시각 형식 오류: {value} (HH:MM)")
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise SystemExit(f"시각 범위 오류: {value} (00:00–23:59)")
    return f"{hh:02d}:{mm:02d}"


def resolve_env_value(cli_val: str, env_keys: tuple[str, ...]) -> str:
    val = (cli_val or "").strip()
    if val:
        return val
    for key in env_keys:
        env_val = (os.environ.get(key) or "").strip()
        if env_val:
            return env_val
    return "(미기록)"


def md_cell(value: str) -> str:
    return str(value).replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def split_items(value: str, sep_pattern: str = r"[;]") -> list[str]:
    return [x.strip() for x in re.split(sep_pattern, value or "") if x.strip()]


def format_wikilink(item: str) -> str:
    s = item.strip()
    if s.startswith("[[") and s.endswith("]]"):
        return s
    if s.endswith(".md"):
        s = Path(s).stem
    return f"[[{s}]]"


def build_extra_sections(decisions: list[str], lessons: list[str], next_steps: list[str], related: list[str]) -> str:
    blocks: list[str] = []
    if decisions:
        blocks.append("\n## 결정사항\n" + "\n".join(f"- {d}" for d in decisions))
    if lessons:
        blocks.append("\n## 교훈 / 주의사항\n" + "\n".join(f"- {l}" for l in lessons))
    if next_steps:
        blocks.append("\n## 다음 할 일\n" + "\n".join(f"- [ ] {n}" for n in next_steps))
    if related:
        blocks.append("\n## 관련 노트\n" + "\n".join(f"- {format_wikilink(r)}" for r in related))
    return ("\n".join(blocks) + "\n") if blocks else ""


def extract_memo(note_path: Path) -> str:
    if not note_path.exists():
        return "- "
    text = note_path.read_text(encoding="utf-8")
    m = re.search(r"^## 메모\s*\n(.*)\Z", text, re.M | re.S)
    if not m:
        return "- "
    body = m.group(1).strip("\n")
    return body if body.strip() else "- "


def minutes_between(start: str, end: str) -> int:
    if not start or not end:
        return 0
    t0 = datetime.strptime(start, "%H:%M")
    t1 = datetime.strptime(end, "%H:%M")
    delta = int((t1 - t0).total_seconds() // 60)
    return delta if delta >= 0 else delta + 24 * 60


def slug(text: str, limit: int = 40) -> str:
    s = re.sub(r"[^\w가-힣]+", "-", text.strip())[:limit].strip("-")
    return s or "session"


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser()
    p.add_argument("--agent", required=True)
    # 모델·제공자는 기억으로 쓰지 않는다. 실행 환경에서 읽고, 없으면 (미기록).
    p.add_argument("--model", default="",
                   help="기본값: $PI_MODEL/$AGENT_MODEL 등")
    p.add_argument("--provider", default="",
                   help="기본값: $PI_PROVIDER/$AGENT_PROVIDER 등")
    p.add_argument("--requirement", required=True)
    p.add_argument("--tasks", default="")
    p.add_argument("--output", default="")
    p.add_argument("--status", default="완료", choices=["완료", "부분", "중단", "실패", "진행"])
    p.add_argument("--tags", default="")
    p.add_argument("--start", default="")
    p.add_argument("--end", default="")
    p.add_argument("--date", default="")
    p.add_argument("--decisions", default="", help="핵심 결정사항 (; 구분)")
    p.add_argument("--lessons", default="", help="교훈/실패 원인/주의사항 (; 구분)")
    p.add_argument("--next", default="", dest="next_steps", help="다음 세션 할 일 (; 구분)")
    p.add_argument("--related", default="", help="관련 볼트 노트 (,/ ; 구분)")
    p.add_argument("--update", default="", metavar="RUN_ID", help="기존 실행 ID 행·노트 갱신")
    p.add_argument("--vault", default=str(default_vault()))
    p.add_argument("--build", action="store_true", help="기록 후 대장(xlsx) 재생성")
    a = p.parse_args()

    vault = Path(a.vault).expanduser()
    ledger_dir = vault / "06_Agents" / "00_Ledger"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    csv_path = ledger_dir / "agent-worklog.csv"

    started = parse_hhmm(a.start)
    ended = parse_hhmm(a.end)
    minutes = minutes_between(started, ended)

    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    tasks = [t.strip() for t in a.tasks.split(";") if t.strip()]
    outputs = [o.strip() for o in a.output.split(";") if o.strip()]
    decisions = split_items(a.decisions, r";")
    lessons = split_items(a.lessons, r";")
    next_steps = split_items(a.next_steps, r";")
    related = split_items(a.related, r"[,;]")
    model = resolve_env_value(a.model, MODEL_ENV_KEYS)
    provider = resolve_env_value(a.provider, PROVIDER_ENV_KEYS)
    tag_items = ["agent-log"] + [yaml_scalar(t) for t in tags]
    related_yaml = ""
    if related:
        rel_items = ", ".join(yaml_scalar(format_wikilink(r)) for r in related)
        related_yaml = f"\nrelated: [{rel_items}]"
    extra_sections = build_extra_sections(decisions, lessons, next_steps, related)

    with file_lock(ledger_dir / ".agent-worklog.lock"):
        if not csv_path.exists():
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                csv.writer(fh).writerow(COLUMNS)

        with csv_path.open(encoding="utf-8-sig", newline="") as fh:
            existing = [r for r in csv.DictReader(fh) if (r.get("id") or "").strip()]

        if a.update:
            target_idx = next((idx for idx, r in enumerate(existing) if r.get("id") == a.update), None)
            if target_idx is None:
                raise SystemExit(f"갱신할 실행 ID를 찾을 수 없습니다: {a.update}")
            old_row = existing[target_idx]
            run_id = a.update
            date = validate_date(a.date) if a.date else (old_row.get("date") or validate_date(""))
            note_rel = (old_row.get("note") or "").strip().replace("\\", "/") or (
                f"06_Agents/01_Sessions/{date}/{run_id}-{slugify(a.requirement)}.md"
            )
            note_path = vault / note_rel
            memo_body = extract_memo(note_path)
        else:
            date = validate_date(a.date)
            prefix = date.replace("-", "")
            seqs: list[int] = []
            for r in existing:
                rid = (r.get("id") or "").strip()
                m_id = re.fullmatch(rf"{prefix}-(\d+)", rid)
                if m_id:
                    seqs.append(int(m_id.group(1)))
            seq = max(seqs, default=0) + 1
            run_id = f"{prefix}-{seq:02d}"
            base_rel = f"06_Agents/01_Sessions/{date}/{run_id}-{slugify(a.requirement)}"
            note_rel = f"{base_rel}.md"
            suffix = 2
            while (vault / note_rel).exists():
                note_rel = f"{base_rel}-{suffix}.md"
                suffix += 1
            note_path = vault / note_rel
            memo_body = "- "

        note_path.parent.mkdir(parents=True, exist_ok=True)
        note_path.write_text(
            NOTE_TEMPLATE.format(
                id=yaml_scalar(run_id),
                date=yaml_scalar(date),
                start=yaml_scalar(started or "-"),
                end=yaml_scalar(ended or "-"),
                minutes=minutes,
                agent=yaml_scalar(a.agent),
                provider=yaml_scalar(provider),
                model=yaml_scalar(model),
                status=yaml_scalar(a.status),
                tag_list=", ".join(tag_items),
                related_yaml=related_yaml,
                agent_cell=md_cell(a.agent),
                provider_cell=md_cell(provider),
                model_cell=md_cell(model),
                status_cell=md_cell(a.status),
                requirement=a.requirement,
                tasks_md="\n".join(f"- {t}" for t in tasks) or "- ",
                output_md="\n".join(f"- `{o}`" for o in outputs) or "- ",
                extra_sections=extra_sections,
                memo_body=memo_body,
            ),
            encoding="utf-8",
        )

        row = {
            "id": run_id, "date": date, "start": started, "end": ended, "minutes": minutes,
            "agent": a.agent, "provider": provider, "model": model, "requirement": a.requirement,
            "tasks": "; ".join(tasks), "output": "; ".join(outputs),
            "status": a.status, "tags": ", ".join(tags), "note": note_rel,
        }
        if a.update:
            existing[target_idx] = row
            tmp_csv = csv_path.with_name(f".{csv_path.stem}.{os.getpid()}.tmp.csv")
            try:
                with tmp_csv.open("w", encoding="utf-8-sig", newline="") as fh:
                    writer = csv.DictWriter(fh, fieldnames=COLUMNS)
                    writer.writeheader()
                    writer.writerows(existing)
                os.replace(tmp_csv, csv_path)
            finally:
                if tmp_csv.exists():
                    tmp_csv.unlink(missing_ok=True)
        else:
            with csv_path.open("a", encoding="utf-8-sig", newline="") as fh:
                csv.DictWriter(fh, fieldnames=COLUMNS).writerow(row)

    print(f"기록: {run_id} · {a.agent} / {provider} / {model} · {minutes}분 · {a.status}")
    print(f"노트: {note_rel}")
    print(f"원장: {csv_path}")

    if a.build:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_ledger import build  # type: ignore
        print(f"대장: {build(vault)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
