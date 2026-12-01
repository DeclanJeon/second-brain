#!/usr/bin/env python3
"""Second Brain 볼트 및 에이전트 원장 무결성 감사 도구 (읽기 전용).

사용:
  python3 scripts/vault_audit.py [--vault ~/brain] [--max-depth 5] [--max-files 99] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, default_vault, posix_rel  # noqa: E402

EXPECTED_COLUMNS = [
    "id", "date", "start", "end", "minutes", "agent", "provider", "model",
    "requirement", "tasks", "output", "status", "tags", "note",
]
SKIP_DIRS = {".obsidian", ".git", ".trash", "__pycache__", ".pytest_cache"}


def is_valid_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def is_valid_hhmm(value: str) -> bool:
    if not value:
        return True
    m = re.fullmatch(r"(\d{2}):(\d{2})", value)
    if not m:
        return False
    return 0 <= int(m.group(1)) <= 23 and 0 <= int(m.group(2)) <= 59


def audit_vault(vault: Path, max_depth: int = 5, max_files: int = 99) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    row_count = 0

    if not vault.exists() or not vault.is_dir():
        errors.append(f"볼트 디렉터리가 없습니다: {vault}")
        return {"vault": str(vault), "rows": 0, "errors": errors, "warnings": warnings, "ok": False}

    # 1) 폴더 깊이 및 폴더당 파일 수 점검
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel = Path(root).relative_to(vault)
        depth = 0 if str(rel) == "." else len(rel.parts)
        if depth > max_depth:
            warnings.append(f"폴더 깊이 초과 ({depth} > {max_depth}): {rel}")
        visible_files = [f for f in files if not f.startswith(".")]
        if len(visible_files) > max_files:
            loc = "." if str(rel) == "." else str(rel)
            warnings.append(f"폴더 내 파일 수 초과 ({len(visible_files)} > {max_files}): {loc}")

    # 2) 원장 CSV 점검
    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    if not csv_path.exists():
        errors.append(f"원장 CSV가 없습니다: {csv_path}")
        return {"vault": str(vault), "rows": 0, "errors": errors, "warnings": warnings, "ok": False}

    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        raw_rows = list(csv.reader(fh))

    if not raw_rows:
        errors.append("원장 CSV가 비어 있습니다(헤더 누락).")
        return {"vault": str(vault), "rows": 0, "errors": errors, "warnings": warnings, "ok": False}

    header = raw_rows[0]
    if header != EXPECTED_COLUMNS:
        errors.append(f"CSV 헤더 불일치: 기대={EXPECTED_COLUMNS}, 실제={header}")

    seen_ids: set[str] = set()
    referenced_notes: set[Path] = set()
    unrecorded_models = 0

    for line_no, raw in enumerate(raw_rows[1:], start=2):
        if not any(c.strip() for c in raw):
            continue
        if len(raw) != len(EXPECTED_COLUMNS):
            errors.append(f"CSV {line_no}행 열 개수 오류 ({len(raw)} != {len(EXPECTED_COLUMNS)})")
            continue
        row = dict(zip(EXPECTED_COLUMNS, raw))
        row_count += 1

        rid = row["id"].strip()
        if not rid:
            errors.append(f"CSV {line_no}행 id 누락")
        elif rid in seen_ids:
            errors.append(f"중복 id 발견: {rid} (행 {line_no})")
        else:
            seen_ids.add(rid)

        date_val = row["date"].strip()
        if not is_valid_date(date_val):
            errors.append(f"유효하지 않은 날짜: {date_val!r} (id={rid or line_no})")

        for col in ("start", "end"):
            t_val = row[col].strip()
            if t_val and not is_valid_hhmm(t_val):
                errors.append(f"유효하지 않은 {col} 시각: {t_val!r} (id={rid or line_no})")

        model_val = row["model"].strip()
        if not model_val or model_val == "(미기록)":
            unrecorded_models += 1

        note_rel = row["note"].strip().replace("\\", "/")
        if note_rel:
            note_path = (vault / note_rel).resolve()
            referenced_notes.add(note_path)
            if not note_path.exists():
                errors.append(f"세션 노트 누락: {note_rel} (id={rid})")

    if unrecorded_models:
        warnings.append(f"모델 미기록((미기록)) 세션 {unrecorded_models}건")

    # 3) 고아 세션 노트 점검
    sessions_dir = vault / "06_Agents" / "01_Sessions"
    if sessions_dir.exists():
        for md in sorted(sessions_dir.rglob("*.md")):
            if md.resolve() not in referenced_notes:
                warnings.append(f"원장에 없는 고아 세션 노트: {posix_rel(md, vault)}")

    return {
        "vault": str(vault),
        "rows": row_count,
        "errors": errors,
        "warnings": warnings,
        "ok": len(errors) == 0,
    }


def main() -> int:
    configure_stdio()
    p = argparse.ArgumentParser(description="Second Brain 볼트 무결성 감사")
    p.add_argument("--vault", default=str(default_vault()))
    p.add_argument("--max-depth", type=int, default=5)
    p.add_argument("--max-files", type=int, default=99)
    p.add_argument("--json", action="store_true", help="JSON 형식으로 출력")
    a = p.parse_args()

    result = audit_vault(Path(a.vault).expanduser(), max_depth=a.max_depth, max_files=a.max_files)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"볼트 감사: {result['vault']} (세션 {result['rows']}건)")
        print(f"오류 {len(result['errors'])}건 · 경고 {len(result['warnings'])}건")
        for err in result["errors"]:
            print(f"  [ERROR] {err}")
        for warn in result["warnings"]:
            print(f"  [WARN]  {warn}")
        if result["ok"] and not result["warnings"]:
            print("  정상 — 발견된 문제 없음")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
