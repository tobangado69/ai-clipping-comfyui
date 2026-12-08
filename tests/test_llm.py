import sys

import pytest
import requests

from local_backend.llm import LlmError, complete, run


class Resp:
    def __init__(self, status=200, body=None, text=""):
        self.ok, self.status_code, self._b, self.text = status < 400, status, body, text

    def json(self):
        if self._b is None:
            raise ValueError("bukan json")
        return self._b


def test_run_returns_stdout_and_passes_stdin_as_utf8():
    out = run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"], input_text="halo ✓")
    assert out == "halo ✓"


def test_run_kills_process_after_timeout():
    with pytest.raises(LlmError, match="batas waktu"):
        run([sys.executable, "-c", "import time; time.sleep(10)"], timeout=0.3)


def test_run_reports_nonzero_exit_with_stderr():
    with pytest.raises(LlmError, match="kode 3.*boom"):
        run([sys.executable, "-c", "import sys; sys.stderr.write('boom'); sys.exit(3)"])


def test_run_reports_missing_program():
    with pytest.raises(LlmError, match="tidak bisa dijalankan"):
        run(["/tidak/ada/program"])


def test_claude_cli_command_has_no_tools_no_settings_and_no_bare():
    seen = {}

    def fake(cmd, input_text, cwd):
        seen.update(cmd=cmd, input=input_text, cwd=cwd)
        return "[1,2]"

    assert complete("claude-cli", "prompt!", model="m1", which=lambda n: "/x/claude", runner=fake) == "[1,2]"
    c = seen["cmd"]
    assert c[0] == "/x/claude" and "--bare" not in c
    assert c[c.index("--tools") + 1] == "" and c[c.index("--setting-sources") + 1] == ""
    assert c[-2:] == ["--model", "m1"] and seen["input"] == "prompt!"


def test_claude_cli_missing_gives_install_hint():
    with pytest.raises(LlmError, match="tidak ada di PATH"):
        complete("claude-cli", "p", which=lambda n: None)


def test_empty_answer_is_an_error():
    with pytest.raises(LlmError, match="kosong"):
        complete("claude-cli", "p", which=lambda n: "/x/claude", runner=lambda *a, **k: "  \n")


def test_openai_compatible_success_and_url_building():
    seen = {}

    def post(url, **kw):
        seen.update(url=url, **kw)
        return Resp(body={"choices": [{"message": {"content": "[3]"}}]})

    env = {"LLM_BASE_URL": "http://localhost:11434/v1/", "LLM_API_KEY": "k", "LLM_MODEL": "llama"}
    assert complete("openai-compatible", "p", env=env, post=post) == "[3]"
    assert seen["url"] == "http://localhost:11434/v1/chat/completions" and seen["json"]["model"] == "llama"
    assert seen["headers"]["Authorization"] == "Bearer k"


def test_openai_compatible_errors():
    with pytest.raises(LlmError, match="LLM_BASE_URL"):
        complete("openai-compatible", "p", env={})
    env = {"LLM_BASE_URL": "http://x", "LLM_MODEL": "m"}
    with pytest.raises(LlmError, match="401"):
        complete("openai-compatible", "p", env=env, post=lambda *a, **k: Resp(401, text="no"))
    with pytest.raises(LlmError, match="bentuk jawaban"):
        complete("openai-compatible", "p", env=env, post=lambda *a, **k: Resp(body={"oops": 1}))

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    with pytest.raises(LlmError, match="tidak terjangkau"):
        complete("openai-compatible", "p", env=env, post=boom)


def test_unknown_provider():
    with pytest.raises(LlmError, match="tidak dikenal"):
        complete("gpt-magic", "p")
