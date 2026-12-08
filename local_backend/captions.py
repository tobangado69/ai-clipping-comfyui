"""Kata bertimestamp -> file ASS dengan highlight kata aktif."""
import re

DEFAULT_STYLE = {"font": "Arial Black", "size": 84, "color": "#FFFFFF", "highlight": "#FFE600", "uppercase": True, "margin_v": 440}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_FONT = re.compile(r"^[\w \-]{1,60}$")


def validate_style(style=None, base=None):
    """Gaya bisa datang dari widget; validasi di batas ini. Kunci asing diabaikan."""
    s = dict(base or DEFAULT_STYLE)
    for k, v in (style or {}).items():
        if k == "font":
            if not isinstance(v, str) or not _FONT.match(v):
                raise ValueError("font: huruf, angka, spasi, - dan _ (maks 60)")
            s[k] = v
        elif k in ("size", "margin_v"):
            lo, hi = (20, 200) if k == "size" else (0, 900)
            try:
                n = float(v)
            except (TypeError, ValueError):
                raise ValueError(f"{k}: angka {lo}-{hi}") from None
            if not lo <= n <= hi:
                raise ValueError(f"{k}: angka {lo}-{hi}")
            s[k] = round(n)
        elif k in ("color", "highlight"):
            if not isinstance(v, str) or not _HEX.match(v):
                raise ValueError(f"{k}: warna #RRGGBB")
            s[k] = v
        elif k == "uppercase":
            if not isinstance(v, bool):
                raise ValueError("uppercase: true/false")
            s[k] = v
    return s


def ass_color(hexcolor):  # ASS memakai &HBBGGRR&
    h = hexcolor.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def ass_time(t):
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def build_ass(words, start, end, style=None):
    st = validate_style(style)
    # kata yang terpotong batas klip tetap tampil; waktunya dijepit ke rentang klip
    inside = [{**w, "start": max(w["start"], start), "end": min(w["end"], end)} for w in words if w["end"] > start and w["start"] < end]
    groups = []
    for w in inside:
        if groups and len(groups[-1]) < 3 and w["start"] - groups[-1][-1]["end"] < 0.7:
            groups[-1].append(w)
        else:
            groups.append([w])

    def clean(t):  # buang karakter yang bermakna bagi ASS
        t = re.sub(r"[{}\\\r\n]", "", t)
        return t.upper() if st["uppercase"] else t

    base, hi = ass_color(st["color"]), ass_color(st["highlight"])
    events = []
    for g in groups:
        for i, w in enumerate(g):
            until = g[i + 1]["start"] if i + 1 < len(g) else w["end"]
            text = " ".join(f"{{\\c{hi}}}{clean(x['text'])}{{\\c{base}}}" if j == i else clean(x["text"]) for j, x in enumerate(g))
            events.append(f"Dialogue: 0,{ass_time(w['start'] - start)},{ass_time(until - start)},D,{text}")
    primary = "&H00" + base[2:-1]
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: D,{st['font']},{st['size']},{primary},&H00000000,&H80000000,1,1,7,2,2,60,60,{st['margin_v']}

[Events]
Format: Layer, Start, End, Style, Text
""" + "\n".join(events) + "\n"
