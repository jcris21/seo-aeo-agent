"""Publish target: Hugo blog (repo jcris21/CreaNovaBlog). Hugo's seo-head partial already emits
Article + FAQPage JSON-LD from front matter, and single.html renders `faq` itself, so we must
(1) move the FAQ out of the body into front matter, (2) drop the body H1 (template renders the title)."""
from __future__ import annotations

import datetime as dt
import re
import subprocess
from pathlib import Path

import yaml

from .evals.lint import FAQ_HEADINGS, faq_pairs, split_frontmatter


def _strip_faq(body: str, headings: tuple) -> str:
    m = re.search(r"^##\s+(?:" + "|".join(re.escape(h) for h in headings) + r").*$", body, re.M | re.I)
    if not m:
        return body
    rest = body[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    return (body[: m.start()] + (rest[nxt.start():] if nxt else "")).rstrip() + "\n"


def add_utm(body: str, cta_url: str, slug: str, utm: dict) -> str:
    pattern = re.compile(r"\]\((" + re.escape(cta_url.rstrip("/")) + r"/?)\)")
    tag = f"?utm_source={utm.get('source', 'blog')}&utm_medium={utm.get('medium', 'seo')}&utm_campaign={slug}"
    return pattern.sub(lambda m: f"]({m.group(1)}{tag})", body)


def to_hugo_post(md: str, slug: str, cfg: dict) -> str:
    fm, body = split_frontmatter(md)
    heads = tuple(cfg.get("eval", {}).get("faq_headings", FAQ_HEADINGS))
    pairs = faq_pairs(body, heads)
    body = _strip_faq(body, heads)
    body = re.sub(r"^# .+\n+", "", body, count=1, flags=re.M)  # Hugo renders the title as H1
    cta_url = cfg["site"].get("cta_url", "")
    if cta_url:  # sites with no inline CTA requirement (see evals/lint.py) have nothing to tag
        body = add_utm(body, cta_url, slug, cfg.get("publish", {}).get("utm", {}))
    pub = cfg.get("publish", {})
    today = dt.date.today().isoformat()
    front = {
        "title": fm["title"], "date": today, "lastmod": today,
        "description": fm["description"], "summary": fm["summary"],
        "tags": list(fm["tags"]), "categories": list(fm["categories"]),
        "images": [pub.get("default_image", "/images/og-default.png")],
        "faq": [{"question": q, "answer": a} for q, a in pairs],
    }
    if pub.get("draft"):
        front["draft"] = True
    head = yaml.safe_dump(front, allow_unicode=True, sort_keys=False, width=1000)
    return f"---\n{head}---\n\n{body.lstrip()}"


def blog_base(root: Path, cfg: dict) -> tuple[Path, bool]:
    repo = (root / cfg["publish"]["blog_repo_path"]).resolve()
    if (repo / "hugo.toml").exists():
        return repo, True
    return root / "site" / "hugo", False  # staging area when the blog clone is not present


def write_post(root: Path, cfg: dict, slug: str, post_md: str) -> Path:
    base, _ = blog_base(root, cfg)
    dest = base / cfg["publish"]["posts_dir"] / slug / "index.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(post_md, encoding="utf-8")
    return dest


def open_pr(root: Path, cfg: dict, slug: str) -> str:
    """Branch + commit + push + PR in the blog repo. Outward-facing: only runs on explicit --pr."""
    base, is_repo = blog_base(root, cfg)
    if not is_repo:
        raise SystemExit(f"blog clone not found at {cfg['publish']['blog_repo_path']}; clone jcris21/CreaNovaBlog there first")
    path = f"{cfg['publish']['posts_dir']}/{slug}"
    for cmd in (["git", "checkout", "-b", f"seo/{slug}"], ["git", "add", path],
                ["git", "commit", "-m", f"content: add post {slug}"], ["git", "push", "-u", "origin", f"seo/{slug}"]):
        subprocess.run(cmd, cwd=base, check=True)
    out = subprocess.run(["gh", "pr", "create", "--base", "main", "--fill"], cwd=base, check=True, capture_output=True, text=True)
    return out.stdout.strip()
