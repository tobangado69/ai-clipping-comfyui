from local_backend.prereq import check_ffmpeg, find_ffmpeg, has_subtitles

WITH = " ... subtitles        V->V       Render text subtitles onto input video"
WITHOUT = " ... scale            V->V       Scale the input video"


def test_has_subtitles_matches_whole_word_only():
    assert has_subtitles(WITH)
    assert not has_subtitles(WITHOUT)
    assert not has_subtitles(" ... nosubtitlesx  V->V")


def test_prefers_candidate_with_subtitles_over_path_default():
    filters = lambda f: WITH if "full" in f else WITHOUT
    got = find_ffmpeg({}, which=lambda n: "/usr/bin/ffmpeg", exists=lambda p: True, filters=filters)
    assert "ffmpeg-full" in got


def test_env_override_wins_when_it_qualifies():
    got = find_ffmpeg({"FFMPEG_PATH": "C:/ff/ffmpeg.exe"}, which=lambda n: "/usr/bin/ffmpeg", exists=lambda p: False, filters=lambda f: WITH)
    assert got == "C:/ff/ffmpeg.exe"


def test_falls_back_to_first_candidate_and_reports_missing_filter():
    ff, problems = check_ffmpeg({}, which=lambda n: "/usr/bin/ffmpeg", exists=lambda p: False, filters=lambda f: WITHOUT)
    assert ff == "/usr/bin/ffmpeg"
    assert len(problems) == 1 and "subtitles" in problems[0]


def test_no_ffmpeg_at_all():
    ff, problems = check_ffmpeg({}, which=lambda n: None, exists=lambda p: False, filters=lambda f: "")
    assert ff is None and "FFMPEG_PATH" in problems[0]


def test_unrunnable_binary_is_reported_not_raised():
    def boom(f):
        raise OSError("tidak ada izin")
    ff, problems = check_ffmpeg({"FFMPEG_PATH": "x"}, which=lambda n: None, exists=lambda p: False, filters=boom)
    assert ff == "x" and "tidak bisa dijalankan" in problems[0]
