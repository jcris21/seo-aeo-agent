"""AEO packaging — deterministic (no LLM needed): JSON-LD (Article + FAQPage) and llms.txt."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .evals.lint import faq_pairs, split_frontmatter


def build_schema(md: str, slug: str, cfg: dict) -> dict:
    fm, body = split_frontmatter(md)
    site = cfg["site"]
    url = f"{site.get('posts_base_url', site['domain'])}/{slug}"
    today = dt.date.today().isoformat()
    graph = [{
        "@type": "Article",
        "headline": fm.get("title", ""),
        "description": fm.get("description", ""),
        "url": url,
        "datePublished": today,
        "dateModified": today,
        "author": {"@type": "Organization", "name": site["brand"], "url": site["domain"]},
        "publisher": {"@type": "Organization", "name": site["brand"], "url": site["domain"]},
    }]
    pairs = faq_pairs(body)
    if pairs:
        graph.append({
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs],
        })
    return {"@context": "https://schema.org", "@graph": graph}


def write_llms_txt(root: Path, cfg: dict) -> Path:
    site = cfg["site"]
    lines = [f"# {site['brand']}", "", f"> {' '.join(str(site['summary']).split())}", "", "## Articles", ""]
    for md_path in sorted((root / "site" / "content").glob("*.md")):
        fm, _ = split_frontmatter(md_path.read_text(encoding="utf-8"))
        lines.append(f"- [{fm.get('title', md_path.stem)}]({site['domain']}/{md_path.stem}): {fm.get('description', '')}")
    out = root / "site" / "llms.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def dump(obj: dict, path: Path) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
