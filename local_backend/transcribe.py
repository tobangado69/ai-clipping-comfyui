"""Video -> kata bertimestamp, dengan ffmpeg dan faster-whisper."""
import os
import wave

from .llm import run  # run() tanpa shell, dengan batas waktu dan galat bermakna

_MODELS = {}


def extract_audio(ffmpeg, video, wav_path, timeout=30 * 60):
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-vn", "-ar", "16000", "-ac", "1",
         "-c:a", "pcm_s16le", wav_path], timeout=timeout)


def read_wav(path):
    """WAV 16-bit mono -> array float32. faster-whisper diberi array, bukan path: versi 1.2.1 mendecode path lewat
    av.open(metadata_errors=...) yang ditolak av >= 19."""
    import numpy as np
    with wave.open(path) as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise RuntimeError("audio harus WAV 16-bit mono")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def _model(name):
    if name not in _MODELS:
        import ctranslate2
        from faster_whisper import WhisperModel
        cuda = ctranslate2.get_cuda_device_count() > 0
        _MODELS[name] = WhisperModel(name, device="cuda" if cuda else "cpu", compute_type="float16" if cuda else "int8")
    return _MODELS[name]


def words_from_segments(segments):
    out = []
    for seg in segments:
        for w in seg.words or []:
            text = w.word.strip()
            if text:
                out.append({"start": float(w.start), "end": float(w.end), "text": text})
    return out


def transcribe(ffmpeg, video, workdir, model="small", language=None):
    wav = os.path.join(workdir, "audio.wav")
    try:
        extract_audio(ffmpeg, video, wav)
        audio = read_wav(wav)
    finally:
        if os.path.exists(wav):
            os.remove(wav)  # sekitar 115 MB per jam video, tidak dipakai lagi
    segments, _info = _model(model).transcribe(audio, word_timestamps=True, vad_filter=True, language=language)
    words = words_from_segments(segments)
    if not words:
        raise RuntimeError("Tidak ada ucapan yang terdeteksi di video")
    return words
