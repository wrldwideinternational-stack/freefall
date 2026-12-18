import json
import zipfile

from freefall import cli
from freefall.debug_export import export, timeline


def test_export_zips_a_redacted_run_and_a_timeline(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    runs.mkdir()
    secret = "sk-proj-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"
    rows = [
        {"t": 0.1, "type": "turn", "turn": 1},
        {"t": 0.5, "type": "nav_repeat_skipped", "line": 'open "https://www.youtube.com"', "key": "open x", "ago": 1.2},
        {"t": 0.9, "type": "action", "line": 'type "hunter2"'},
        {"t": 1.0, "type": "error", "error": f"bad key {secret}"},
    ]
    (runs / "a.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    monkeypatch.setattr("freefall.debug_export.CONFIG_PATHS", [])
    dest = export(runs, tmp_path / "out")
    with zipfile.ZipFile(dest) as zf:
        names = zf.namelist()
        text = zf.read("timeline.txt").decode()
        run = zf.read("run/a.jsonl").decode()
    assert "version.txt" in names
    assert "nav_repeat_skipped" in text and "hunter2" not in text
    assert secret not in run and secret not in text


def test_timeline_skips_bad_lines():
    assert timeline(["not json", "[]"]) == "\n"


def test_cli_debug_export(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("freefall.debug_export.CONFIG_PATHS", [])
    assert cli.main(["debug", "export", "--runs", str(tmp_path), "--out", str(tmp_path / "o")]) == 0
    assert "saved" in capsys.readouterr().out
