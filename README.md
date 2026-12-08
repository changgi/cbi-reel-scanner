# cbi-reel-scanner

**NARA 필름 릴, 내려받지 않고 먼저 훑어봅니다** — 스트리밍 프레임 몽타주 판독기

**[소개·판독 콘솔](https://cbi.archives.ai.kr)** · MIT · Python 3.9+ · 외부 패키지 0

미국 국립기록관리청(NARA) 카탈로그의 릴 MP4를 통째로 내려받지 않고, ffmpeg가 URL을 직접 읽어
(스트리밍) N초 간격 프레임을 뽑아 **릴당 몽타주 1장**으로 저장합니다. 연구자는 몽타주만 훑어보고,
유력 릴만 짧은 간격·고해상도로 정밀 재판독하면 됩니다. 결과는 JSONL 로그와 **HTML 판독 보고서**로 남습니다.

2017년 김한상 연구원이 현지에서 수백 통을 영사기로 돌려야 했던 병목을, 원격 배치 처리로 대체하기
위한 도구입니다. 본 조사 라운드 11~13에서 실증한 방법을 자동화했습니다.

## 실증 사례

| 릴 | 결과 |
|---|---|
| 111-ADC-10455 "PUSH SOUTH" | 송산 '위안부' 영상 원 릴 특정 (NAID 24217) |
| 111-ADC-9708 "CONVOY WORLD WAR II IN CHINA" | 서울기록원 IT137 원 릴 특정 — 길이 593.8s ≈ 9:55 일치 (NAID 23473) |
| 111-ADC-10467 / 10404 (미치나) | 여성 장면 미검출 (부정적 실측) |

## 주요 기능

- **입력 3방식** — NAID 직접 / 111-ADC 번호(단건·목록) / ADC 번호 범위
- **ADC→NAID 정확 역조회** — 카탈로그 `q="111-ADC-{번호}"` 검색, 실패 시 NAID 근사 폴백
- **스트리밍 판독** — MP4 다운로드 없이 프레임 추출 (불안정 회선용 `--download`)
- **타임코드 번인** — 각 프레임 좌상단에 시각 표시, 셀 계산 없이 즉독
- **이어하기** — 같은 명령 재실행 시 실패·미처리 릴만 처리
- **장릴 보호** — 프레임 상한(기본 240) 초과 시 간격 자동 확대
- **HTML 판독 보고서** — 몽타주 + 메타데이터 + NARA 카탈로그 링크, 실패 릴은 사유 표시
- **외부 파이썬 패키지 없음** — 표준 라이브러리만 사용

## 설치

```bash
# 요구사항: Python 3.9+ · ffmpeg/ffprobe (PATH)
git clone https://github.com/changgi/cbi-reel-scanner
cd cbi-reel-scanner
pip install -e "."          # 또는 설치 없이: python src/cbi_reel_scanner/cli.py
reel-scan --help
```

ffmpeg: `winget install Gyan.FFmpeg` (Windows) · `brew install ffmpeg` (macOS) · `sudo apt install ffmpeg`

## 사용법

```bash
# ADC 번호 목록
reel-scan --adc 9705 9706 9707 9709 9710

# NAID 직접, 정밀 판독 (4초 간격, 480px)
reel-scan --naid 24217 --interval 4 --width 480

# ADC 범위 일괄 스크리닝 (10400~10470, 12초 간격)
reel-scan --adc-range 10400 10470 --interval 12
```

| 옵션 | 설명 | 기본 |
|---|---|---|
| `--naid N [N ...]` | NAID 직접 지정 | — |
| `--adc N [N ...]` | 111-ADC 번호 (NAID 자동 역조회) | — |
| `--adc-range FROM TO` | ADC 번호 범위 | — |
| `--interval` | 프레임 간격(초) | 8 |
| `--width` | 셀 가로(px) | 360 |
| `--max-frames` | 릴당 프레임 상한 | 240 |
| `--outdir` | 출력 폴더 | montages |
| `--download` | 스트리밍 대신 통째 수신 후 처리 | 끔 |
| `--no-resume` | 기존 OK 릴도 다시 판독 | 이어하기 켬 |
| `--no-timestamp` | 타임코드 번인 끄기 | 번인 켬 |
| `--sleep` | 릴 간 대기 초 | 2 |

### 출력물

```
montages/
├── 111-ADC-10455.jpg    # 릴당 몽타주 1장 (프레임 격자, 타임코드 번인)
├── 111-ADC-9708.jpg
├── scan_log.jsonl       # 릴별 판독 기록 (상태·길이·용량·간격·시각)
└── report.html          # 전 릴 연속 판독 보고서
```

- **셀 → 시각**: `((행−1)×열 + 열−1) × 간격`초 (번인이 켜져 있으면 눈으로 읽으면 됩니다)
- **`scan_log.jsonl`**: 한 줄 = 릴 하나. 이어하기의 기준.
- **`report.html`**: 성공 릴은 몽타주+메타데이터+카탈로그 링크, 실패 릴은 사유.

## 2단계 워크플로

```bash
# 1단계 — 광역 스크리닝
reel-scan --adc-range 10400 10470 --interval 12 --width 360 --outdir screen1

# 2단계 — 정밀 재판독 (유력 릴만)
reel-scan --naid 24217 23473 --interval 3 --width 640 --outdir precise --no-resume
```

## 저장소 구조

```
cbi-reel-scanner/
├── src/cbi_reel_scanner/
│   ├── cli.py       # reel-scan 진입점
│   ├── api.py       # NARA 프록시 API (NAID 조회·ADC 역조회·MP4 URL)
│   ├── media.py     # ffmpeg 처리 (길이·프레임·몽타주·폰트)
│   ├── scanner.py   # 릴 1건 오케스트레이션
│   └── report.py    # JSONL 로그 파싱, HTML 보고서
├── scripts/
│   ├── build_demo_data.py  # 합성 몽타주·보고서 표본
│   ├── make_brand_assets.py
│   └── quality_gate.py     # 품질 하네스
├── skills/          # reel-screening · archive-film-ethics
├── tests/           # pytest 14 (api·media·report)
└── docs/            # GitHub Pages 판독 콘솔
```

## 에이전트 스킬

| 스킬 | 하는 일 |
|---|---|
| [`reel-screening`](skills/reel-screening/SKILL.md) | 범위 설정 → 1차 스크리닝 → 정밀 재판독 → 판정 기록 |
| [`archive-film-ethics`](skills/archive-film-ethics/SKILL.md) | 민감 필름의 공개 등급(A/B/C)·익명화·맥락 표기 기준 |

## 품질 하네스

```bash
python3 scripts/quality_gate.py            # 전체
python3 scripts/quality_gate.py --quick    # 문서·구문만
```

| 게이트 | 검사 |
|---|---|
| G1 layout | 패키지·스킬·문서·몽타주 표본 |
| G2 syntax | 구문 |
| G3 tests | pytest 14 |
| G4 report | 합성 로그 → 실제 `write_report()` 실행, 윤리 문구·카탈로그 링크·실패 기록·HTML 이스케이프 |
| G5 docs | 페이지 규칙 + demo.json 정합 + 셀 타임코드 |
| G6 secrets | 평문 키 0건 |

## 트러블슈팅

| 증상 | 조치 |
|---|---|
| `ffmpeg를 PATH에서 찾을 수 없습니다` | 설치 후 터미널 재시작 |
| 레코드 조회 실패가 연속 | `--sleep 5`로 재실행 (이어하기로 실패분만) |
| 길이 판독·몽타주 실패 반복 | 회선 불안정 → `--download` |
| NAID 역조회 실패 | 카탈로그에서 직접 검색 후 `--naid` 지정 |
| 몽타주가 너무 큼/작음 | `--interval`·`--width` 조정 |
| 타임코드가 안 보임 | 시스템 폰트 미탐지 — 로그 note 확인, `--no-timestamp`로 끄고 공식 사용 |

## 윤리 고지

판독 대상에는 전쟁 피해자가 포함될 수 있습니다. 프레임·몽타주·보고서는 연구 목적 내부 검토용으로만
다루고, 공개·게재 시 소장기관 이용조건과 피해자 존엄 원칙(실명·이미지 취급 제한)을 준수하십시오.
NARA 카탈로그 API에는 예절 간격(`--sleep`)을 유지하십시오.

## 라이선스

MIT License · © 2026 송창기

<!-- handoff:start -->
## 이어서 분석 — 제품군 연계 (`hub-nav` · `?q=` · `?inspect=`)

이 사이트는 `hub/hub-nav.js`(제품군 **G1**)를 쓰고, 아래 형제 도구로 맥락을 넘긴다.
릴 프레임 판독 → 자막 4종 생성·검수.

| 도구 | 주소 | 넘기는 값 |
|---|---|---|
| whisper-subtitle-kit | https://whisper.archives.ai.kr/?inspect=qa | `?inspect=qa` |

받는 쪽 규칙은 같다 — `?q=<문구>`는 120자로 자르고 제어문자를 지운 뒤 화면에는 `textContent`로만 넣는다.
검색·필터가 있는 도구는 그 문구로 바로 좁히고, 없으면 「이어받은 질의」로만 남긴다.
`?inspect=<값>`은 그 도구의 특정 구역·샘플·실험실을 바로 연다.
<!-- handoff:end -->
