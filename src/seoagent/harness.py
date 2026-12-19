"""Harness: budgets, tool allowlist, structured-output retry, tracing. Everything the model can't be trusted with."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .config import DEFAULT_SITE, stage_spec
from .llm import LLMResponse, build_provider
from .tools import REGISTRY, ToolContext


class BudgetExceeded(RuntimeError):
    pass


class ToolNotAllowed(RuntimeError):
    pass


class Harness:
    def __init__(self, cfg: dict, connectors: dict, root: Path, run_dir: Path, site: str = DEFAULT_SITE):
        self.cfg, self.connectors, self.root, self.run_dir, self.site = cfg, connectors, root, run_dir, site
        run_dir.mkdir(parents=True, exist_ok=True)
        self.calls = 0
        self.out_tokens = 0
        self._providers: dict = {}

    def provider(self, stage: str):
        if stage not in self._providers:
            self._providers[stage] = build_provider(stage_spec(self.cfg, stage))
        return self._providers[stage]

    def is_mock(self, stage: str = "draft") -> bool:
        return bool(self.provider(stage).is_mock)

    def _trace(self, **event) -> None:
        event["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with (self.run_dir / "trace.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")

    def call(self, stage: str, system: str, user: str, *, temperature: float = 0.3, max_tokens: int = 4000) -> LLMResponse:
        b = self.cfg.get("budgets", {})
        if self.calls >= b.get("max_calls_per_run", 20):
            raise BudgetExceeded("max_calls_per_run reached")
        if self.out_tokens >= b.get("max_output_tokens_per_run", 40000):
            raise BudgetExceeded("max_output_tokens_per_run reached")
        resp = self.provider(stage).complete(system, user, temperature=temperature, max_tokens=max_tokens, stage=stage)
        self.calls += 1
        self.out_tokens += resp.output_tokens
        self._trace(stage=stage, event="llm", model=resp.model, in_tok=resp.input_tokens, out_tok=resp.output_tokens,
                    prompt_chars=len(system) + len(user), preview=resp.text[:200])
        return resp

    def call_json(self, stage: str, system: str, user: str, required: tuple, *, max_tokens: int = 4000) -> dict:
        prompt, last_err = user, ""
        for _ in range(2):  # one repair attempt
            text = self.call(stage, system, prompt, temperature=0.2, max_tokens=max_tokens).text
            try:
                data = _extract_json(text)
                missing = [k for k in required if k not in data]
                if not missing:
                    return data
                last_err = f"missing keys: {missing}"
            except ValueError as exc:
                last_err = str(exc)
            prompt = f"{user}\n\nYour previous output was invalid ({last_err}). Return ONLY a valid JSON object."
        raise ValueError(f"{stage}: no valid JSON after retry ({last_err})")

    def use_tool(self, stage: str, name: str, **kwargs):
        if name not in (self.connectors.get("stages", {}).get(stage) or []):
            raise ToolNotAllowed(f"{stage} may not call {name}")
        result = REGISTRY[name](ToolContext(self.root, self.cfg, self.is_mock("brief"), self.site), **kwargs)
        self._trace(stage=stage, event="tool", tool=name, args={k: str(v)[:80] for k, v in kwargs.items()})
        return result


def _extract_json(text: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object found")
    try:
        return json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"bad JSON: {exc}") from exc
