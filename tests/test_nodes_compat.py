"""Kompatibilitas mundur node. torch distub karena tidak dipasang di lingkungan tes."""
import importlib.util
import json
import os
import sys
import types
from unittest import mock

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def pkg():
    t = types.ModuleType("torch")
    t.zeros = lambda *a: ("zeros", a)
    t.from_numpy = lambda x: x
    sys.modules.setdefault("torch", t)
    spec = importlib.util.spec_from_file_location("aiclip", os.path.join(ROOT, "__init__.py"), submodule_search_locations=[ROOT])
    m = importlib.util.module_from_spec(spec)
    sys.modules["aiclip"] = m
    spec.loader.exec_module(m)
    return m


def test_widget_order_unchanged(pkg):
    from aiclip.ai_clipping_nodes import AiClipping
    opt = list(AiClipping.INPUT_TYPES()["optional"])
    assert opt[:5] == ["video_path", "num_clips", "aspect_ratio", "return_coordinates_only", "api_key"]
    assert opt[5:] == ["backend", "llm_provider", "llm_model", "whisper_model", "captions", "face_tracking"]
    assert AiClipping.RETURN_NAMES == ("first_clip_url", "first_frame", "highlights_json", "request_id", "clip_count")


@pytest.mark.parametrize("name", ["AiClipping_Example.json", "AiClipping_FanOut_Example.json"])
def test_example_workflows_map_to_same_inputs(pkg, name):
    from aiclip.ai_clipping_nodes import AiClipping
    req = list(AiClipping.INPUT_TYPES()["required"])
    opt = list(AiClipping.INPUT_TYPES()["optional"])
    node = next(n for n in json.load(open(os.path.join(ROOT, name)))["nodes"] if n["type"] == "AiClipping")
    names = req + opt
    got = dict(zip(names, node["widgets_values"]))
    assert got["video_url"].startswith("http") and got["num_clips"] == 3 and got["aspect_ratio"] == "9:16"
    assert len(node["widgets_values"]) <= len(names)


def test_muapi_default_still_calls_muapi(pkg):
    from aiclip import ai_clipping_nodes as n
    with mock.patch.object(n, "_load_api_key", return_value="k"), \
         mock.patch.object(n, "_submit", return_value="rid") as sub, \
         mock.patch.object(n, "_poll", return_value={"shorts": [{"clip_url": "http://x/1.mp4"}]}), \
         mock.patch.object(n, "_first_frame", return_value="frame"):
        out = n.AiClipping().run("http://src/v.mp4")
    assert sub.call_args[0][2]["video_url"] == "http://src/v.mp4"
    assert out[0] == "http://x/1.mp4" and out[3] == "rid" and out[4] == 1


def test_local_rejects_url_only(pkg):
    from aiclip import ai_clipping_nodes as n
    with pytest.raises(ValueError, match="path file"):
        n.AiClipping().run("http://src/v.mp4", backend="local")


def test_local_branch_returns_path(pkg, tmp_path):
    from aiclip import ai_clipping_nodes as n
    clips = [{"clip_url": str(tmp_path / "c.mp4"), "start_time": 1, "end_time": 30}]
    with mock.patch("aiclip.local_backend.pipeline.run_local", return_value=clips) as rl, \
         mock.patch.object(n, "_first_frame", return_value="frame"):
        out = n.AiClipping().run("", video_path="/v.mp4", backend="local", llm_model=" m ")
    assert out[0] == clips[0]["clip_url"] and out[3] == "local" and out[4] == 1
    assert rl.call_args[0][4] == "m" and rl.call_args[0][5] == "small"


def test_saver_copies_local_file(pkg, tmp_path):
    from aiclip import ai_clipping_video_saver as s
    src = tmp_path / "a.mp4"; src.write_bytes(b"data")
    class FP:
        @staticmethod
        def get_output_directory(): return str(tmp_path / "out")
    with mock.patch.object(s, "folder_paths", FP), mock.patch.object(s.AiClippingVideoSaver, "_load", return_value=("f", 1)):
        r = s.AiClippingVideoSaver().run(str(src), "sub", "clip")
    assert open(r["result"][1], "rb").read() == b"data"


def test_local_example_workflow_matches_inputs(pkg):
    from aiclip.ai_clipping_nodes import AiClipping
    it = AiClipping.INPUT_TYPES()
    names = list(it["required"]) + list(it["optional"])
    node = next(n for n in json.load(open(os.path.join(ROOT, "AiClipping_Local_Example.json")))["nodes"] if n["type"] == "AiClipping")
    got = dict(zip(names, node["widgets_values"]))
    assert len(node["widgets_values"]) == len(names)
    assert got["backend"] == "local" and got["video_url"] == "" and got["video_path"]
    assert got["llm_provider"] in it["optional"]["llm_provider"][0] and got["whisper_model"] in it["optional"]["whisper_model"][0]
