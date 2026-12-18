"""Config + path helpers. No secrets are stored here; keys come from the environment / .env."""
from __future__ import annotations

import os
import re
from pathlib import Path

import yaml


def project_root() -> Path:
    env = os.getenv("SEO_ROOT")
    return Path(env).resolve() if env else Path(__file__).resolve().parents[2]


def read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_config(root: Path) -> dict:
    try:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    except ImportError:  # python-dotenv is optional
        pass
    return read_yaml(root / "config" / "project.yaml")


def load_connectors(root: Path) -> dict:
    return read_yaml(root / "config" / "connectors.yaml")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def stage_spec(cfg: dict, stage: str) -> dict:
    """Merge default provider spec <- env overrides <- per-stage override."""
    llm = cfg.get("llm", {})
    spec = dict(llm.get("default") or {"provider": "mock", "model": "mock"})
    for env_key, key in (("LLM_PROVIDER", "provider"), ("LLM_MODEL", "model"), ("LLM_BASE_URL", "base_url")):
        if os.getenv(env_key):
            spec[key] = os.getenv(env_key)
    return {**spec, **((llm.get("stages") or {}).get(stage) or {})}
