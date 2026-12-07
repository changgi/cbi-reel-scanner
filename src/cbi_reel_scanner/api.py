"""NARA 카탈로그 프록시 API 조회 모듈.

- fetch_record_by_naid : NAID -> 레코드
- resolve_adc          : 111-ADC 번호 -> (NAID, 레코드) 정확 역조회
- mp4_url              : 레코드 -> (MP4 URL, 크기 MB)
"""

import json
import re
import time
import urllib.parse
import urllib.request

API_BASE = "https://catalog.archives.gov/proxy/records/search"
CATALOG_ID = "https://catalog.archives.gov/id/{naid}"
UA = "Mozilla/5.0 (research; cbi_reel_scanner/2.0)"


def api_get(url: str, retries: int = 4, timeout: int = 40):
    """프록시 API GET. 과호출 시 HTML이 오므로 JSON 파싱 실패도 재시도."""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(3 * (attempt + 1))   # rate-limit 백오프
    return None


def _hits(data) -> list:
    try:
        return data["body"]["hits"]["hits"]
    except Exception:
        return []


def fetch_record_by_naid(naid: int) -> dict | None:
    url = f"{API_BASE}?naId_is={naid}&limit=1"
    hits = _hits(api_get(url))
    return hits[0]["_source"]["record"] if hits else None


def resolve_adc(adc: int) -> tuple[int, dict] | None:
    """ADC 번호 -> (NAID, 레코드). q 정확 검색 우선, 근사 휴리스틱 폴백.

    2026-07 실측: q="111-ADC-10455" -> naId 24217 정확히 1건 반환 확인.
    """
    lid_pat = re.compile(rf"^111-ADC-0*{adc}$", re.IGNORECASE)

    # 1차: localIdentifier 정확 검색
    q = urllib.parse.quote(f'"111-ADC-{adc}"')
    for h in _hits(api_get(f"{API_BASE}?q={q}&limit=10")):
        rec = h["_source"]["record"]
        if lid_pat.match(str(rec.get("localIdentifier", ""))):
            return int(rec["naId"]), rec

    # 2차 폴백: NAID = ADC + 13762 근사, 결번 대비 ±3 탐색
    for delta in (0, 1, -1, 2, -2, 3, -3):
        naid = adc + 13762 + delta
        rec = fetch_record_by_naid(naid)
        if rec and lid_pat.match(str(rec.get("localIdentifier", ""))):
            return naid, rec
        time.sleep(1)
    return None


def mp4_url(rec: dict) -> tuple[str, float] | None:
    for o in rec.get("digitalObjects", []):
        fn = str(o.get("objectFilename", ""))
        if fn.lower().endswith(".mp4"):
            return o["objectUrl"], o.get("objectFileSize", 0) / 1e6
    return None
