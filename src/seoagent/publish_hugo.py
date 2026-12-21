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


def _og_image(fm: dict, slug: str, cfg: dict) -> str:
    """og:image del post. Un `cover: <archivo>` opcional en el front matter del draft apunta a un recurso del
    page bundle (junto a index.md). Con `site.posts_base_url` la URL es absoluta; si no, relativa al sitio
    (content/posts -> /posts, content/es/posts -> /es/posts). Sin `cover`, la imagen por defecto."""
    pub = cfg.get("publish", {})
    cover = fm.get("cover")
    if not cover:
        return pub.get("default_image", "/images/og-default.png")
    base = str(cfg.get("site", {}).get("posts_base_url", "")).rstrip("/")
    if not base:
        base = "/" + str(pub.get("posts_dir", "content/posts")).strip("/").removeprefix("content/")
    return f"{base}/{slug}/{cover}"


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
        "images": [_og_image(fm, slug, cfg)],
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


def _run_git(base: Path, *args: str, check: bool = True) -> str:
    out = subprocess.run(["git", *args], cwd=base, capture_output=True, text=True, encoding="utf-8")
    if check and out.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} falló: {(out.stderr or out.stdout).strip()}")
    return out.stdout.strip()


def _gh_pr_create(base: Path, head: str | None = None) -> str:
    cmd = ["gh", "pr", "create", "--base", "main", "--fill", *(["--head", head] if head else [])]
    out = subprocess.run(cmd, cwd=base, capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        raise SystemExit(f"gh pr create falló (la rama ya se subió; abre el PR a mano o reintenta): "
                         f"{(out.stderr or out.stdout).strip()}")
    return out.stdout.strip()


def open_pr(root: Path, cfg: dict, slug: str, *, branch: str | None = None,
            slugs: list[str] | None = None, message: str | None = None) -> str:
    """Rama + commit + push + PR en el repo del blog. Hacia afuera: solo corre con --pr explícito.
    Exige estar en main y al día, no pisa ramas existentes y SIEMPRE devuelve el clon a main (así varios
    PRs seguidos no quedan apilados)."""
    base, is_repo = blog_base(root, cfg)
    if not is_repo:
        raise SystemExit(f"no encuentro el clon del blog en {cfg['publish']['blog_repo_path']}; clónalo ahí primero")
    branch = branch or f"seo/{slug}"
    paths = [f"{cfg['publish']['posts_dir']}/{s}" for s in (slugs or [slug])]
    current = _run_git(base, "rev-parse", "--abbrev-ref", "HEAD")
    if current != "main":
        raise SystemExit(f"el clon del blog está en la rama {current!r}, no en main; vuelve a main antes de abrir el PR")
    _run_git(base, "pull", "--ff-only", "origin", "main")
    if _run_git(base, "branch", "--list", branch) or _run_git(base, "ls-remote", "--heads", "origin", branch):
        raise SystemExit(f"la rama {branch} ya existe (local o remota); revisa el PR existente o bórrala")
    try:
        _run_git(base, "checkout", "-b", branch)
        _run_git(base, "add", *paths)
        _run_git(base, "commit", "-m", message or f"content: add post {slug}")
        _run_git(base, "push", "-u", "origin", branch)
        return _gh_pr_create(base)
    finally:
        _run_git(base, "checkout", "main", check=False)


def resume_pr(root: Path, cfg: dict, branch: str) -> str:
    """Abre el PR de una rama que YA está subida (el push funcionó pero `gh pr create` falló). No toca el árbol."""
    base, is_repo = blog_base(root, cfg)
    if not is_repo:
        raise SystemExit(f"no encuentro el clon del blog en {cfg['publish']['blog_repo_path']}")
    if not _run_git(base, "ls-remote", "--heads", "origin", branch):
        raise SystemExit(f"la rama {branch} no existe en origin; no hay nada que reanudar")
    return _gh_pr_create(base, head=branch)
