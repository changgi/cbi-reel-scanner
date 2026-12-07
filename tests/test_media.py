"""media 모듈 테스트 — ffmpeg 없이 간격 확대·폴백 로직을 검증한다."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cbi_reel_scanner import media  # noqa: E402


def _fake_ffmpeg(monkeypatch, tmp_path: Path, n_frames: int = 5, fail_drawtext: bool = False):
    """프레임 추출/tile 명령을 흉내내는 sh 대체 함수."""
    calls = {"drawtext": 0, "tile": 0}

    def fake_sh(cmd, **kw):
        joined = " ".join(cmd)
        has_filter_drawtext = ",drawtext=" in joined
        if "tile=" in joined:
            calls["tile"] += 1
            out = Path(cmd[-1])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"\xff\xd8\xff\xd9")
            return SimpleNamespace(returncode=0, stderr="")
        if has_filter_drawtext:
            calls["drawtext"] += 1
            if fail_drawtext:
                return SimpleNamespace(returncode=1, stderr="drawtext: font not found")
        # 프레임 추출
        out_pat = Path(cmd[-1])
        out_pat.parent.mkdir(parents=True, exist_ok=True)
        for i in range(1, n_frames + 1):
            (out_pat.parent / f"f{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(media, "sh", fake_sh)
    return calls


def test_extract_montage_success(tmp_path, monkeypatch):
    calls = _fake_ffmpeg(monkeypatch, tmp_path)
    ok, n, cols, eff, note = media.extract_montage(
        "src.mp4", 600, 8, 360, str(tmp_path / "m.jpg"), None, 240)
    assert ok and n == 5 and cols == 5
    assert eff == 8
    assert note == ""
    assert calls["tile"] == 1


def test_long_reel_expands_interval(tmp_path, monkeypatch):
    """2시간 릴에 8초 간격 → 240프레임 상한 때문에 간격이 늘어난다."""
    _fake_ffmpeg(monkeypatch, tmp_path)
    ok, n, cols, eff, _ = media.extract_montage(
        "src.mp4", 7200, 8, 360, str(tmp_path / "m.jpg"), None, 240)
    assert ok
    assert eff > 8
    assert eff == 30          # ceil(7200/240)


def test_drawtext_failure_falls_back(tmp_path, monkeypatch):
    calls = _fake_ffmpeg(monkeypatch, tmp_path, fail_drawtext=True)
    ok, n, cols, eff, note = media.extract_montage(
        "src.mp4", 600, 8, 360, str(tmp_path / "m.jpg"), "/path/font.ttf", 240)
    assert ok
    assert "번인 실패" in note
    assert calls["drawtext"] == 1


def test_extract_failure_reports_error(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "sh", lambda cmd, **kw: SimpleNamespace(
        returncode=1, stderr="Invalid data found when processing input"))
    ok, n, cols, eff, note = media.extract_montage(
        "src.mp4", 600, 8, 360, str(tmp_path / "m.jpg"), None, 240)
    assert not ok and n == 0
    assert "Invalid data" in note
