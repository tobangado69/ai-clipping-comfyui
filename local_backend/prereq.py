"""Pencarian dan pemeriksaan program luar (ffmpeg, claude)."""
import os
import re
import shutil
import subprocess

BREW_FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"  # keg-only di macOS: tidak masuk PATH


def has_subtitles(filters_output: str) -> bool:
    return re.search(r"\bsubtitles\b", filters_output) is not None


def _filters(ffmpeg: str) -> str:
    out = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, timeout=30)
    return out.stdout.decode("utf-8", errors="replace")


def find_ffmpeg(env=None, which=shutil.which, exists=os.path.exists, filters=_filters):
    """Kandidat berurutan: FFMPEG_PATH, PATH, ffmpeg-full Homebrew. Pilih yang punya filter subtitles;
    bila tak ada, kembalikan kandidat pertama supaya pesan galat menyebut biner yang dipakai."""
    env = os.environ if env is None else env
    cands = [c for c in (env.get("FFMPEG_PATH"), which("ffmpeg"), BREW_FFMPEG if exists(BREW_FFMPEG) else None) if c]
    for c in cands:
        try:
            if has_subtitles(filters(c)):
                return c
        except (OSError, subprocess.SubprocessError):
            continue
    return cands[0] if cands else None


def check_ffmpeg(env=None, which=shutil.which, exists=os.path.exists, filters=_filters):
    """Mengembalikan (path_atau_None, daftar_masalah)."""
    ff = find_ffmpeg(env, which, exists, filters)
    if not ff:
        return None, ["ffmpeg tidak ditemukan. Pasang ffmpeg (build 'full' yang memuat libass) dan taruh di PATH, atau set FFMPEG_PATH."]
    try:
        ok = has_subtitles(filters(ff))
    except (OSError, subprocess.SubprocessError) as e:
        return ff, [f"{ff} tidak bisa dijalankan: {e}"]
    if not ok:
        return ff, [f"{ff} tidak punya filter 'subtitles' (libass). Pakai build ffmpeg 'full' atau set FFMPEG_PATH ke yang memilikinya."]
    return ff, []


# Tanpa tool dan tanpa pengaturan/hook pengguna. Jangan tambahkan --bare: ia tidak membaca login langganan.
CLAUDE_CMD = ["claude", "-p", "--tools", "", "--setting-sources", ""]
