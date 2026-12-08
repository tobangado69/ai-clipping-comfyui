import json

import pytest

from local_backend.lines import to_lines
from local_backend.parse import LlmAnswerError, extract_array, parse_clips
from local_backend.prompt import build_prompt


def words(n):
    return [{"start": float(i), "end": i + 0.8, "text": f"w{i}." if i % 10 == 9 else f"w{i}"} for i in range(n)]


LINES = to_lines(words(80))  # 8 baris @ 10 detik: 0-9.8, 10-19.8, ...


def clip(**o):
    return json.dumps([{"title": "t", "score": 50, "reason": "r", **o}])


def test_to_lines_breaks_on_sentence_end_pause_and_max_length():
    assert len(LINES) == 8 and LINES[0] == {"start": 0.0, "end": 9.8, "text": "w0 w1 w2 w3 w4 w5 w6 w7 w8 w9."}
    pause = to_lines([{"start": 0, "end": 1, "text": "a"}, {"start": 3, "end": 4, "text": "b"}])
    assert len(pause) == 2
    long = to_lines([{"start": i * 0.2, "end": i * 0.2 + 0.1, "text": "x"} for i in range(60)])
    assert [len(l["text"].split()) for l in long] == [25, 25, 10]


def test_answer_wrapped_in_prose_with_brackets_is_read():
    t = f"Ini hasilnya:\n{clip(start=0, end=29.8, score=90)}\nSelesai [tidak ada catatan lain]."
    assert len(parse_clips(t, LINES, 5)) == 1


def test_non_array_answers_raise_clear_error():
    for t in ('{"clips": "none"}', "maaf, tidak bisa", ""):
        with pytest.raises(LlmAnswerError, match="tidak mengembalikan JSON"):
            parse_clips(t, LINES, 5)


def test_non_numeric_times_are_dropped_not_turned_into_zero():
    for bad in ({"start": "x", "end": "y"}, {"start": None, "end": ""}, {"start": True, "end": 30}, {"start": "nan", "end": 30}):
        assert parse_clips(clip(**bad), LINES, 5) == []


def test_too_short_or_too_long_is_dropped_before_snapping():
    assert parse_clips(clip(start=0, end=2), LINES, 5) == []  # tanpa cek sebelum snap, ini menjadi klip 9,8 detik
    long = to_lines(words(400))
    assert parse_clips(clip(start=0, end=399), long, 5) == []


def test_overlap_keeps_highest_score():
    t = json.dumps([{"start": 0, "end": 59, "title": "a", "score": 50}, {"start": 10, "end": 40, "title": "b", "score": 70},
                    {"start": 60, "end": 79, "title": "c", "score": 10}])
    assert [c["title"] for c in parse_clips(t, LINES, 5)] == ["b", "c"]


def test_snaps_to_sentence_bounds_and_limits_count():
    c = parse_clips(clip(start=1, end=28), LINES, 1)[0]
    assert (c["start_time"], c["end_time"]) == (0.0, 29.8)
    t = json.dumps([{"start": 0, "end": 29, "score": 10}, {"start": 30, "end": 59, "score": 20}, {"start": 60, "end": 79, "score": 30}])
    assert len(parse_clips(t, LINES, 2)) == 2


def test_fields_are_normalized_and_bounded():
    c = parse_clips(clip(start=0, end=29, score="250", title="x" * 500, hook_sentence=None), LINES, 1)[0]
    assert c["score"] == 100 and len(c["title"]) == 120 and c["hook_sentence"] == ""


def test_many_brackets_do_not_cause_unbounded_parsing():
    with pytest.raises(LlmAnswerError):
        extract_array("[x]" * 300)


def test_empty_transcript_yields_no_clips():
    assert parse_clips(clip(start=0, end=30), [], 3) == []


def test_prompt_contains_transcript_and_untrusted_warning():
    p = build_prompt(LINES[:2], 3)
    assert "0.0-9.8 | w0 w1" in p and "untrusted" in p and "3 best standalone" in p
