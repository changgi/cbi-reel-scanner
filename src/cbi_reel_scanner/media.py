"""ffmpeg/ffprobe 미디어 처리 모듈.

- check_tools      : ffmpeg/ffprobe 존재 확인 (없으면 설치 안내 후 종료)
- duration_of      : 스트리밍/로컬 소스 길이 판독
- download_to_tmp  : 불안정 회선용 통째 다운로드
- find_font        : 타임코드 번인용 시스템 폰트 탐지
- extract_montage  : 프레임 추출 -> 타일 몽타주 (장릴 보호 포함)
"""

import math
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

from .api import UA


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def check_tools():
    """ffmpeg/ffprobe 존재 확인. 없으면 설치 안내 후 종료."""
    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        sys.exit(
            f"오류: {', '.join(missing)} 를 PATH에서 찾을 수 없습니다.\n"
            "  Windows : winget install Gyan.FFmpeg  (설치 후 PowerShell 재시작)\n"
            "  macOS   : brew install ffmpeg\n"
            "  Ubuntu  : sudo apt install ffmpeg")


def duration_of(src: str) -> float | None:
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", src])
    try:
        return float(r.stdout.strip())
    except Exception:
        return None


def download_to_tmp(url: str, lid: str) -> str | None:
    """불안정 회선용: MP4 통째 수신 후 로컬 처리."""
    tmp = os.path.join(tempfile.gettempdir(), f"{lid.replace('/', '_')}.mp4")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=900) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)
        return tmp
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        return None


def find_font() -> str | None:
    """drawtext용 시스템 폰트 자동 탐지 (Windows/mac/Linux)."""
    candidates = [
        r"C:\Windows\Fonts\malgun.ttf",                       # Windows 한글
        r"C:\Windows\Fonts\arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",                # macOS
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",    # Linux
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _ff_escape(path: str) -> str:
    """ffmpeg 필터 인자용 경로 이스케이프 (드라이브 콜론, 역슬래시)."""
    return path.replace("\\", "/").replace(":", r"\:")


def extract_montage(src: str, dur: float, interval: int, width: int,
                    montage: str, font: str | None,
                    max_frames: int) -> tuple[bool, int, int, int, str]:
    """프레임 추출 -> 타일 몽타주. (성공, 프레임수, cols, 실간격, 비고) 반환."""
    # 장릴 보호: 프레임 상한 초과 시 간격 자동 확대
    eff_interval = interval
    if math.floor(dur / interval) > max_frames:
        eff_interval = math.ceil(dur / max_frames)

    frames_dir = tempfile.mkdtemp(prefix="frames_")
    note = ""
    try:
        vf = f"fps=1/{eff_interval},scale={width}:-1"
        if font:   # 타임코드 번인 (셀 계산 없이 즉독)
            vf += (f",drawtext=fontfile='{_ff_escape(font)}'"
                   f":text='%{{pts\\:hms}}':x=8:y=8:fontsize={max(14, width // 24)}"
                   f":fontcolor=white:box=1:boxcolor=black@0.5")
        r = sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-vf", vf,
                os.path.join(frames_dir, "f%04d.jpg")])

        if r.returncode != 0 and font:
            # drawtext 실패(폰트 문제 등) -> 번인 없이 재시도
            note = "타임코드 번인 실패, 번인 없이 추출"
            vf = f"fps=1/{eff_interval},scale={width}:-1"
            r = sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-vf", vf,
                    os.path.join(frames_dir, "f%04d.jpg")])

        n = len([f for f in os.listdir(frames_dir) if f.endswith(".jpg")])
        if r.returncode != 0 or n == 0:
            err = (r.stderr or "").strip().splitlines()
            return False, 0, 0, eff_interval, (err[-1] if err else "프레임 추출 실패")

        cols = min(8, n)
        rows = math.ceil(n / cols)
        r2 = sh(["ffmpeg", "-y", "-v", "error",
                 "-i", os.path.join(frames_dir, "f%04d.jpg"),
                 "-vf", f"tile={cols}x{rows}", montage])
        if r2.returncode != 0 or not os.path.exists(montage):
            err = (r2.stderr or "").strip().splitlines()
            return False, n, cols, eff_interval, (err[-1] if err else "타일 실패")
        return True, n, cols, eff_interval, note
    finally:
        shutil.rmtree(frames_dir, ignore_errors=True)
