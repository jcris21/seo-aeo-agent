"""Validaciones previas de un job. Solo lectura: no escribe nada, junta TODOS los problemas y los devuelve juntos
(así se corrigen de una vez en vez de uno por intento)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Iterable

from .. import publish_hugo
from ..approve import check_approval
from ..config import cfg_for_lang, load_config, run_dir_for
from ..images_publish import ApplyError, apply_images
from ..localize import image_refs
from .models import Job


def _git_ok(base: Path, *args: str) -> bool:
    return subprocess.run(["git", *args], cwd=base, capture_output=True).returncode == 0


def locale_cfg(root: Path, site: str, lang: str) -> dict:
    """Config del idioma: el base (es) es la config del sitio; cualquier otro sale de `locales`."""
    base = load_config(root, site)
    if lang == "es":
        return base
    return cfg_for_lang(base, lang)


def dirty_paths(base: Path) -> list[str]:
    out = publish_hugo._run_git(base, "status", "--porcelain", check=False)
    return [ln[2:].strip().strip('"') for ln in out.splitlines() if ln.strip()]


def _git_problems(base: Path, allowed_dirty: Iterable[str]) -> list[str]:
    problems: list[str] = []
    branch = publish_hugo._run_git(base, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if branch != "main":
        problems.append(f"el clon del blog está en {branch!r}, no en main")
    allowed = tuple(a.rstrip("/") + "/" for a in allowed_dirty)
    stray = [p for p in dirty_paths(base) if not (p.rstrip("/") + "/").startswith(allowed)]
    if stray:
        problems.append(f"el clon del blog está sucio ({', '.join(stray[:3])}{'…' if len(stray) > 3 else ''}); "
                        "commitea o descarta eso antes de publicar")
    return problems


def _status_problems(run: Path, slug: str, lang: str) -> list[str]:
    try:
        st = json.loads((run / "status.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        hint = f"`localize {slug} --lang {lang} --keyword ...`" if lang != "es" else f"`run {slug}`"
        return [f"falta {run / 'status.json'}; corre {hint}"]
    out = []
    if st.get("status") != "pass":
        out.append(f"{slug} ({lang}) no está en 'pass' (status={st.get('status')!r})")
    if st.get("mock"):
        out.append(f"{slug} ({lang}) es MOCK: no se publica")
    return out


def check_job(root: Path, job: Job, allowed_dirty: Iterable[str] = ()) -> list[str]:
    try:
        base_cfg = load_config(root, job.site)
    except FileNotFoundError:
        return [f"no existe la config del sitio {job.site!r}"]
    try:
        cfg = locale_cfg(root, job.site, job.lang)
    except ValueError:
        return [f"idioma {job.lang!r} no soportado en {job.site} (no está en `locales` de su config)"]
    es_run = run_dir_for(root, job.site, job.slug)
    run = es_run if job.lang == "es" else es_run / job.lang
    problems = _status_problems(run, job.slug, job.lang)
    ok, why = check_approval(root, job.site, job.slug, job.lang)
    if not ok:
        problems.append(why)
    blog, is_repo = publish_hugo.blog_base(root, base_cfg)
    if not is_repo:
        problems.append(f"no existe el clon del blog en {base_cfg['publish']['blog_repo_path']}; clónalo ahí primero")
        return problems
    problems += _git_problems(blog, allowed_dirty)
    dest = blog / cfg["publish"]["posts_dir"] / job.slug
    if dest.exists():
        problems.append(f"{dest} ya existe en el blog (¿ya publicado? usa import-published)")
    if job.lang == "es":
        try:
            apply_images(root, job.slug, job.site, dry_run=True)
        except ApplyError as exc:
            problems += [ln for ln in str(exc).splitlines() if ln.strip()]
        return problems
    return problems + _en_problems(run, blog, base_cfg, job)


def _en_problems(run: Path, blog: Path, base_cfg: dict, job: Job) -> list[str]:
    try:
        refs = image_refs((run / "final.md").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []  # ya reportado por _status_problems/approval
    es_rel = f"{base_cfg['publish']['posts_dir']}/{job.slug}"
    missing = [f for f in sorted(refs | {"index.md"}) if not _git_ok(blog, "cat-file", "-e", f"HEAD:{es_rel}/{f}")]
    if missing:
        return [f"la versión ES de {job.slug} no está fusionada en main del blog (faltan {', '.join(missing)}); "
                "publica el ES, fusiona su PR y corre `posts-publish sync`"]
    return []
