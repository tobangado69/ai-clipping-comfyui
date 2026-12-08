import pytest

from local_backend.captions import DEFAULT_STYLE, ass_color, ass_time, build_ass, validate_style


def events(ass):
    return [l for l in ass.split("\n") if l.startswith("Dialogue")]


def test_ass_time_and_color():
    assert [ass_time(0), ass_time(59.999), ass_time(3661.5), ass_time(-1)] == ["0:00:00.00", "0:01:00.00", "1:01:01.50", "0:00:00.00"]
    assert ass_color("#FFE600") == "&H00E6FF&"


def test_edge_words_are_kept_with_clamped_times_and_outside_words_dropped():
    words = [{"start": 9.5, "end": 10.5, "text": "awal"}, {"start": 11, "end": 12, "text": "tengah"},
             {"start": 13.5, "end": 14.5, "text": "akhir"}, {"start": 20, "end": 21, "text": "luar"}]
    ev = events(build_ass(words, 10, 14))
    assert len(ev) == 3
    assert "Dialogue: 0,0:00:00.00," in ev[0]
    assert "0:00:04.00,D," in ev[-1]
    assert "LUAR" not in "".join(ev)


def test_groups_of_three_with_active_word_highlighted():
    words = [{"start": i, "end": i + 0.5, "text": f"k{i}"} for i in range(4)]
    ev = events(build_ass(words, 0, 10))
    assert len(ev) == 4  # satu event per kata
    assert "{\\c&H00E6FF&}K0{\\c&HFFFFFF&} K1 K2" in ev[0]
    assert ev[3].endswith("{\\c&H00E6FF&}K3{\\c&HFFFFFF&}")  # kelompok baru berisi satu kata


def test_ass_control_characters_in_text_are_removed():
    ev = events(build_ass([{"start": 0, "end": 1, "text": "a{\\b1}b\nc"}], 0, 2))
    assert "{\\b1}" not in ev[0] and "\n" not in ev[0].split("D,", 1)[1]


def test_style_validation():
    assert validate_style({"size": "100", "color": "#00ff00", "asing": 1})["size"] == 100
    assert "asing" not in validate_style({"asing": 1})
    for bad in ({"size": 5}, {"size": "abc"}, {"margin_v": 5000}, {"color": "red"}, {"font": "A,B"}, {"font": "x\nStyle:"}, {"uppercase": "ya"}):
        with pytest.raises(ValueError):
            validate_style(bad)


def test_style_values_reach_the_ass_header():
    ass = build_ass([{"start": 0, "end": 1, "text": "a"}], 0, 1, {"font": "Impact", "size": 70, "margin_v": 700})
    assert "Style: D,Impact,70," in ass and ",60,60,700" in ass
    assert DEFAULT_STYLE["margin_v"] == 440
