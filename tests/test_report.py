"""report 모듈 테스트 — 로그 병합(이어하기)과 HTML 보고서."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cbi_reel_scanner.report import ETHICS, load_log, write_report  # noqa: E402


def _write_log(path: Path, entries: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def test_load_log_keeps_latest_per_naid(tmp_path: Path):
    log = tmp_path / "scan_log.jsonl"
    _write_log(log, [
        {"naid": 1, "status": "길이 판독 실패"},
        {"naid": 1, "status": "OK", "lid": "111-ADC-1"},
        {"naid": 2, "status": "OK", "lid": "111-ADC-2"},
        {"naid": 2, "status": "레코드 조회 실패"},
    ])
    latest = load_log(str(log))
    assert latest[1]["status"] == "OK"
    assert latest[2]["status"] == "레코드 조회 실패"


def test_load_log_ignores_broken_lines(tmp_path: Path):
    log = tmp_path / "scan_log.jsonl"
    log.write_text('{"naid": 1, "status": "OK"}\n깨진 줄\n\n', encoding="utf-8")
    assert list(load_log(str(log))) == [1]


def test_report_contains_ethics_montage_and_links(tmp_path: Path):
    (tmp_path / "111-ADC-1.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    log = tmp_path / "scan_log.jsonl"
    _write_log(log, [
        {"naid": 24217, "lid": "111-ADC-10455", "title": "PUSH SOUTH", "status": "OK",
         "duration_s": 612.0, "size_mb": 184.3, "frames": 77, "cols": 8, "interval_s": 8,
         "montage": "111-ADC-1.jpg", "hint": "셀 (r,c) → ((r-1)*8+c-1)*8초"},
        {"naid": 90001, "lid": "111-ADC-9", "title": '<script>alert(1)</script>',
         "status": "레코드 조회 실패", "error": "카탈로그 미등재"},
    ])
    out = write_report(str(tmp_path), str(log))
    html = Path(out).read_text(encoding="utf-8")

    assert ETHICS[:20] in html, "윤리 고지 누락"
    assert "111-ADC-10455" in html
    assert "111-ADC-1.jpg" in html, "몽타주 참조 누락"
    assert "catalog.archives.gov/id/24217" in html
    assert "카탈로그 미등재" in html
    assert "<script>alert(1)</script>" not in html, "제목이 이스케이프되지 않음"
    assert "&lt;script&gt;" in html
    assert html.strip().startswith("<!DOCTYPE html>") and html.rstrip().endswith("</html>")


def test_report_counts_ok_and_failed(tmp_path: Path):
    log = tmp_path / "scan_log.jsonl"
    _write_log(log, [
        {"naid": 1, "status": "OK", "montage": "a.jpg"},
        {"naid": 2, "status": "MP4 미공개"},
    ])
    html = Path(write_report(str(tmp_path), str(log))).read_text(encoding="utf-8")
    assert "전체 2릴" in html
    assert "판독 성공 1" in html
