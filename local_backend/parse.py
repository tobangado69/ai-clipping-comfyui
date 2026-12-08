"""Jawaban LLM -> daftar klip yang tervalidasi. Jawaban LLM adalah data tak tepercaya."""
import json
import math
import re

MIN_CLIP = 5.0
MAX_CLIP = 180.0
MAX_PARSE_TRIES = 500  # shortcut: cukup untuk jawaban normal; naikkan bila jawaban memuat ratusan kurung siku


class LlmAnswerError(RuntimeError):
    pass


def extract_array(text):
    """LLM kadang menambah teks (dan kurung siku) di sekitar array: coba tiap pasangan [ ... ] sampai ada yang valid."""
    opens = [m.start() for m in re.finditer(r"\[", text)]
    closes = [m.start() for m in re.finditer(r"\]", text)][::-1]
    tries = 0
    for o in opens:
        for c in closes:
            if c < o:
                break
            tries += 1
            if tries > MAX_PARSE_TRIES:
                raise LlmAnswerError(f"LLM tidak mengembalikan JSON: {text[:200]!r}")
            try:
                v = json.loads(text[o:c + 1])
            except ValueError:
                continue
            if isinstance(v, list):
                return v
    raise LlmAnswerError(f"LLM tidak mengembalikan JSON: {text[:200]!r}")


def _num(x):
    """Angka, atau None. Teks kosong, None, bool, NaN dan tak-hingga bukan angka."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    elif isinstance(x, str) and x.strip():
        try:
            v = float(x)
        except ValueError:
            return None
    else:
        return None
    return v if math.isfinite(v) else None


def _nearest(xs, t):
    return min(xs, key=lambda x: abs(x - t))


def parse_clips(text, lines, count):
    if not lines:
        return []
    starts, ends = [l["start"] for l in lines], [l["end"] for l in lines]
    cands = []
    for c in extract_array(text):
        if not isinstance(c, dict):
            continue
        s, e = _num(c.get("start")), _num(c.get("end"))
        # diukur sebelum snap, supaya permintaan 2 detik tidak "diselamatkan" menjadi 10 detik
        if s is None or e is None or not MIN_CLIP <= e - s <= MAX_CLIP:
            continue
        s, e = _nearest(starts, s), _nearest(ends, e)  # snap ke batas kalimat supaya kata tidak terpotong
        if not MIN_CLIP <= e - s <= MAX_CLIP:
            continue
        score = _num(c.get("score"))
        cands.append({
            "start_time": s, "end_time": e,
            "title": str(c.get("title") or "Tanpa judul")[:120],
            "score": max(0, min(100, round(score))) if score is not None else 0,
            "hook_sentence": str(c.get("hook_sentence") or "")[:200],
            "reason": str(c.get("reason") or "")[:300],
        })
    cands.sort(key=lambda c: -c["score"])
    kept = []  # dari klip yang tumpang-tindih hanya yang berskor tertinggi bertahan
    for c in cands:
        if not any(c["start_time"] < k["end_time"] and k["start_time"] < c["end_time"] for k in kept):
            kept.append(c)
    return kept[:count]
