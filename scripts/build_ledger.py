#!/usr/bin/env python3
"""에이전트 작업일지 대장 생성기.

CSV(원장, append-only) → XLSX(대시보드 + 상세 + 집계 + 차트).
CSV를 고친 뒤 이 스크립트를 다시 돌리면 대장이 갱신된다.
사용: python3 scripts/build_ledger.py [볼트경로]
"""
from __future__ import annotations

import csv
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _platform import configure_stdio, default_vault  # noqa: E402

try:
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo
except ModuleNotFoundError as exc:
    print("openpyxl이 필요합니다. 실행: pip install -r requirements.txt", file=sys.stderr)
    raise SystemExit(1) from exc

COLUMNS = [
    ("id", "ID", 14),
    ("date", "날짜", 12),
    ("start", "시작", 7),
    ("end", "종료", 7),
    ("minutes", "소요(분)", 9),
    ("agent", "에이전트", 16),
    ("provider", "제공자", 14),
    ("model", "모델", 24),
    ("requirement", "요구사항", 46),
    ("tasks", "처리 내용", 56),
    ("output", "산출물", 40),
    ("status", "상태", 9),
    ("tags", "태그", 18),
    ("note", "노트", 34),
]

INK = "1C1B19"
ACCENT = "1F6FEB"
HEAD_FILL = PatternFill("solid", fgColor="1E1E22")
HEAD_FONT = Font(color="FFFFFF", bold=True, size=10)
TITLE_FONT = Font(bold=True, size=15, color=INK)
SUB_FONT = Font(size=9, color="6B6862")
KPI_FONT = Font(bold=True, size=20, color=ACCENT)
KPI_LABEL = Font(size=9, color="6B6862")
THIN = Side(style="thin", color="E2DFD8")
BORDER = Border(bottom=THIN)


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [dict(r) for r in csv.DictReader(fh) if (r.get("id") or "").strip()]


def to_int(v: str) -> int:
    try:
        return int(float(str(v).strip() or 0))
    except ValueError:
        return 0


def style_header(ws, row: int, ncols: int, start_col: int = 1) -> None:
    for c in range(start_col, start_col + ncols):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[row].height = 22


