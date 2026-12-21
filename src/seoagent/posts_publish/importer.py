"""Importa a la cola los posts que YA están publicados (en main del blog), para que el dashboard los muestre y
preflight no los vuelva a tocar. Un post cuenta como publicado si su index.md está en HEAD del clon del blog."""
from __future__ import annotations

from pathlib import Path

from .. import publish_hugo
from ..config import load_config, run_dir_for
from .models import PermanentError, make_job
from .preflight import _git_ok, locale_cfg
from .store import Queue

LANGS = ("es", "en")


def _run_dirs(root: Path, site: str) -> list[Path]:
    base = run_dir_for(root, site, "x").parent
    return sorted(p for p in base.glob("*") if p.is_dir() and not p.name.startswith("_") and (p / "status.json").exists())


def detect_published(root: Path, site: str) -> list[tuple[str, str]]:
    base_cfg = load_config(root, site)
    blog, is_repo = publish_hugo.blog_base(root, base_cfg)
    if not is_repo:
        raise PermanentError(f"no existe el clon del blog en {base_cfg['publish']['blog_repo_path']}", code="no_blog")
    found: list[tuple[str, str]] = []
    for run in _run_dirs(root, site):
        for lang in LANGS:
            try:
                posts_dir = locale_cfg(root, site, lang)["publish"]["posts_dir"]
            except ValueError:
                continue
            has_run = run.joinpath("status.json").exists() if lang == "es" else run.joinpath(lang, "status.json").exists()
            if has_run and _git_ok(blog, "cat-file", "-e", f"HEAD:{posts_dir}/{run.name}/index.md"):
                found.append((run.name, lang))
    return found


def import_published(root: Path, site: str, items: list[tuple[str, str]]) -> list[str]:
    """Agrega jobs en estado `published`; los que ya estaban en la cola se saltan (idempotente)."""
    q = Queue(root, site)
    existing = {j.id for j in q.list()}
    added: list[str] = []
    for slug, lang in items:
        job = make_job(site, slug, lang, state="published")
        if job.id not in existing:
            q.add(job)
            added.append(job.id)
    return added
