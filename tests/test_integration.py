"""Uji dengan program sungguhan (ffmpeg, faster-whisper, `say` di macOS). Dilewati bila tidak tersedia."""
import re
import shutil
import subprocess

import pytest

from local_backend.captions import build_ass
from local_backend.lines import to_lines
from local_backend.prereq import check_ffmpeg
from local_backend.render import render_clip
from local_backend.transcribe import transcribe

FFMPEG, PROBLEMS = check_ffmpeg()
need = pytest.mark.skipif(bool(PROBLEMS) or not shutil.which("say"), reason="butuh ffmpeg dengan libass dan `say` (macOS)")

TEXT = ("Hari ini saya ingin membahas mengapa video pendek sangat efektif. Tiga detik pertama menentukan segalanya. "
        "Kalau pembukanya lemah, orang akan langsung menggulir layar. Karena itu mulailah dengan hasil akhir.")


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    d = tmp_path_factory.mktemp("media")
    subprocess.run(["say", "-v", "Damayanti", "-o", str(d / "t.aiff"), TEXT], check=True)
    out = d / "src.mp4"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=60",
                    "-i", str(d / "t.aiff"), "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)], check=True)
    return out


@need
def test_transcribe_gives_monotonic_word_times_and_removes_temp_audio(video, tmp_path):
    words = transcribe(FFMPEG, str(video), str(tmp_path), model="small")
    assert len(words) >= 20
    assert all(a["start"] <= b["start"] + 1e-6 for a, b in zip(words, words[1:]))
    assert all(w["end"] >= w["start"] for w in words)
    assert "video" in " ".join(w["text"].lower() for w in words)
    assert not (tmp_path / "audio.wav").exists()
    assert to_lines(words)


@need
def test_render_gives_1080x1920_with_captions_and_cleans_ass(video, tmp_path):
    words = transcribe(FFMPEG, str(video), str(tmp_path), model="small")
    start, end = 1.0, 9.0
    out = render_clip(FFMPEG, str(video), start, end, str(tmp_path / "clip_00001.mp4"), ass_text=build_ass(words, start, end), workdir=str(tmp_path))
    info = subprocess.run([FFMPEG, "-hide_banner", "-i", out], capture_output=True, text=True).stderr
    assert "1080x1920" in info
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    seconds = int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3])
    assert abs(seconds - (end - start)) < 0.5
    assert not list(tmp_path.glob("*.ass"))
    shutil.copy(out, tmp_path / "keep.mp4")  # untuk pemeriksaan frame manual
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", "3", "-i", out, "-frames:v", "1", "/tmp/clip_frame.png"], check=True)


@need
def test_render_reports_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        render_clip(FFMPEG, str(tmp_path / "tidak-ada.mp4"), 0, 5, str(tmp_path / "o.mp4"))
