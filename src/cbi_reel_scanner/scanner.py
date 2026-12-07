"""릴 1건 판독 오케스트레이션.

레코드 조회 -> MP4 URL -> 길이 판독 -> 몽타주 생성까지의 전체 흐름.
"""

import os
from datetime import datetime

from .api import fetch_record_by_naid, mp4_url
from .media import download_to_tmp, duration_of, extract_montage


def scan_reel(naid: int, rec: dict | None, outdir: str, interval: int,
              width: int, download: bool, font: str | None,
              max_frames: int, adc: int | None = None) -> dict:
    base = {"naid": naid, "adc": adc,
            "ts": datetime.now().isoformat(timespec="seconds")}
    rec = rec or fetch_record_by_naid(naid)
    if not rec:
        return {**base, "status": "레코드 조회 실패"}

    lid = str(rec.get("localIdentifier", "")) or f"naid{naid}"
    title = rec.get("title", "")
    base.update({"lid": lid, "title": title})

    found = mp4_url(rec)
    if not found:
        return {**base, "status": "MP4 미공개"}
    url, size_mb = found

    src, tmp = url, None
    if download:
        tmp = download_to_tmp(url, lid)
        if not tmp:
            return {**base, "status": "다운로드 실패"}
        src = tmp

    try:
        dur = duration_of(src)
        if not dur:
            return {**base, "status": "길이 판독 실패"}

        montage = os.path.join(outdir, f"{lid.replace('/', '_')}.jpg")
        ok, n, cols, eff_iv, note = extract_montage(
            src, dur, interval, width, montage, font, max_frames)
        if not ok:
            return {**base, "status": "몽타주 실패", "error": note,
                    "duration_s": round(dur, 1)}

        res = {**base, "status": "OK",
               "duration_s": round(dur, 1), "size_mb": round(size_mb, 1),
               "frames": n, "cols": cols, "interval_s": eff_iv,
               "montage": os.path.basename(montage),
               "hint": f"몽타주 셀 (r,c) → 타임코드 = ((r-1)*{cols}+c-1)*{eff_iv}초"}
        if note:
            res["note"] = note
        if eff_iv != interval:
            res["note"] = (res.get("note", "") +
                           f" / 장릴: 간격 {interval}→{eff_iv}초 자동 확대").strip(" /")
        return res
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
