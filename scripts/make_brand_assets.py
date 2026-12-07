#!/usr/bin/env python3
"""make_brand_assets.py — 파비콘·공유 카드(OG) 생성 (cbi-reel-scanner)
    python3 scripts/make_brand_assets.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"

BG = (11, 12, 14)
AMBER = (232, 178, 92)
RUST = (210, 112, 90)
INK = (240, 236, 228)
DIM = (187, 180, 167)

FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="릴 판독">
  <rect width="64" height="64" rx="13" fill="#0b0c0e"/>
  <rect x="8" y="18" width="48" height="28" rx="4" fill="none" stroke="#e8b25c" stroke-width="2.5"/>
  <g fill="#e8b25c">
    <rect x="14" y="12" width="6" height="6" rx="1"/>
    <rect x="24" y="12" width="6" height="6" rx="1"/>
    <rect x="34" y="12" width="6" height="6" rx="1"/>
    <rect x="44" y="12" width="6" height="6" rx="1"/>
    <rect x="14" y="46" width="6" height="6" rx="1"/>
    <rect x="24" y="46" width="6" height="6" rx="1"/>
    <rect x="34" y="46" width="6" height="6" rx="1"/>
    <rect x="44" y="46" width="6" height="6" rx="1"/>
  </g>
  <path d="M28 26l12 7-12 7z" fill="#d2705a"/>
</svg>
"""


def make_og() -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:  # noqa: BLE001
        print("Pillow 없음 — og.png 생략")
        return

    W, H = 1200, 630
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for x in range(W):
        t = x / W
        d.line([(x, 0), (x, H)], fill=(int(11 + 16 * t), int(12 + 14 * t), int(14 + 12 * t)))

    # 필름 스트립 + 퍼포레이션
    strip_top, strip_h = 96, 150
    d.rectangle([0, strip_top, W, strip_top + strip_h], fill=(22, 24, 27))
    for x in range(30, W, 90):
        d.rounded_rectangle([x, strip_top + 12, x + 44, strip_top + 32], radius=4, fill=(9, 10, 11))
        d.rounded_rectangle([x, strip_top + strip_h - 32, x + 44, strip_top + strip_h - 12],
                            radius=4, fill=(9, 10, 11))
    for i in range(3):
        x0 = 140 + i * 300
        d.rectangle([x0, strip_top + 42, x0 + 260, strip_top + 108], fill=(46, 40, 32))
        d.text((x0 + 10, strip_top + 48), f"00:0{i * 2}:00", font=None, fill=INK)

    def font(size: int, bold: bool = False):
        name = "NotoSansKR-700.ttf" if bold else "NotoSansKR-400.ttf"
        for c in (ROOT.parent.parent / ".fonts" / name, Path.home() / ".fonts" / name,
                  "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else
                  "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
            if Path(c).exists():
                try:
                    return ImageFont.truetype(str(c), size)
                except OSError:
                    continue
        return ImageFont.load_default()

    d.text((80, 290), "cbi-reel-scanner", font=font(58, True), fill=INK)
    d.text((80, 378), "NARA 릴, 내려받지 않고 먼저 훑어봅니다", font=font(32), fill=DIM)
    d.line([(80, 448), (420, 448)], fill=AMBER, width=6)
    d.text((80, 480), "스트리밍 판독 · 타임코드 몽타주 · HTML 보고서", font=font(26), fill=DIM)
    d.text((80, 560), "cbi.archives.ai.kr · GitHub changgi", font=font(24), fill=DIM)

    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / "og.png", optimize=True)
    print(f"og.png 생성: {OUT / 'og.png'} ({W}×{H})")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    print(f"favicon.svg 생성: {OUT / 'favicon.svg'}")
    make_og()
    return 0


if __name__ == "__main__":
    sys.exit(main())
