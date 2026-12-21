"""Config + path helpers. No secrets are stored here; keys come from the environment / .env.

Multi-site: this engine can run against more than one site profile (today: `creanovas`,
`aileverest`). DEFAULT_SITE keeps 100% of today's flat, un-namespaced layout — nothing
about the creanovas profile's file locations changes. Any OTHER site's profile lives under
a `<site>` subdirectory of `context/`, `data/`, `agents/`, `runs/`, and as a suffixed
`config/project.<site>.yaml` file (config/connectors.yaml stays shared: it's LLM/tool
plumbing, not brand content). See docs/decisions.md D11 and docs/porting.md."""
from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

DEFAULT_SITE = "creanovas"


def project_root() -> Path:
    env = os.getenv("SEO_ROOT")
    return Path(env).resolve() if env else Path(__file__).resolve().parents[2]


def read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_config(root: Path, site: str = DEFAULT_SITE) -> dict:
    try:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    except ImportError:  # python-dotenv is optional
        pass
    name = "project.yaml" if site == DEFAULT_SITE else f"project.{site}.yaml"
    return read_yaml(root / "config" / name)


def load_connectors(root: Path) -> dict:
    return read_yaml(root / "config" / "connectors.yaml")


def context_dir(root: Path, site: str = DEFAULT_SITE) -> Path:
    return root / "context" if site == DEFAULT_SITE else root / "context" / site


def agents_dir(root: Path, site: str = DEFAULT_SITE) -> Path:
    return root / "agents" if site == DEFAULT_SITE else root / "agents" / site


def data_dir(root: Path, site: str = DEFAULT_SITE) -> Path:
    return root / "data" if site == DEFAULT_SITE else root / "data" / site


def run_dir_for(root: Path, site: str, slug: str) -> Path:
    return (root / "runs" / slug) if site == DEFAULT_SITE else (root / "runs" / site / slug)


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


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def cfg_for_lang(cfg: dict, lang: str) -> dict:
    """Copia de `cfg` con el bloque `locales.<lang>` fusionado encima (rutas, URLs y lint por idioma).
    No muta el original. Marca `lang` para que el resto del código sepa que no es el idioma base."""
    over = (cfg.get("locales") or {}).get(lang)
    if over is None:
        raise ValueError(f"idioma {lang!r} no definido en `locales` de la config del sitio")
    return {**_deep_merge({k: v for k, v in cfg.items() if k != "locales"}, over), "lang": lang}
