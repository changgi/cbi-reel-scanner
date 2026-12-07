#!/usr/bin/env python3
"""build_demo_data.py — 판독 콘솔·보고서 표본 생성
=====================================================
실제 NARA 릴 대신 **합성 표본**으로 몽타주·JSONL 로그·HTML 보고서를 만들어
`docs/` 가 보여줄 데이터를 만든다. 합성임을 이미지와 데이터 양쪽에 표시한다.

    python3 scripts/build_demo_data.py

산출물
    docs/data/montage-sample.jpg   합성 몽타주 (8열 × 2행, 타임코드 번인)
    docs/data/report-sample.html   실제 write_report() 출력
    docs/data/demo.json            페이지용 요약(셀→타임코드, 릴 목록, 파라미터 계산)
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cbi_reel_scanner.report import load_log, write_report  # noqa: E402

OUT = ROOT / "docs" / "data"
COLS, ROWS, CELL_W, CELL_H = 8, 2, 240, 135
INTERVAL = 8

REELS = [
    {"naid": 24217, "lid": "111-ADC-10455", "adc": 10455, "title": "PUSH SOUTH",
     "duration_s": 612.0, "size_mb": 184.3, "frames": 77, "cols": 8, "interval_s": 8,
     "status": "OK", "note": ""},
    {"naid": 23473, "lid": "111-ADC-9708", "adc": 9708,
     "title": "CONVOY WORLD WAR II IN CHINA", "duration_s": 593.8, "size_mb": 167.9,
     "frames": 75, "cols": 8, "interval_s": 8, "status": "OK",
     "note": "서울기록원 IT137 원 릴 특정 — 길이 593.8s ≈ 9:55 일치"},
    {"naid": 24011, "lid": "111-ADC-10467", "adc": 10467, "title": "MITCHINA (미치나)",
     "duration_s": 421.4, "size_mb": 121.0, "frames": 53, "cols": 8, "interval_s": 8,
     "status": "OK", "note": "여성 장면 미검출 (부정적 실측)"},
    {"naid": 24302, "lid": "111-ADC-10490", "adc": 10490, "title": "(카탈로그 미등재)",
     "status": "레코드 조회 실패", "error": "NAID 역조회 실패 — 카탈로그 표기 확인 필요"},
]


# ── 합성 몽타주 (Pillow 없으면 SVG로 대체) ─────────────────────────────
def _timecode(sec: int) -> str:
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


def make_montage(path: Path) -> tuple[int, int]:
    """셀마다 다른 명암의 합성 프레임 + 타임코드 번인. (width, height) 반환."""
    total = COLS * ROWS
    try:
        from PIL import Image, ImageDraw, ImageFont

        root = ROOT
        font_path = None
        for c in (root.parent.parent / ".fonts" / "NotoSansKR-500.ttf",
                  Path.home() / ".fonts" / "NotoSansKR-500.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if Path(c).exists():
                font_path = str(c)
                break

        def font(size):
            return ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()

        img = Image.new("RGB", (COLS * CELL_W, ROWS * CELL_H), (12, 14, 18))
        d = ImageDraw.Draw(img)
        for i in range(total):
            r, c = divmod(i, COLS)
            x0, y0 = c * CELL_W, r * CELL_H
            # 은은한 세피아 톤 + 대각 그라디언트로 장면을 흉내
            base = 28 + (i * 7) % 60
            for yy in range(CELL_H):
                t = yy / CELL_H
                shade = int(base + 26 * t)
                d.line([(x0, y0 + yy), (x0 + CELL_W, y0 + yy)],
                       fill=(shade, int(shade * 0.92), int(shade * 0.78)))
            # 장면 모티프 — 수평선/원/사각형을 섞어 서로 다르게
            if i % 3 == 0:
                d.rectangle([x0 + 24, y0 + 62, x0 + CELL_W - 24, y0 + 96], fill=(20, 20, 22))
            elif i % 3 == 1:
                d.ellipse([x0 + 82, y0 + 32, x0 + 158, y0 + 108], outline=(235, 226, 205), width=2)
            else:
                d.line([(x0 + 20, y0 + 100), (x0 + CELL_W - 20, y0 + 60)],
                       fill=(240, 232, 210), width=2)
            # 타임코드 번인 (실제 도구와 같은 위치·스타일)
            label = _timecode(i * INTERVAL)
            d.rectangle([x0 + 5, y0 + 5, x0 + 82, y0 + 24], fill=(0, 0, 0))
            d.text((x0 + 9, y0 + 7), label, font=font(14), fill=(255, 255, 255))
            d.text((x0 + 9, y0 + 27), f"SYNTHETIC {i + 1:02d}", font=font(11), fill=(230, 210, 160))
            # 셀 경계
            d.rectangle([x0, y0, x0 + CELL_W - 1, y0 + CELL_H - 1], outline=(40, 44, 52))

        d.rectangle([6, ROWS * CELL_H - 26, 320, ROWS * CELL_H - 6], fill=(0, 0, 0))
        d.text((12, ROWS * CELL_H - 24), "합성 표본 — 실제 NARA 릴 프레임이 아님",
               font=font(13), fill=(255, 210, 160))
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path, quality=88)
        return COLS * CELL_W, ROWS * CELL_H
    except Exception:  # noqa: BLE001 — Pillow 없으면 SVG
        cells = []
        for i in range(total):
            r, c = divmod(i, COLS)
            cells.append(
                f'<rect x="{c * CELL_W}" y="{r * CELL_H}" width="{CELL_W}" height="{CELL_H}" '
                f'fill="#1c1f26" stroke="#2a2f38"/>'
                f'<text x="{c * CELL_W + 10}" y="{r * CELL_H + 22}" fill="#fff" '
                f'font-family="monospace" font-size="13">{_timecode(i * INTERVAL)}</text>'
            )
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{COLS * CELL_W}" '
               f'height="{ROWS * CELL_H}">{"".join(cells)}</svg>')
        path.with_suffix(".svg").write_text(svg, encoding="utf-8")
        return COLS * CELL_W, ROWS * CELL_H


def build_report(montage_rel: str) -> str:
    """report.write_report 를 합성 로그로 실제 실행해 HTML 을 만든다."""
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        # 몽타주 파일을 출력 폴더에 둔다(보고서는 상대경로로 참조)
        (tmpdir / montage_rel).write_bytes((OUT / montage_rel).read_bytes())
        log = tmpdir / "scan_log.jsonl"
        with log.open("w", encoding="utf-8") as f:
            for r in REELS:
                entry = {"ts": datetime.now().isoformat(timespec="seconds"), **r}
                if r["status"] == "OK":
                    entry["montage"] = montage_rel
                    entry["hint"] = (
                        f"몽타주 셀 (r,c) → 타임코드 = ((r-1)*{r['cols']}+c-1)*{r['interval_s']}초"
                    )
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        out = write_report(str(tmpdir), str(log))
        return Path(out).read_text(encoding="utf-8")


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    montage_name = "montage-sample.jpg"
    w, h = make_montage(OUT / montage_name)
    if not (OUT / montage_name).exists():
        montage_name = "montage-sample.svg"

    html = build_report(montage_name)
    (OUT / "report-sample.html").write_text(html, encoding="utf-8")

    cells = []
    for i in range(COLS * ROWS):
        r, c = divmod(i, COLS)
        cells.append({
            "index": i + 1, "row": r + 1, "col": c + 1,
            "timecode": _timecode(i * INTERVAL),
            "seconds": i * INTERVAL,
        })

    def plan(duration: int, interval: int, width: int, max_frames: int = 240) -> dict:
        eff = interval
        if duration // interval > max_frames:
            eff = -(-duration // max_frames)  # ceil
        frames = duration // eff
        cols = min(8, max(frames, 1))
        rows = -(-frames // cols) if frames else 0
        return {
            "interval": interval, "effective_interval": eff, "frames": frames,
            "cols": cols, "rows": rows,
            "montage_px": [cols * width, rows * int(width * 0.5625)],
            "note": "" if eff == interval else f"장릴 보호: 간격 {interval}→{eff}초 자동 확대",
        }

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "synthetic": True,
        "note": "모든 프레임·길이·수치는 합성 표본입니다. 실제 NARA 릴이 아닙니다.",
        "montage": {
            "src": montage_name, "width": w, "height": h,
            "cols": COLS, "rows": ROWS, "cell_w": CELL_W, "cell_h": CELL_H,
            "interval": INTERVAL, "cells": cells,
        },
        "reels": REELS,
        "plans": [
            {"label": "1단계 광역 스크리닝", **plan(600, 12, 360)},
            {"label": "2단계 정밀 재판독", **plan(600, 3, 640)},
            {"label": "장릴(2시간)", **plan(7200, 8, 360)},
        ],
        "report_preview": html[:6000],
        "ethic": "판독 대상에 전쟁 피해자가 포함될 수 있습니다. 프레임·몽타주·보고서는 연구 목적 내부 검토용으로만 다루고, 공개·게재 시 소장기관 이용조건과 피해자 존엄 원칙을 준수하십시오.",
    }


def main() -> int:
    data = build()
    (OUT / "demo.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"demo.json 생성: {OUT / 'demo.json'}")
    print(f"  몽타주 {data['montage']['width']}×{data['montage']['height']} · 셀 {len(data['montage']['cells'])}")
    print(f"  릴 {len(data['reels'])}건 (합성) · 보고서 {len(data['report_preview'])}자")
    return 0


if __name__ == "__main__":
    sys.exit(main())
