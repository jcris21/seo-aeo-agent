"""One interface, any model (closed or open). Plain `requests`; no vendor SDK lock-in."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass

import requests


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    citations: tuple = ()
    model: str = ""


class LLMError(RuntimeError):
    pass


def _post(url: str, headers: dict, payload: dict, timeout: int = 180) -> dict:
    last: Exception = LLMError("no attempt made")
    for attempt in range(3):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except requests.RequestException as exc:
            last = LLMError(f"network error: {exc}")
            time.sleep(2**attempt)
            continue
        if resp.status_code in (429, 500, 502, 503, 529):
            last = LLMError(f"HTTP {resp.status_code}: {resp.text[:200]}")
            time.sleep(2**attempt)
            continue
        if resp.status_code >= 400:
            raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.json()
    raise last


class OpenAICompat:
    """OpenAI, Ollama, LM Studio, vLLM, OpenRouter, Groq, DeepSeek, Gemini-compat, Perplexity..."""

    is_mock = False

    def __init__(self, model: str, base_url: str, api_key: str):
        self.model, self.base_url, self.api_key = model, base_url.rstrip("/"), api_key

    def complete(self, system, user, *, temperature=0.3, max_tokens=4000, stage="") -> LLMResponse:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = _post(
            f"{self.base_url}/chat/completions",
            headers,
            {
                "model": self.model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            },
        )
        usage = data.get("usage") or {}
        return LLMResponse(
            text=data["choices"][0]["message"]["content"] or "",
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            citations=tuple(data.get("citations") or ()),
            model=self.model,
        )


class AnthropicProvider:
    is_mock = False

    def __init__(self, model: str, api_key: str):
        self.model, self.api_key = model, api_key

    def complete(self, system, user, *, temperature=0.3, max_tokens=4000, stage="") -> LLMResponse:
        data = _post(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            {
                "model": self.model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
        )
        usage = data.get("usage") or {}
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        return LLMResponse(text, usage.get("input_tokens", 0), usage.get("output_tokens", 0), (), self.model)


class CLIProvider:
    """Any local CLI that takes the prompt on stdin (default: Claude Code `claude -p`). No API key needed."""

    is_mock = False

    def __init__(self, command: str):
        parts = shlex.split(command, posix=(os.name != "nt"))
        exe = shutil.which(parts[0])
        if not exe:
            raise LLMError(f"CLI provider: executable not found: {parts[0]}")
        self.cmd = [exe, *parts[1:]]

    def complete(self, system, user, *, temperature=0.3, max_tokens=4000, stage="") -> LLMResponse:
        prompt = f"{system}\n\n---\n\n{user}"
        last = "no attempt"
        for attempt in range(3):  # the CLI is flaky as a Windows subprocess: bounded retries
            try:
                proc = subprocess.run(self.cmd, input=prompt, capture_output=True, text=True, timeout=240,
                                      encoding="utf-8", cwd=tempfile.gettempdir())
            except subprocess.TimeoutExpired:
                last = "timeout after 240s"
                continue
            if proc.returncode == 0 and proc.stdout.strip():
                return LLMResponse(proc.stdout.strip(), model="cli")
            last = f"exit {proc.returncode}: {proc.stderr[-200:]}"
        raise LLMError(f"CLI failed after 3 attempts ({last})")


GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


def build_provider(spec: dict):
    kind = spec.get("provider", "mock")
    model = spec.get("model", "")
    if kind == "mock":
        from .mock import MockProvider

        return MockProvider()
    if kind == "gemini":  # Google's endpoint speaks the OpenAI wire format; traffic goes to Google only
        base = spec.get("base_url") or os.getenv("LLM_BASE_URL") or GEMINI_BASE_URL
        key = os.getenv(spec.get("api_key_env", "LLM_API_KEY")) or os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
        if not key:
            raise LLMError("gemini provider needs LLM_API_KEY (or GEMINI_API_KEY) in .env")
        return OpenAICompat(model or os.getenv("LLM_MODEL", "") or "gemini-2.5-pro", base, key)
    if kind == "openai_compat":
        base = spec.get("base_url") or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1"
        key = os.getenv(spec.get("api_key_env", "LLM_API_KEY"), "")
        return OpenAICompat(model or os.getenv("LLM_MODEL", ""), base, key)
    if kind == "anthropic":
        key = os.getenv(spec.get("api_key_env", "ANTHROPIC_API_KEY"), "")
        if not key:
            raise LLMError("anthropic provider needs ANTHROPIC_API_KEY")
        return AnthropicProvider(model, key)
    if kind == "cli":
        return CLIProvider(spec.get("command") or os.getenv("LLM_CLI_CMD", "claude -p"))
    raise LLMError(f"unknown provider: {kind}")
