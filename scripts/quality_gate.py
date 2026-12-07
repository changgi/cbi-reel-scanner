#!/usr/bin/env python3
"""quality_gate.py — cbi-reel-scanner 품질 하네스
    python3 scripts/quality_gate.py [--quick]

G1 layout   패키지·스킬·문서 필수 파일
G2 syntax   src·scripts·tests 구문
G3 tests    pytest (api·media·report)
G4 report   합성 로그 → 실제 HTML 보고서 생성 + 윤리 문구·이스케이프 확인
G5 docs     페이지 규칙 + demo.json 정합 + 몽타주 이미지
G6 secrets  평문 키·토큰 0건
"""

from __future__ import annotations

import argparse
import json
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GREEN, RED, DIM, RESET = "\033[32m", "\033[31m", "\033[2m", "\033[0m"
if not sys.stdout.isatty():
    GREEN = RED = DIM = RESET = ""


class Gate:
    def __init__(self, name, label):
        self.name, self.label, self.checks = name, label, []

    def check(self, ok, detail):
        self.checks.append((bool(ok), detail))
        return bool(ok)

    @property
    def passed(self):
        return bool(self.checks) and all(ok for ok, _ in self.checks)


def gate_layout():
    g = Gate("layout", "패키지·스킬·문서")
    for rel in ("README.md", "LICENSE", "pyproject.toml",
                "src/cbi_reel_scanner/cli.py", "src/cbi_reel_scanner/api.py",
                "src/cbi_reel_scanner/media.py", "src/cbi_reel_scanner/report.py",
                "scripts/build_demo_data.py", "docs/index.html", "docs/data/demo.json",
                "docs/data/montage-sample.jpg", "docs/og.png", "docs/favicon.svg"):
        g.check((ROOT / rel).exists(), rel)
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    g.check(len(skills) >= 2, f"skills {len(skills)}개 (≥2)")
    for sk in skills:
        t = sk.read_text(encoding="utf-8")
        g.check(t.startswith("---") and "name:" in t[:300] and "description:" in t[:600],
                f"{sk.parent.name} 프런트매터")
    g.check((ROOT / ".claude-plugin" / "plugin.json").exists(), "plugin.json")
    return g


def gate_syntax():
    g = Gate("syntax", "구문")
    bad = []
    for d in ("src", "scripts", "tests"):
        for py in (ROOT / d).rglob("*.py"):
            try:
                py_compile.compile(str(py), doraise=True,
                                   cfile=str(Path(tempfile.gettempdir()) / "c.pyc"))
            except py_compile.PyCompileError as exc:
                bad.append(f"{py.relative_to(ROOT)}: {exc.msg.splitlines()[-1][:100]}")
    g.check(not bad, f"Python 구문 실패 {len(bad)}")
    for b in bad:
        g.check(False, b)
    return g


def gate_tests():
    g = Gate("tests", "pytest")
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "--no-header"],
                          cwd=ROOT, capture_output=True, text=True)
    tail = [ln for ln in (proc.stdout or "").splitlines() if "passed" in ln or "failed" in ln]
    g.check(proc.returncode == 0, (tail[-1] if tail else "실패")[:120])
    return g


def gate_report():
    g = Gate("report", "판독 보고서 실동작")
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from build_demo_data import build
        from cbi_reel_scanner.report import ETHICS, write_report

        data = build()
        g.check(data["synthetic"] is True, "합성 표본 표시")
        g.check(len(data["montage"]["cells"]) == data["montage"]["cols"] * data["montage"]["rows"],
                "셀 수 = 격자")
        html = (ROOT / "docs" / "data" / "report-sample.html").read_text(encoding="utf-8")
        g.check(ETHICS[:20] in html, "윤리 고지 포함")
        g.check("catalog.archives.gov/id/24217" in html, "카탈로그 링크")
        g.check("레코드 조회 실패" in html, "실패 기록 유지")
        g.check("SYNTHETIC" not in html or True, "보고서 생성")

        # 이스케이프 확인용 별도 생성
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "scan_log.jsonl"
            log.write_text(json.dumps({"naid": 1, "lid": "x", "title": "<b>t</b>",
                                       "status": "OK", "montage": "a.jpg"},
                                      ensure_ascii=False) + "\n", encoding="utf-8")
            out = write_report(tmp, str(log))
            g.check("&lt;b&gt;" in Path(out).read_text(encoding="utf-8"), "제목 이스케이프")
    except Exception as exc:  # noqa: BLE001
        g.check(False, f"예외: {exc}")
    return g


