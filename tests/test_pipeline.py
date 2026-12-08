import os
import pytest
from local_backend.pipeline import run_local

W = [{"start": i * 0.5, "end": i * 0.5 + 0.4, "text": f"kata{i}."} for i in range(60)]
ANS = '[{"start":0,"end":20,"title":"t","score":80,"hook_sentence":"h","reason":"r"}]'


def fake(tmp_path, **kw):
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    rendered = []
    def r(ff, src, s, e, out, ass_text=None, workdir=None, crop=None):
        rendered.append((out, ass_text)); open(out, "wb").write(b"m")
    args = dict(_t=lambda *a, **k: W, _c=lambda *a, **k: ANS, _r=r, _ff=lambda: ("ffmpeg", []), _f=lambda *a: None, log=lambda *_: None)
    args.update(kw)
    return run_local(str(v), str(tmp_path / "out"), **args), rendered


def test_ok(tmp_path):
    clips, rendered = fake(tmp_path)
    assert clips[0]["clip_url"].endswith("clip_00001.mp4") and clips[0]["reframe"] == "center"
    assert rendered[0][1] and "Dialogue" in rendered[0][1]


def test_no_captions(tmp_path):
    _, rendered = fake(tmp_path, captions=False)
    assert rendered[0][1] is None


def test_empty_path():
    with pytest.raises(ValueError):
        run_local("  ", "o")


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_local(str(tmp_path / "no.mp4"), "o")


def test_ffmpeg_problem(tmp_path):
    with pytest.raises(RuntimeError, match="ffmpeg"):
        fake(tmp_path, _ff=lambda: (None, ["ffmpeg tidak ditemukan"]))


def test_all_rejected(tmp_path):
    with pytest.raises(RuntimeError, match="valid"):
        fake(tmp_path, _c=lambda *a, **k: "[]")


def test_face_crop_used_and_recorded(tmp_path):
    clips, _ = fake(tmp_path, _f=lambda *a: "crop=w=1:h=ih:x=0:y=0")
    assert clips[0]["reframe"] == "face"


def test_face_tracking_off_skips_detector(tmp_path):
    def boom(*a):
        raise AssertionError("detector dipanggil")
    clips, _ = fake(tmp_path, _f=boom, face_tracking=False)
    assert clips[0]["reframe"] == "center"
