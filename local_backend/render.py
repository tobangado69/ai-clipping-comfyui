"""Render satu klip 9:16 dengan ffmpeg: crop, skala 1080x1920, caption ASS."""
import os


from .llm import run

CROP_CENTER = "crop='min(iw,ih*9/16)':'min(ih,iw*16/9)'"


def build_cmd(ffmpeg, source, start, end, out, ass_name=None, crop=CROP_CENTER):
    """ass_name: nama file saja; ffmpeg dijalankan dengan cwd di foldernya, sehingga path Windows (C:\\...) tidak perlu di-escape di filtergraph."""
    vf = f"{crop},scale=1080:1920" + (f",subtitles={ass_name}" if ass_name else "")
    return [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start), "-to", str(end), "-i", source, "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", out]


def next_output_path(out_dir, prefix="clip"):
    os.makedirs(out_dir, exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(out_dir, f"{prefix}_{n:05d}.mp4")):
        n += 1
    return os.path.join(out_dir, f"{prefix}_{n:05d}.mp4")


def render_clip(ffmpeg, source, start, end, out_path, ass_text=None, workdir=None, crop=CROP_CENTER, timeout=30 * 60):
    if not os.path.isfile(source):
        raise FileNotFoundError(f"Video tidak ditemukan: {source}")
    out_path = os.path.abspath(out_path)
    if ass_text is None:
        run(build_cmd(ffmpeg, source, start, end, out_path, crop=crop), timeout=timeout)
        return out_path
    cwd = workdir or os.path.dirname(out_path)
    ass_name = f"{os.path.splitext(os.path.basename(out_path))[0]}.ass"
    ass_path = os.path.join(cwd, ass_name)
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_text)
    try:
        run(build_cmd(ffmpeg, os.path.abspath(source), start, end, out_path, ass_name, crop), timeout=timeout, cwd=cwd)
    finally:
        os.remove(ass_path)
    return out_path
