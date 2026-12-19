"""SERP source. Order: manual fixture data/serp/<slug>.json -> Tavily -> (mock only) canned results.
NOTE: Tavily is a search API, not a rank tracker. For true position data use DataForSEO/GSC (MASTER.md §9)."""
from __future__ import annotations

import json
import os

import requests

from ..config import DEFAULT_SITE, data_dir, slugify


class ToolUnavailable(RuntimeError):
    pass


def serp_search(ctx, *, query: str, n: int = 5) -> dict:
    fixture = data_dir(ctx.root, getattr(ctx, "site", DEFAULT_SITE)) / "serp" / f"{slugify(query)}.json"
    if fixture.exists():
        return {"source": "fixture", "results": json.loads(fixture.read_text(encoding="utf-8"))[:n]}
    key = os.getenv("TAVILY_API_KEY")
    if key:
        resp = requests.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": query, "max_results": n, "search_depth": "basic"},
            timeout=30,
        )
        resp.raise_for_status()
        rows = [{"title": r.get("title", ""), "url": r.get("url", ""), "snippet": r.get("content", "")[:300]}
                for r in resp.json().get("results", [])]
        return {"source": "tavily", "results": rows[:n]}
    if ctx.mock:
        return {"source": "mock", "results": [
            {"title": f"{query} - forum thread", "url": "https://www.reddit.com/r/odoo/x", "snippet": ""},
            {"title": "Odoo docs", "url": "https://www.odoo.com/documentation/", "snippet": ""},
            {"title": f"Generic ERP blog {query}", "url": "https://blog.example.org/erp", "snippet": ""},
        ][:n]}
    raise ToolUnavailable("No SERP source: set TAVILY_API_KEY or add data/serp/<slug>.json")