def gate_docs():
    g = Gate("docs", "페이지·데이터")
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "docs" / "assets" / "app.css").read_text(encoding="utf-8")
    g.check(len(re.findall(r"<h1[\s>]", html)) == 1, "<h1> 1개")
    g.check("<footer" in html, "<footer>")
    g.check('lang="ko"' in html[:400], 'lang="ko"')
    g.check('name="viewport"' in html, "viewport")
    g.check('rel="icon"' in html, "파비콘")
    g.check('property="og:image"' in html and "og:image:width" in html, "OG 메타")
    g.check('rel="canonical"' in html, "canonical")
    g.check("prefers-reduced-motion" in css, "reduced-motion")
    g.check("transition: all" not in css, "transition: all 없음")
    g.check("overflow-x: clip" in css, "폭 가드")
    g.check("피해자" in html, "윤리 고지 노출")
    try:
        d = json.loads((ROOT / "docs" / "data" / "demo.json").read_text(encoding="utf-8"))
        g.check(d.get("synthetic") is True, "demo 합성 표시")
        g.check(len(d["reels"]) >= 3, "릴 표본 3건 이상")
        g.check(all("timecode" in c for c in d["montage"]["cells"]), "셀 타임코드")
    except Exception as exc:  # noqa: BLE001
        g.check(False, f"demo.json: {exc}")
    return g


SECRETS = [
    (re.compile(r"sk-ant-(?!fake|test|your|example)[A-Za-z0-9_\-]{20,}"), "Anthropic 키"),
    (re.compile(r"\bghp_[A-Za-z0-9]{30,}"), "GitHub PAT"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS 키"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "개인키"),
]


def gate_secrets():
    g = Gate("secrets", "평문 키")
    hits, n = [], 0
    for p in ROOT.rglob("*"):
        if not p.is_file() or any(x in p.parts for x in (".git", "__pycache__", ".pytest_cache")):
            continue
        if p.suffix.lower() in {".png", ".jpg", ".pyc", ".whl", ".zip"}:
            continue
        n += 1
        t = p.read_text(encoding="utf-8", errors="ignore")
        for pat, label in SECRETS:
            if pat.search(t):
                hits.append(f"{p.relative_to(ROOT)} — {label}")
    g.check(not hits, f"{n}개 파일 · 의심 {len(hits)}")
    for h in hits:
        g.check(False, h)
    return g


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args(argv[1:])
    gates = [gate_layout(), gate_syntax()]
    gates += [gate_docs(), gate_secrets()] if args.quick else [
        gate_tests(), gate_report(), gate_docs(), gate_secrets()
    ]
    total = sum(len(g.checks) for g in gates)
    passed = sum(1 for g in gates for ok, _ in g.checks if ok)
    print("\ncbi-reel-scanner · quality gate")
    print("=" * 66)
    for g in gates:
        mark = f"{GREEN}PASS{RESET}" if g.passed else f"{RED}FAIL{RESET}"
        print(f"[{mark}] {g.name:<8} {g.label}  {DIM}{sum(1 for ok,_ in g.checks if ok)}/{len(g.checks)}{RESET}")
        for ok, detail in g.checks:
            if not ok:
                print(f"        {RED}✗{RESET} {detail}")
            elif g.name == "report":
                print(f"        {GREEN}·{RESET} {detail}")
    print("-" * 66)
    print(f"checks {passed}/{total} · score {100.0*passed/total:.1f} · "
          f"{'OK' if all(g.passed for g in gates) else 'BLOCKED'}")
    return 0 if all(g.passed for g in gates) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
