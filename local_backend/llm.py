"""Adapter LLM: CLI langganan (claude) atau endpoint kompatibel OpenAI. Mengembalikan teks jawaban."""
import os
import shutil
import subprocess
import tempfile

import requests

from .prereq import CLAUDE_CMD

TIMEOUT = 300  # detik

PROVIDERS = ("claude-cli", "openai-compatible")


class LlmError(RuntimeError):
    pass


def run(cmd, input_text=None, timeout=TIMEOUT, cwd=None):
    """Jalankan program dengan argumen sebagai daftar (tanpa shell). Galat bermakna bila gagal atau melewati batas waktu."""
    try:
        p = subprocess.run(cmd, input=None if input_text is None else input_text.encode("utf-8"),
                           capture_output=True, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        raise LlmError(f"{os.path.basename(cmd[0])} melewati batas waktu {timeout} detik") from None
    except OSError as e:
        raise LlmError(f"{os.path.basename(cmd[0])} tidak bisa dijalankan: {e}") from None
    out = p.stdout.decode("utf-8", errors="replace")
    if p.returncode != 0:
        err = (p.stderr.decode("utf-8", errors="replace") or out).strip()[-600:]
        raise LlmError(f"{os.path.basename(cmd[0])} gagal (kode {p.returncode}): {err}")
    return out


def complete(provider, prompt, model=None, env=None, which=shutil.which, runner=run, post=requests.post):
    env = os.environ if env is None else env
    if provider == "claude-cli":
        exe = which("claude")
        if not exe:
            raise LlmError("CLI `claude` tidak ada di PATH. Pasang dan login dulu, atau pakai llm_provider=openai-compatible.")
        cmd = [exe] + CLAUDE_CMD[1:] + (["--model", model] if model else [])
        # Folder temporer: tanpa CLAUDE.md/proyek apa pun di sekitarnya.
        out = runner(cmd, input_text=prompt, cwd=tempfile.gettempdir())
    elif provider == "openai-compatible":
        base, key, m = env.get("LLM_BASE_URL"), env.get("LLM_API_KEY", ""), model or env.get("LLM_MODEL")
        if not base or not m:
            raise LlmError("openai-compatible butuh variabel lingkungan LLM_BASE_URL dan LLM_MODEL (atau llm_model di node); LLM_API_KEY bila endpoint memintanya.")
        try:
            r = post(f"{base.rstrip('/')}/chat/completions", timeout=TIMEOUT,
                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                     json={"model": m, "messages": [{"role": "user", "content": prompt}]})
        except requests.RequestException as e:
            raise LlmError(f"endpoint LLM tidak terjangkau: {e}") from None
        if not r.ok:
            raise LlmError(f"endpoint LLM {r.status_code}: {r.text[:300]}")
        try:
            out = r.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise LlmError(f"bentuk jawaban endpoint tidak dikenal: {r.text[:300]}") from None
    else:
        raise LlmError(f"llm_provider tidak dikenal: {provider}")
    if not (out or "").strip():
        raise LlmError(f"{provider} mengembalikan jawaban kosong")
    return out
