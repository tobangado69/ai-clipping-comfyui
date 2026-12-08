"""Kata bertimestamp -> baris kalimat."""
import re

MAX_WORDS_PER_LINE = 25
PAUSE = 0.8  # detik; jeda sepanjang ini memutus baris


def to_lines(words):
    """words: [{'start','end','text'}] terurut waktu -> [{'start','end','text'}]."""
    lines, cur = [], []

    def flush():
        nonlocal cur
        if cur:
            lines.append({"start": cur[0]["start"], "end": cur[-1]["end"], "text": " ".join(w["text"] for w in cur)})
        cur = []

    for w in words:
        if cur and w["start"] - cur[-1]["end"] > PAUSE:
            flush()
        cur.append(w)
        if re.search(r"[.!?]$", w["text"]) or len(cur) >= MAX_WORDS_PER_LINE:
            flush()
    flush()
    return lines
