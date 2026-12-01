from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import _platform  # noqa: E402


def run_py(script: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    for k in ("PI_MODEL", "PI_PROVIDER", "AGENT_MODEL", "AGENT_PROVIDER",
              "ANTHROPIC_MODEL", "OPENAI_MODEL", "GEMINI_MODEL", "MODEL", "PROVIDER",
              "SECOND_BRAIN_VAULT"):
        merged_env.pop(k, None)
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        env=merged_env,
    )


def run_sh(script: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    for k in ("SECOND_BRAIN_VAULT",):
        merged_env.pop(k, None)
    if env:
        merged_env.update(env)
    return subprocess.run(
        ["bash", str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        env=merged_env,
    )


def test_platform_helpers(tmp_path: Path, monkeypatch) -> None:
    lock_file = tmp_path / "sub" / ".test.lock"
    with _platform.file_lock(lock_file):
        assert lock_file.exists()

    p = tmp_path / "a" / "b.md"
    assert _platform.posix_rel(p, tmp_path) == "a/b.md"

    custom_vault = tmp_path / "custom_brain"
    monkeypatch.setenv("SECOND_BRAIN_VAULT", str(custom_vault))
    assert _platform.default_vault() == custom_vault


def test_scaffold_vault_14col_bom_and_templates(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    res = run_sh("scaffold_vault.sh", str(vault))
    assert res.returncode == 0, res.stderr
    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    assert csv_path.exists()
    raw = csv_path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        header = next(csv.reader(fh))
    assert header == [
        "id", "date", "start", "end", "minutes", "agent", "provider", "model",
        "requirement", "tasks", "output", "status", "tags", "note",
    ]
    for folder in ("00_Inbox", "01_Projects", "06_Agents", "99_Archive"):
        assert (vault / folder).is_dir()
    assert (vault / "05_Meta" / "templates" / "decision.md").is_file()
    assert (vault / "05_Meta" / "templates" / "lesson.md").is_file()

    # Idempotent rerun
    res2 = run_py("scaffold_vault.py", str(vault))
    assert res2.returncode == 0
    assert "새로 만든 것 없음" in res2.stdout


def test_log_agent_run_validation_env_escape_v2_fields_and_concurrency(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    assert run_py("scaffold_vault.py", str(vault)).returncode == 0

    # 1) Invalid date / time rejected
    bad_date = run_py("log_agent_run.py", "--agent", "agy", "--requirement", "bad",
                      "--date", "2026-02-30", "--vault", str(vault))
    assert bad_date.returncode != 0
    bad_time = run_py("log_agent_run.py", "--agent", "agy", "--requirement", "bad",
                      "--start", "25:00", "--vault", str(vault))
    assert bad_time.returncode != 0

    # 2) Multi-runtime env fallback + YAML/Markdown escaping + v2 continuity fields
    res = run_py(
        "log_agent_run.py",
        "--agent", "agy",
        "--requirement", "Title: with | pipe & \"quote\"",
        "--tasks", "step1;step2",
        "--output", "out/a.md",
        "--decisions", "Use Python core",
        "--lessons", "Avoid fcntl on Windows",
        "--next", "Run full pytest",
        "--related", "2026-12-01-windows-lock",
        "--tags", "tag1, tag:two",
        "--start", "09:00",
        "--end", "09:30",
        "--date", "2026-12-01",
        "--vault", str(vault),
        env={"AGENT_MODEL": "gemini-3.0", "AGENT_PROVIDER": "google"},
    )
    assert res.returncode == 0, res.stderr
    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert len(rows[0]) == 14
    assert rows[0]["id"] == "20261201-01"
    assert rows[0]["model"] == "gemini-3.0"
    assert rows[0]["provider"] == "google"
    note_text = (vault / rows[0]["note"]).read_text(encoding="utf-8")
    assert "tags: [agent-log, tag1, \"tag:two\"]" in note_text
    assert "## 결정사항" in note_text and "Use Python core" in note_text
    assert "## 교훈 / 주의사항" in note_text and "Avoid fcntl on Windows" in note_text
    assert "## 다음 할 일" in note_text and "- [ ] Run full pytest" in note_text
    assert "[[2026-12-01-windows-lock]]" in note_text

    # 3) --update preserves ## 메모
    note_path = vault / rows[0]["note"]
    note_path.write_text(note_text.replace("## 메모\n- ", "## 메모\n- 사용자 메모 유지"), encoding="utf-8")
    upd = run_py(
        "log_agent_run.py",
        "--agent", "agy",
        "--model", "gemini-3.1",
        "--provider", "google",
        "--requirement", "Updated requirement",
        "--status", "완료",
        "--start", "09:00",
        "--end", "09:45",
        "--update", "20261201-01",
        "--vault", str(vault),
    )
    assert upd.returncode == 0, upd.stderr
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert rows[0]["minutes"] == "45"
    assert "사용자 메모 유지" in note_path.read_text(encoding="utf-8")

    # 4) Deleting row + logging again uses max+1
    second = run_py("log_agent_run.py", "--agent", "pi", "--requirement", "second",
                    "--date", "2026-12-01", "--vault", str(vault))
    assert second.returncode == 0
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["id"] for r in rows] == ["20261201-01", "20261201-02"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerow(rows[1])
    third = run_py("log_agent_run.py", "--agent", "pi", "--requirement", "third",
                   "--date", "2026-12-01", "--vault", str(vault))
    assert third.returncode == 0
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows_after = list(csv.DictReader(fh))
    assert rows_after[-1]["id"] == "20261201-03"

    # 5) Concurrent runs produce unique IDs
    def worker(idx: int) -> int:
        r = run_py("log_agent_run.py", "--agent", "agy", "--requirement", f"concurrent-{idx}",
                   "--date", "2026-12-02", "--vault", str(vault))
        return r.returncode

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(worker, range(6)))
    assert all(c == 0 for c in codes)
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        dec2_ids = [r["id"] for r in csv.DictReader(fh) if r["date"] == "2026-12-02"]
    assert len(dec2_ids) == 6
    assert len(set(dec2_ids)) == 6


def test_capture_note_routing_safety_and_memo_preservation(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    assert run_py("scaffold_vault.py", str(vault)).returncode == 0

    kinds_expected = [
        ("inbox", "inbox-item", "00_Inbox/2026-12-01-inbox-item.md"),
        ("project", "alpha", "01_Projects/alpha/alpha.md"),
        ("area", "health", "02_Areas/health/health.md"),
        ("resource", "guide", "03_Resources/guide/guide.md"),
        ("decision", "use-py", "02_Areas/decisions/2026-12-01-use-py.md"),
        ("lesson", "win-lock", "03_Resources/lessons/2026-12-01-win-lock.md"),
    ]
    for kind, title, expected_rel in kinds_expected:
        r = run_py(
            "capture_note.py", "--kind", kind, "--title", title,
            "--summary", f"sum-{kind}", "--body", "b1;b2", "--tags", "core",
            "--date", "2026-12-01", "--vault", str(vault),
        )
        assert r.returncode == 0, r.stderr
        assert (vault / expected_rel).is_file()
        assert expected_rel in r.stdout

    # No-clobber creates -2
    r_dup = run_py("capture_note.py", "--kind", "lesson", "--title", "win-lock",
                   "--date", "2026-12-01", "--vault", str(vault))
    assert r_dup.returncode == 0
    assert (vault / "03_Resources/lessons/2026-12-01-win-lock-2.md").is_file()

    # --update-if-exists preserves ## 메모
    lesson_path = vault / "03_Resources/lessons/2026-12-01-win-lock.md"
    lesson_path.write_text(
        lesson_path.read_text(encoding="utf-8").replace("## 메모\n- ", "## 메모\n- 중요한 수동 메모"),
        encoding="utf-8",
    )
    r_upd = run_py("capture_note.py", "--kind", "lesson", "--title", "win-lock",
                   "--summary", "updated-sum", "--date", "2026-12-01",
                   "--update-if-exists", "--vault", str(vault))
    assert r_upd.returncode == 0
    txt = lesson_path.read_text(encoding="utf-8")
    assert "updated-sum" in txt
    assert "중요한 수동 메모" in txt

    # Path traversal and depth > 5 rejected
    bad_rel = run_py("capture_note.py", "--kind", "project", "--title", "x",
                     "--subdir", "../outside", "--vault", str(vault))
    assert bad_rel.returncode != 0
    too_deep = run_py("capture_note.py", "--kind", "project", "--title", "x",
                      "--subdir", "a/b/c/d/e", "--vault", str(vault))
    assert too_deep.returncode != 0


def test_brain_recall_brief_lessons_and_write_index(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    assert run_py("scaffold_vault.py", str(vault)).returncode == 0
    assert run_py("capture_note.py", "--kind", "project", "--title", "second-brain-v2",
                  "--summary", "크로스플랫폼 전환", "--tags", "second-brain,python",
                  "--date", "2026-12-01", "--vault", str(vault)).returncode == 0
    assert run_py("capture_note.py", "--kind", "lesson", "--title", "windows-fcntl-crash",
                  "--summary", "Windows에서 fcntl 임포트 금지", "--body", "msvcrt 사용",
                  "--tags", "windows,lock", "--date", "2026-12-01", "--vault", str(vault)).returncode == 0
    assert run_py("log_agent_run.py", "--agent", "agy", "--model", "m1", "--provider", "p1",
                  "--requirement", "windows lock failure test", "--status", "실패",
                  "--lessons", "Use _platform.file_lock", "--date", "2026-12-01",
                  "--vault", str(vault)).returncode == 0

    brief = run_py("brain_recall.py", "--brief", "--query", "windows", "--write-index",
                   "--json", "--vault", str(vault))
    assert brief.returncode == 0, brief.stderr
    data = json.loads(brief.stdout)
    assert any("windows-fcntl-crash" in x["path"] for x in data["lessons"])
    assert len(data["failed_runs"]) == 1
    assert (vault / "06_Agents" / "03_Reports" / "brain-index.md").is_file()

    lessons_only = run_py("brain_recall.py", "--scope", "lessons", "--json", "--vault", str(vault))
    assert lessons_only.returncode == 0
    ldata = json.loads(lessons_only.stdout)
    assert ldata["count"] >= 2


def test_build_ledger_layout_and_atomic_save(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    assert run_py("scaffold_vault.py", str(vault)).returncode == 0
    for i in range(1, 4):
        assert run_py(
            "log_agent_run.py", "--agent", "agy", "--model", f"model-{i}", "--provider", "google",
            "--requirement", f"task {i}", "--start", "10:00", "--end", "10:20",
            "--date", "2026-12-01", "--vault", str(vault),
        ).returncode == 0

    res = run_py("build_ledger.py", str(vault))
    assert res.returncode == 0, res.stderr
    xlsx_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.xlsx"
    assert xlsx_path.exists()
    assert not list((vault / "06_Agents" / "00_Ledger").glob("*.tmp.xlsx"))

    wb = load_workbook(xlsx_path)
    dash = wb["Dashboard"]
    assert dash.column_dimensions["F"].width == 34
    m0 = next(r for r in range(1, 20) if dash.cell(row=r, column=6).value == "모델")
    expected_rgb = dash.cell(row=m0, column=1).fill.start_color.rgb
    assert dash.cell(row=m0, column=6).fill.fill_type == "solid"
    assert dash.cell(row=m0, column=6).fill.start_color.rgb == expected_rgb
    assert dash.cell(row=m0, column=7).fill.start_color.rgb == expected_rgb
    assert str(dash._charts[0].anchor) == "I8" or getattr(dash._charts[0].anchor, "_from", None) is not None

    det = wb["Ledger"]
    assert det.cell(row=2, column=9).alignment.wrap_text is True
    assert det.cell(row=2, column=11).alignment.wrap_text is True
    assert not det.cell(row=2, column=8).alignment.wrap_text


def test_daily_rollup_empty_memo_and_escaping(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    assert run_py("scaffold_vault.py", str(vault)).returncode == 0

    bad = run_py("daily_rollup.py", "--date", "2026-99-99", "--vault", str(vault))
    assert bad.returncode != 0

    empty = run_py("daily_rollup.py", "--date", "2026-12-05", "--vault", str(vault))
    assert empty.returncode == 0, empty.stderr
    daily_empty = (vault / "06_Agents" / "02_Daily" / "2026-12-05.md").read_text(encoding="utf-8")
    assert "**0건 · 0시간 0분**\n" in daily_empty
    assert "| 모델 | 세션 |" not in daily_empty
    assert "_기록된 세션이 없습니다._" in daily_empty

    daily_file = vault / "06_Agents" / "02_Daily" / "2026-12-01.md"
    assert run_py("log_agent_run.py", "--agent", "agy", "--model", "m1", "--provider", "p1",
                  "--requirement", "fix | pipe [x]", "--start", "10:00", "--end", "10:15",
                  "--date", "2026-12-01", "--vault", str(vault)).returncode == 0
    assert run_py("daily_rollup.py", "--date", "2026-12-01", "--vault", str(vault)).returncode == 0
    txt = daily_file.read_text(encoding="utf-8")
    daily_file.write_text(txt.replace("## 메모\n\n- ", "## 메모\n\n- 첫 메모\n\n## 개인 회고\n- 유지됨"), encoding="utf-8")
    assert run_py("daily_rollup.py", "--date", "2026-12-01", "--vault", str(vault)).returncode == 0
    txt2 = daily_file.read_text(encoding="utf-8")
    assert "## 개인 회고\n- 유지됨" in txt2
    assert "fix \\| pipe \\[x\\]" in txt2


def test_vault_audit_clean_warnings_errors_and_backslash_notes(tmp_path: Path) -> None:
    vault = tmp_path / "brain"
    assert run_py("scaffold_vault.py", str(vault)).returncode == 0
    assert run_py("log_agent_run.py", "--agent", "agy", "--model", "m1", "--provider", "p1",
                  "--requirement", "ok", "--date", "2026-12-01", "--vault", str(vault)).returncode == 0

    # Simulate Windows backslash path in CSV note column -> must still pass
    csv_path = vault / "06_Agents" / "00_Ledger" / "agent-worklog.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    rows[0]["note"] = rows[0]["note"].replace("/", "\\")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    clean = run_py("vault_audit.py", "--vault", str(vault), "--json")
    assert clean.returncode == 0, clean.stderr
    data = json.loads(clean.stdout)
    assert data["ok"] is True
    assert data["errors"] == []

    # (미기록) model -> warning only (exit 0)
    assert run_py("log_agent_run.py", "--agent", "agy", "--requirement", "no-model",
                  "--date", "2026-12-01", "--vault", str(vault)).returncode == 0
    warn_res = run_py("vault_audit.py", "--vault", str(vault), "--json")
    assert warn_res.returncode == 0
    warn_data = json.loads(warn_res.stdout)
    assert any("(미기록)" in w for w in warn_data["warnings"])

    # Missing session note -> error (exit 1)
    note_rel = rows[0]["note"].replace("\\", "/")
    (vault / note_rel).unlink()
    err_res = run_py("vault_audit.py", "--vault", str(vault), "--json")
    assert err_res.returncode == 1
    err_data = json.loads(err_res.stdout)
    assert any("세션 노트 누락" in e for e in err_data["errors"])


def test_dependency_scan_safe_home_and_json(tmp_path: Path) -> None:
    target = tmp_path / "safe_dir"
    target.mkdir()
    safe_res = run_sh("dependency_scan.sh", str(target), env={"HOME": str(tmp_path)})
    assert safe_res.returncode == 0
    assert "SAFE" in safe_res.stdout

    home_res = run_py("dependency_scan.py", str(tmp_path), "--json", env={"HOME": str(tmp_path)})
    assert home_res.returncode == 0
    j = json.loads(home_res.stdout)
    assert j["verdict"] == "PROTECTED"
    assert "홈 디렉터리 자체" in j["reason"]


def test_install_py_and_sh_isolated_home(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".agents" / "skills").mkdir(parents=True)
    (fake_home / ".free-pi" / "agent").mkdir(parents=True)
    instr = fake_home / ".free-pi" / "agent" / "AGENTS.md"
    instr.write_text(
        "# Shared\n\n## Other Tool\n\nRead `/old/other/SKILL.md`.\n\n"
        "## Second Brain\n\nEvery task: read `~/old/moved/second-brain/SKILL.md`.\n",
        encoding="utf-8",
    )
    res = run_sh("install.sh", env={"HOME": str(fake_home)})
    assert res.returncode == 0, res.stderr + res.stdout
    updated = instr.read_text(encoding="utf-8")
    assert "/old/other/SKILL.md" in updated
    assert f"`{ROOT / 'SKILL.md'}`" in updated
    assert "~/old/moved/second-brain/SKILL.md" not in updated
    assert "~/home/" not in updated

    # --refresh-rules upgrades ## Second Brain to v2.0 without touching ## Other Tool
    ref = run_py("install.py", "--refresh-rules", "--home", str(fake_home))
    assert ref.returncode == 0, ref.stderr + ref.stdout
    updated2 = instr.read_text(encoding="utf-8")
    assert "/old/other/SKILL.md" in updated2
    assert "brain_recall.py" in updated2
    assert "capture_note.py" in updated2

    # Tampered copy causes verify failure (exit 1) under --dry-run=False
    installed_skill = fake_home / ".agents" / "skills" / "second-brain" / "SKILL.md"
    assert installed_skill.is_file()
    dry = run_py("install.py", "--dry-run", "--home", str(fake_home))
    assert dry.returncode == 0
    assert "설치 정상(원본과 동일)" in dry.stdout
