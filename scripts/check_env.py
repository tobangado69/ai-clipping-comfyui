"""Pemeriksa prasyarat backend lokal. Jalankan dengan Python milik ComfyUI:

    python scripts/check_env.py [--skip-model] [--skip-claude]

Tempel seluruh keluaran (blok di antara garis ===) bila melaporkan masalah.
"""
import argparse
import os
import platform
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from local_backend.prereq import CLAUDE_CMD, check_ffmpeg  # noqa: E402

OK, FAIL, SKIP, WARN = "OK", "GAGAL", "LEWAT", "PERINGATAN"


def check_system():
    return [(OK, "sistem", f"{platform.platform()} | Python {sys.version.split()[0]} | {sys.executable}")]


def check_ffmpeg_item():
    ff, problems = check_ffmpeg()
    if problems:
        return [(FAIL, "ffmpeg", problems[0])], ff
    ver = subprocess.run([ff, "-version"], capture_output=True, timeout=30).stdout.decode("utf-8", "replace").splitlines()[0]
    return [(OK, "ffmpeg", f"{ff} | {ver} | filter subtitles ada")], ff


def check_whisper(ff, skip_model):
    out = []
    try:
        import ctranslate2
        import faster_whisper
    except Exception as e:  # noqa: BLE001
        return [(FAIL, "faster-whisper", f"tidak bisa diimpor: {e}. Pasang: python -m pip install faster-whisper")]
    cuda = ctranslate2.get_cuda_device_count()
    out.append((OK, "faster-whisper", f"versi {faster_whisper.__version__} | ctranslate2 {ctranslate2.__version__} | perangkat CUDA terdeteksi: {cuda}"))
    if skip_model:
        return out + [(SKIP, "model whisper", "dilewati (--skip-model)")]
    if not ff:
        return out + [(SKIP, "model whisper", "butuh ffmpeg untuk membuat audio uji")]
    try:
        with tempfile.TemporaryDirectory() as d:
            wav = os.path.join(d, "t.wav")
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
                            "-ar", "16000", "-ac", "1", wav], check=True, timeout=60)
            device = "cuda" if cuda else "cpu"
            t0 = time.time()
            m = faster_whisper.WhisperModel("small", device=device, compute_type="float16" if cuda else "int8")
            t1 = time.time()
            # Beri array, bukan path: faster-whisper 1.2.1 mendecode path lewat av.open(metadata_errors=...) yang ditolak av >= 19.
            import wave

            import numpy as np
            with wave.open(wav) as w:
                audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            segs, info = m.transcribe(audio, word_timestamps=True)
            n = len(list(segs))
            out.append((OK, "model whisper", f"small di {device}: dimuat {t1 - t0:.1f}s, transkripsi 5s audio {time.time() - t1:.1f}s, {n} segmen (nada murni, jadi 0 itu wajar)"))
    except Exception as e:  # noqa: BLE001
        out.append((FAIL, "model whisper", f"{type(e).__name__}: {e}"))
    return out


def check_claude(skip):
    if skip:
        return [(SKIP, "claude", "dilewati (--skip-claude)")]
    from shutil import which
    exe = which("claude")
    if not exe:
        return [(FAIL, "claude", "CLI `claude` tidak ada di PATH. Hanya dibutuhkan untuk llm_provider=claude-cli.")]
    try:
        r = subprocess.run([exe] + CLAUDE_CMD[1:], input="Reply with ONLY this JSON array and nothing else: [1,2]",
                           capture_output=True, text=True, timeout=180, cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        return [(FAIL, "claude", "tidak menjawab dalam 180 detik (login? jendela tersembunyi menunggu input?)")]
    text = (r.stdout or "").strip()
    if r.returncode == 0 and text == "[1,2]":
        return [(OK, "claude", f"{exe} | {' '.join(CLAUDE_CMD[1:])} -> {text}")]
    return [(FAIL, "claude", f"kode {r.returncode}; keluaran: {text[:200]!r}; galat: {(r.stderr or '').strip()[:200]!r}")]


def check_opencv():
    try:
        import cv2
    except Exception as e:  # noqa: BLE001
        return [(FAIL, "opencv", f"tidak bisa diimpor: {e}")]
    base = getattr(getattr(cv2, "data", None), "haarcascades", None) or os.path.join(os.path.dirname(cv2.__file__), "data")
    xml = os.path.join(base, "haarcascade_frontalface_default.xml")
    haar = os.path.isfile(xml) and not cv2.CascadeClassifier(xml).empty()
    yunet = hasattr(cv2, "FaceDetectorYN")
    detail = f"versi {cv2.__version__} | Haar cascade bawaan: {'ada' if haar else 'TIDAK ADA'} | FaceDetectorYN (YuNet): {'ada' if yunet else 'tidak ada'}"
    if not haar and not yunet:
        return [(FAIL, "opencv", detail + " | reframe wajah tidak bisa dipakai")]
    return [(OK if haar else WARN, "opencv", detail)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-model", action="store_true", help="jangan unduh/muat model Whisper (~480 MB pertama kali)")
    ap.add_argument("--skip-claude", action="store_true")
    a = ap.parse_args()
    rows = check_system()
    ff_rows, ff = check_ffmpeg_item()
    rows += ff_rows + check_whisper(ff, a.skip_model) + check_claude(a.skip_claude) + check_opencv()
    print("=== check_env ===")
    for status, name, detail in rows:
        print(f"[{status}] {name}: {detail}")
    print("=== selesai ===")
    sys.exit(1 if any(s == FAIL for s, _, _ in rows) else 0)


if __name__ == "__main__":
    main()
