"""Tool registry. Add a connector = add a function here + allow it in config/connectors.yaml."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..config import DEFAULT_SITE
from .fetch import fetch_page
from .serp import serp_search


@dataclass(frozen=True)
class ToolContext:
    root: Path
    cfg: dict
    mock: bool
    site: str = DEFAULT_SITE


REGISTRY = {"serp_search": serp_search, "fetch_page": fetch_page}
