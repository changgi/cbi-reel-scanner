"""scan_log.jsonl 로그 파싱과 HTML 판독 보고서 생성."""

import html
import json
import os
from datetime import datetime

from .api import CATALOG_ID

ETHICS = ("판독 대상에 전쟁 피해자가 포함될 수 있다. 본 보고서와 몽타주는 "
          "연구 목적 내부 검토용으로만 다루고, 공개·게재 시 소장기관 이용조건과 "
          "피해자 존엄 원칙(실명·이미지 취급 제한)을 반드시 준수할 것.")

REPORT_CSS = """
body{font-family:'Malgun Gothic',sans-serif;max-width:1200px;margin:0 auto;
     padding:32px 20px;background:#fafafa;color:#222;line-height:1.6}
h1{font-size:1.5em;border-bottom:3px solid #4a6fa5;padding-bottom:8px}
.meta{color:#777;font-size:.9em;margin-bottom:24px}
.reel{background:#fff;border:1px solid #ddd;border-radius:8px;
      padding:16px;margin-bottom:20px}
.reel h2{font-size:1.05em;margin:0 0 6px}
.reel .info{font-size:.85em;color:#555;margin-bottom:10px}
.reel img{max-width:100%;border:1px solid #ccc}
.fail{background:#fff4f4;border-color:#e0b4b4}
.hint{font-size:.8em;color:#888;margin-top:6px}
a{color:#4a6fa5}
.ethics{background:#fffbe6;border:1px solid #e6d78a;border-radius:8px;
        padding:12px 16px;font-size:.85em;margin-bottom:24px}
"""


def load_log(log_path: str) -> dict:
    """scan_log.jsonl -> {naid: 최신 결과}. 이어하기와 보고서에 사용."""
    latest = {}
    if not os.path.exists(log_path):
        return latest
    with open(log_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
                latest[e["naid"]] = e
            except Exception:
                continue
    return latest


def write_report(outdir: str, log_path: str) -> str:
    """scan_log.jsonl 전체 -> report.html (몽타주+메타데이터 일람)."""
    entries = sorted(load_log(log_path).values(),
                     key=lambda e: str(e.get("lid", e["naid"])))
    ok = [e for e in entries if e.get("status") == "OK"]
    rows = []
    for e in entries:
        naid = e["naid"]
        lid = html.escape(str(e.get("lid", naid)))
        title = html.escape(str(e.get("title", "")))
        link = CATALOG_ID.format(naid=naid)
        if e.get("status") == "OK":
            info = (f'{e.get("duration_s", "?")}초 · {e.get("size_mb", "?")}MB · '
                    f'프레임 {e.get("frames", "?")}개 · 간격 {e.get("interval_s", "?")}초')
            rows.append(
                f'<div class="reel"><h2>{lid} — {title}</h2>'
                f'<div class="info">{info} · '
                f'<a href="{link}" target="_blank">NARA 카탈로그 (NAID {naid})</a></div>'
                f'<a href="{e["montage"]}" target="_blank">'
                f'<img src="{e["montage"]}" loading="lazy" alt="{lid}"></a>'
                f'<div class="hint">{html.escape(str(e.get("hint", "")))}'
                f'{" · " + html.escape(str(e.get("note"))) if e.get("note") else ""}'
                f'</div></div>')
        else:
            rows.append(
                f'<div class="reel fail"><h2>{lid} — {title}</h2>'
                f'<div class="info">상태: {html.escape(str(e.get("status")))}'
                f'{" — " + html.escape(str(e.get("error"))) if e.get("error") else ""} · '
                f'<a href="{link}" target="_blank">NAID {naid}</a></div></div>')

    page = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8">
<title>CBI 릴 판독 보고서</title><style>{REPORT_CSS}</style></head><body>
<h1>CBI 릴 원격 판독 보고서</h1>
<div class="meta">생성 {datetime.now().strftime("%Y-%m-%d %H:%M")} ·
전체 {len(entries)}릴 (판독 성공 {len(ok)}, 실패/미공개 {len(entries) - len(ok)})</div>
<div class="ethics"><b>윤리 고지</b> — {ETHICS}</div>
{"".join(rows)}
</body></html>"""
    path = os.path.join(outdir, "report.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path