def build(vault: Path) -> Path:
    ledger_dir = vault / "06_Agents" / "00_Ledger"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    rows = read_csv(ledger_dir / "agent-worklog.csv")
    out = ledger_dir / "agent-worklog.xlsx"

    wb = Workbook()

    # ------------------------------------------------------------------ 대시보드
    dash = wb.active
    dash.title = "Dashboard"
    dash.sheet_view.showGridLines = False
    dash["A1"] = "에이전트 작업일지"
    dash["A1"].font = TITLE_FONT
    dash["A2"] = f"갱신 {datetime.now():%Y-%m-%d %H:%M} · 총 {len(rows)}건"
    dash["A2"].font = SUB_FONT

    total_min = sum(to_int(r.get("minutes", "")) for r in rows)
    by_agent = Counter(r.get("agent", "").strip() or "(미기록)" for r in rows)
    mins_agent = defaultdict(int)
    for r in rows:
        mins_agent[r.get("agent", "").strip() or "(미기록)"] += to_int(r.get("minutes", ""))
    by_model = Counter(
        f"{r.get('model', '').strip() or '(미기록)'}"
        + (f" ({r['provider'].strip()})" if (r.get("provider") or "").strip() else "")
        for r in rows
    )
    by_status = Counter(r.get("status", "").strip() or "(미기록)" for r in rows)

    kpis = [
        ("총 세션", len(rows), "건"),
        ("총 작업시간", round(total_min / 60, 1), "시간"),
        ("사용한 에이전트", len(by_agent), "종"),
        ("사용한 모델", len(by_model), "종"),
    ]
    for i, (label, value, unit) in enumerate(kpis):
        col = 1 + i * 2
        dash.cell(row=4, column=col, value=value).font = KPI_FONT
        dash.cell(row=5, column=col, value=f"{label} ({unit})").font = KPI_LABEL

    # 에이전트별 표
    start = 8
    dash.cell(row=start - 1, column=1, value="에이전트별").font = Font(bold=True, size=11)
    for j, head in enumerate(["에이전트", "세션", "시간(h)", "비중"], start=1):
        dash.cell(row=start, column=j, value=head)
    style_header(dash, start, 4)
    for i, (agent, cnt) in enumerate(by_agent.most_common(), start=start + 1):
        dash.cell(row=i, column=1, value=agent)
        dash.cell(row=i, column=2, value=cnt)
        dash.cell(row=i, column=3, value=round(mins_agent[agent] / 60, 1))
        dash.cell(row=i, column=4, value=f"{cnt / len(rows) * 100:.0f}%" if rows else "0%")
    agent_last = start + max(len(by_agent), 1)

    # 모델별 표
    m0 = start
    for j, head in enumerate(["모델", "세션"], start=6):
        dash.cell(row=m0, column=j, value=head)
    style_header(dash, m0, 2, start_col=6)
    for i, (model, cnt) in enumerate(by_model.most_common(), start=m0 + 1):
        dash.cell(row=i, column=6, value=model)
        dash.cell(row=i, column=7, value=cnt)

    # 상태
    s0 = agent_last + 3
    dash.cell(row=s0 - 1, column=1, value="상태").font = Font(bold=True, size=11)
    for j, head in enumerate(["상태", "건수"], start=1):
        dash.cell(row=s0, column=j, value=head)
    style_header(dash, s0, 2)
    for i, (status, cnt) in enumerate(by_status.most_common(), start=s0 + 1):
        dash.cell(row=i, column=1, value=status)
        dash.cell(row=i, column=2, value=cnt)

    # 최근 10건
    r0 = s0 + len(by_status) + 3
    dash.cell(row=r0 - 1, column=1, value="최근 10건").font = Font(bold=True, size=11)
    heads = ["날짜", "시간", "에이전트", "모델", "요구사항", "상태"]
    for j, head in enumerate(heads, start=1):
        dash.cell(row=r0, column=j, value=head)
    style_header(dash, r0, len(heads))
    recent = sorted(
        rows,
        key=lambda r: (r.get("date", ""), r.get("start", ""), r.get("id", "")),
        reverse=True,
    )[:10]
    for i, r in enumerate(recent, start=r0 + 1):
        dash.cell(row=i, column=1, value=r.get("date", ""))
        dash.cell(row=i, column=2, value=f"{r.get('start', '')}–{r.get('end', '')}")
        dash.cell(row=i, column=3, value=r.get("agent", ""))
        dash.cell(row=i, column=4, value=r.get("model", ""))
        cell = dash.cell(row=i, column=5, value=r.get("requirement", ""))
        cell.alignment = Alignment(wrap_text=False)
        dash.cell(row=i, column=6, value=r.get("status", ""))
        for c in range(1, len(heads) + 1):
            dash.cell(row=i, column=c).border = BORDER

    for col, w in {"A": 18, "B": 8, "C": 12, "D": 26, "E": 60, "F": 34, "G": 9}.items():
        dash.column_dimensions[col].width = w

    # 차트: 에이전트별 세션 수
    if by_agent and len(by_agent) >= 1:
        chart = BarChart()
        chart.type = "bar"
        chart.title = "에이전트별 세션"
        chart.height = 6
        chart.width = 12
        data = Reference(dash, min_col=2, min_row=start, max_row=agent_last)
        cats = Reference(dash, min_col=1, min_row=start + 1, max_row=agent_last)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.legend = None
        dash.add_chart(chart, "I8")

    # ------------------------------------------------------------------ 상세
    det = wb.create_sheet("Ledger")
    det.sheet_view.showGridLines = False
    for j, (_, head, width) in enumerate(COLUMNS, start=1):
        det.cell(row=1, column=j, value=head)
        det.column_dimensions[get_column_letter(j)].width = width
    style_header(det, 1, len(COLUMNS))
    for i, r in enumerate(rows, start=2):
        for j, (key, _, _) in enumerate(COLUMNS, start=1):
            v = r.get(key, "")
            if key == "minutes":
                v = to_int(v)
            det.cell(row=i, column=j, value=v)
        det.row_dimensions[i].height = 30
        for j in range(1, len(COLUMNS) + 1):
            det.cell(row=i, column=j).alignment = Alignment(vertical="top", wrap_text=j in (9, 10, 11))
            det.cell(row=i, column=j).border = BORDER
    det.freeze_panes = "A2"
    if rows:
        tbl = Table(displayName="Ledger", ref=f"A1:{get_column_letter(len(COLUMNS))}{len(rows) + 1}")
        tbl.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
        det.add_table(tbl)
    det.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{max(len(rows) + 1, 2)}"
    det.cell(row=max(len(rows) + 3, 4), column=1,
             value="이 시트는 build_ledger.py가 CSV에서 생성합니다. 직접 고치지 말고 CSV를 고친 뒤 재생성하세요.").font = SUB_FONT

    # ------------------------------------------------------------------ 일자별
    daily = wb.create_sheet("Daily")
    daily.sheet_view.showGridLines = False
    agg: dict[str, dict] = {}
    for r in rows:
        d = r.get("date", "") or "(없음)"
        a = agg.setdefault(d, {"n": 0, "min": 0, "agents": set(), "models": set()})
        a["n"] += 1
        a["min"] += to_int(r.get("minutes", ""))
        if r.get("agent", "").strip():
            a["agents"].add(r["agent"].strip())
        if r.get("model", "").strip():
            a["models"].add(r["model"].strip())
    for j, head in enumerate(["날짜", "세션", "시간(h)", "에이전트", "모델"], start=1):
        daily.cell(row=1, column=j, value=head)
    style_header(daily, 1, 5)
    for i, d in enumerate(sorted(agg, reverse=True), start=2):
        a = agg[d]
        daily.cell(row=i, column=1, value=d)
        daily.cell(row=i, column=2, value=a["n"])
        daily.cell(row=i, column=3, value=round(a["min"] / 60, 1))
        daily.cell(row=i, column=4, value=", ".join(sorted(a["agents"])))
        daily.cell(row=i, column=5, value=", ".join(sorted(a["models"])))
    for col, w in {"A": 13, "B": 8, "C": 10, "D": 46, "E": 52}.items():
        daily.column_dimensions[col].width = w

    tmp_out = out.with_name(f".{out.stem}.{os.getpid()}.tmp.xlsx")
    try:
        wb.save(tmp_out)
        os.replace(tmp_out, out)
    finally:
        if tmp_out.exists():
            tmp_out.unlink(missing_ok=True)
    return out


def main() -> int:
    configure_stdio()
    vault = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else default_vault()
    out = build(vault)
    print(f"대장 생성: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
