"""Orkestrasi backend lokal: video -> transkrip -> LLM -> klip 9:16. Tanpa impor ComfyUI."""
import os
import tempfile

from . import captions as cap, llm, parse, prereq, prompt, reframe, render, transcribe
from .lines import to_lines


def run_local(video_path, out_dir, num_clips=3, provider="claude-cli", model=None, whisper="small",
              captions=True, face_tracking=True, log=print, _t=transcribe.transcribe, _c=llm.complete, _r=render.render_clip, _f=reframe.face_crop, _ff=prereq.check_ffmpeg):
    video_path = (video_path or "").strip()
    if not video_path:
        raise ValueError("backend lokal butuh `video_path` (file di komputer ini).")
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video tidak ditemukan: {video_path}")
    ffmpeg, problems = _ff()
    # subtitles hanya wajib bila caption diminta
    if problems and (captions or not ffmpeg or "subtitles" not in problems[0]):
        raise RuntimeError("; ".join(problems))
    with tempfile.TemporaryDirectory() as work:
        log("[AI Clipping/local] transkripsi...")
        words = _t(ffmpeg, video_path, work, model=whisper)
        lines = to_lines(words)
        log(f"[AI Clipping/local] {len(words)} kata, minta {provider} memilih {num_clips} momen...")
        answer = _c(provider, prompt.build_prompt(lines, num_clips), model or None)
        picks = parse.parse_clips(answer, lines, num_clips)
        if not picks:
            raise RuntimeError("LLM tidak menghasilkan klip yang valid (semua ditolak validasi).")
        clips = []
        for p in picks:
            out = render.next_output_path(out_dir)
            ass = cap.build_ass(words, p["start_time"], p["end_time"]) if captions else None
            log(f"[AI Clipping/local] render {os.path.basename(out)} ({p['start_time']:.1f}-{p['end_time']:.1f}s)")
            crop = _f(video_path, p["start_time"], p["end_time"]) if face_tracking else None
            kw = {"crop": crop} if crop else {}
            _r(ffmpeg, video_path, p["start_time"], p["end_time"], out, ass_text=ass, workdir=work, **kw)
            clips.append({**p, "clip_url": out, "reframe": "face" if crop else "center"})
    return clips
