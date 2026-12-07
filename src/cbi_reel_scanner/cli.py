"""reel-scan CLI 진입점.

사용 예:
  reel-scan --adc 9705 9706 9707 9709 9710
  reel-scan --naid 24217 --interval 4 --width 480
  reel-scan --adc-range 10400 10470 --interval 12

윤리 고지: 판독 대상에 전쟁 피해자가 포함될 수 있다. 프레임·몽타주는
연구 목적 내부 검토용으로만 다루고, 공개·게재 시 소장기관 이용조건과
피해자 존엄 원칙(실명·이미지 취급 제한)을 반드시 준수할 것.
"""

import argparse
import json
import os
import time
from datetime import datetime

from .api import resolve_adc
from .media import check_tools, find_font
from .report import load_log, write_report
from .scanner import scan_reel


def main():
    ap = argparse.ArgumentParser(
        prog="reel-scan", description="NARA 릴 원격 배치 판독기 v2")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--naid", type=int, nargs="+", help="NAID 직접 지정")
    g.add_argument("--adc", type=int, nargs="+",
                   help="111-ADC 번호 (q 검색으로 NAID 정확 역조회, 폴백: +13762±3)")
    g.add_argument("--adc-range", type=int, nargs=2, metavar=("FROM", "TO"))
    ap.add_argument("--interval", type=int, default=8, help="프레임 간격(초), 기본 8")
    ap.add_argument("--width", type=int, default=360, help="썸네일 가로(px), 기본 360")
    ap.add_argument("--max-frames", type=int, default=240,
                    help="릴당 프레임 상한, 초과 시 간격 자동 확대 (기본 240)")
    ap.add_argument("--outdir", default="montages")
    ap.add_argument("--download", action="store_true",
                    help="스트리밍 대신 통째 다운로드 후 처리(불안정 회선용)")
    ap.add_argument("--no-resume", action="store_true",
                    help="기존 OK 릴도 다시 판독 (기본은 이어하기)")
    ap.add_argument("--no-timestamp", action="store_true",
                    help="프레임 타임코드 번인 끄기")
    ap.add_argument("--sleep", type=float, default=2.0,
                    help="릴 간 대기 초 (프록시 예절 간격, 기본 2)")
    a = ap.parse_args()

    check_tools()
    os.makedirs(a.outdir, exist_ok=True)
    log_path = os.path.join(a.outdir, "scan_log.jsonl")
    font = None if a.no_timestamp else find_font()
    if not a.no_timestamp and not font:
        print("알림: 시스템 폰트를 찾지 못해 타임코드 번인 없이 진행합니다.")

    # 작업 목록 구성: (naid|None, adc|None)
    if a.adc:
        jobs = [(None, n) for n in a.adc]
    elif a.adc_range:
        jobs = [(None, n) for n in range(a.adc_range[0], a.adc_range[1] + 1)]
    else:
        jobs = [(n, None) for n in a.naid]

    done = {} if a.no_resume else {
        k: v for k, v in load_log(log_path).items() if v.get("status") == "OK"
        and os.path.exists(os.path.join(a.outdir, str(v.get("montage", ""))))}

    ok = fail = skip = 0
    try:
        with open(log_path, "a", encoding="utf-8") as log:
            for i, (naid, adc) in enumerate(jobs, 1):
                rec = None
                if adc is not None:
                    r = resolve_adc(adc)
                    if not r:
                        res = {"naid": None, "adc": adc, "lid": f"ADC-{adc}",
                               "status": "NAID 역조회 실패",
                               "ts": datetime.now().isoformat(timespec="seconds")}
                        print(f"[{i}/{len(jobs)}] ADC-{adc} | {res['status']}")
                        log.write(json.dumps(res, ensure_ascii=False) + "\n")
                        fail += 1
                        time.sleep(a.sleep)
                        continue
                    naid, rec = r

                if naid in done:            # 이어하기
                    print(f"[{i}/{len(jobs)}] {done[naid].get('lid', naid)} | 기존 OK, 스킵")
                    skip += 1
                    continue

                res = scan_reel(naid, rec, a.outdir, a.interval, a.width,
                                a.download, font, a.max_frames, adc)
                print(f"[{i}/{len(jobs)}]", res.get("lid", naid), "|",
                      res["status"], "|", str(res.get("title", ""))[:60])
                log.write(json.dumps(res, ensure_ascii=False) + "\n")
                log.flush()
                ok += res["status"] == "OK"
                fail += res["status"] != "OK"
                time.sleep(a.sleep)          # 프록시 예절 간격
    except KeyboardInterrupt:
        print("\n중단됨 — 지금까지의 결과는 로그에 저장되었고, "
              "같은 명령 재실행 시 이어서 진행합니다.")

    report = write_report(a.outdir, log_path)
    print(f"완료 — 성공 {ok} / 실패 {fail} / 스킵 {skip}")
    print(f"몽타주: {a.outdir} / 로그: {log_path}")
    print(f"판독 보고서: {report}  (브라우저로 여세요)")


if __name__ == "__main__":
    main()
