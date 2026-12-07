"""api 모듈 테스트 — 카탈로그 응답 파싱·ADC 역조회·MP4 URL 선택."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cbi_reel_scanner import api  # noqa: E402

REC = {
    "naId": 24217,
    "localIdentifier": "111-ADC-10455",
    "title": "PUSH SOUTH",
    "digitalObjects": [
        {"objectFilename": "10455.jpg", "objectUrl": "https://x/10455.jpg", "objectFileSize": 1000},
        {"objectFilename": "10455.mp4", "objectUrl": "https://x/10455.mp4", "objectFileSize": 184_300_000},
    ],
}


def test_mp4_url_picks_video_and_converts_size():
    url, mb = api.mp4_url(REC)
    assert url == "https://x/10455.mp4"
    assert 180 < mb < 190


def test_mp4_url_returns_none_without_video():
    assert api.mp4_url({"digitalObjects": [{"objectFilename": "a.jpg"}]}) is None
    assert api.mp4_url({}) is None


def test_hits_parsing():
    payload = {"body": {"hits": {"hits": [{"_source": {"record": REC}}]}}}
    assert api._hits(payload)[0]["_source"]["record"]["naId"] == 24217
    assert api._hits({}) == []


def test_fetch_record_by_naid(monkeypatch):
    monkeypatch.setattr(api, "api_get", lambda url: {"body": {"hits": {"hits": [
        {"_source": {"record": REC}}]}}})
    assert api.fetch_record_by_naid(24217)["title"] == "PUSH SOUTH"


def test_resolve_adc_exact_match(monkeypatch):
    monkeypatch.setattr(api, "api_get", lambda url: {"body": {"hits": {"hits": [
        {"_source": {"record": REC}}]}}})
    naid, rec = api.resolve_adc(10455)
    assert naid == 24217 and rec["localIdentifier"] == "111-ADC-10455"


def test_resolve_adc_rejects_wrong_identifier(monkeypatch):
    other = dict(REC, localIdentifier="111-ADC-99999", naId=99999)
    monkeypatch.setattr(api, "api_get", lambda url: {"body": {"hits": {"hits": [
        {"_source": {"record": other}}]}}})
    monkeypatch.setattr(api.time, "sleep", lambda s: None)
    monkeypatch.setattr(api, "fetch_record_by_naid", lambda n: None)
    assert api.resolve_adc(10455) is None
