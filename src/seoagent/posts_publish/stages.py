"""Etapas de un job: preparar (solo lectura), escribir bundles (todo o nada por lote), abrir el PR y sincronizar.

`stage_batch` y `open_batch_pr` asumen que quien llama tiene el SiteLock de la marca (ver worker.run_site):
son las únicas funciones que tocan el árbol git del blog."""
from __future__ import annotations

import datetime as dt
import re
import shutil
import subprocess
from pathlib import Path

from .. import pipeline, publish_hugo
from ..config import load_config, run_dir_for
from ..images_publish import ApplyError, apply_images, verify_bundle
from ..localize import publish_locale
from .models import Job, PermanentError, PostsPublishError, RetryableError
from .preflight import check_job, locale_cfg
from .store import Queue, mask

_NETWORK = re.compile(r"could not resolve|timed out|timeout|connection|unable to access|rate limit|\b(429|502|503|504)\b", re.I)
_PUSHED = "la rama ya se subió"


def gh_authenticated() -> bool:
    try:
        return subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def open_pr_call(*args, **kwargs) -> str:
    return publish_hugo.open_pr(*args, **kwargs)


def pr_state(url: str, cwd: Path) -> str:
    out = subprocess.run(["gh", "pr", "view", url, "--json", "state", "-q", ".state"], cwd=cwd, capture_output=True,
                         text=True, encoding="utf-8")
    if out.returncode != 0:
        raise RetryableError(f"gh pr view falló: {mask((out.stderr or out.stdout).strip())}", code="network")
    return out.stdout.strip()


def as_error(exc: BaseException) -> PostsPublishError:
    """Traduce lo que lanzan las funciones existentes (SystemExit/ApplyError/OSError) al esquema reintentable/permanente."""
    if isinstance(exc, PostsPublishError):
        return exc
    msg = str(exc.code) if isinstance(exc, SystemExit) else str(exc)
    if _NETWORK.search(msg):
        return RetryableError(msg, code="network")
    if isinstance(exc, ApplyError):
        return PermanentError(msg, code="images")
    return PermanentError(msg, code="unexpected" if not isinstance(exc, SystemExit) else "git")


def _bundle_dir(root: Path, job: Job) -> Path:
    base_cfg = load_config(root, job.site)
    blog, _ = publish_hugo.blog_base(root, base_cfg)
    return blog / locale_cfg(root, job.site, job.lang)["publish"]["posts_dir"] / job.slug


def staged_prefixes(root: Path, q: Queue) -> list[str]:
    """Rutas relativas de bundles ya escritos y aún sin PR: el árbol puede estar 'sucio' solo por ellos."""
    out = []
    for j in q.list():
        if j.state in ("staged", "opening_pr", "writing_bundle", "verifying"):
            posts = locale_cfg(root, j.site, j.lang)["publish"]["posts_dir"]
            out.append(f"{posts}/{j.slug}")
    return out


def prepare_job(root: Path, q: Queue, job_id: str) -> Job:
    """queued -> preflight -> ready | failed. Solo lee; seguro en paralelo."""
    job = q.move(job_id, "preflight")
    try:
        problems = check_job(root, job, staged_prefixes(root, q))
    except Exception as exc:  # un bug aquí no debe dejar el job colgado en preflight
        return q.fail(job_id, as_error(exc))
    if problems:
        return q.fail(job_id, PermanentError("; ".join(problems), code="preflight"))
    return q.move(job_id, "ready")


def _write_bundle(root: Path, job: Job) -> Path:
    if job.lang != "es":
        return publish_locale(root, job.slug, job.site, job.lang)
    cfg = load_config(root, job.site)
    if cfg.get("publish", {}).get("target") != "hugo":
        raise PermanentError("posts-publish solo publica en blogs Hugo", code="target")
    apply_images(root, job.slug, job.site)
    final = (run_dir_for(root, job.site, job.slug) / "final.md").read_text(encoding="utf-8")
    return publish_hugo.write_post(root, cfg, job.slug, publish_hugo.to_hugo_post(final, job.slug, cfg))


def _rmtree_all(dirs: list[Path]) -> None:
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)


def stage_batch(root: Path, q: Queue, jobs: list[Job], touch=lambda: None) -> list[Job]:
    """ready -> writing_bundle -> verifying -> staged para TODOS los jobs, o ninguno: ante el primer fallo se borran
    los bundles escritos y el lote entero queda en failed (el culpable con su error, el resto reintentable)."""
    dests = [_bundle_dir(root, j) for j in jobs]  # preflight garantizó que no existían
    for j in jobs:
        q.move(j.id, "writing_bundle")
    for j in jobs:
        touch()
        try:
            dest = _write_bundle(root, j)
            q.move(j.id, "verifying")
            problems = verify_bundle(dest)
            if problems:
                raise PermanentError("; ".join(problems), code="bundle_incomplete")
        except BaseException as exc:
            _rmtree_all(dests)
            if isinstance(exc, KeyboardInterrupt):
                raise
            _fail_batch(q, jobs, j, as_error(exc))
            return []
    return [q.move(j.id, "staged") for j in jobs]


def _fail_batch(q: Queue, jobs: list[Job], culprit: Job, err: PostsPublishError) -> None:
    for j in jobs:
        if j.id == culprit.id:
            q.fail(j.id, err)
        else:
            q.fail(j.id, RetryableError(f"lote revertido porque {culprit.slug} falló: {err}", code="batch_rolled_back"))


def _branch_for(lang: str, jobs: list[Job]) -> str:
    if len(jobs) == 1:
        return f"seo/{lang}-{jobs[0].slug}"
    return f"seo/{lang}-batch-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M')}"


def _cleanup_failed_pr(root: Path, cfg: dict, jobs: list[Job], branch: str) -> None:
    """Falla antes del push: vuelve a main, borra la rama local (si no llegó a origin) y los bundles del árbol."""
    blog, _ = publish_hugo.blog_base(root, cfg)
    publish_hugo._run_git(blog, "checkout", "main", check=False)
    if publish_hugo._run_git(blog, "branch", "--list", branch, check=False) and \
            not publish_hugo._run_git(blog, "ls-remote", "--heads", "origin", branch, check=False):
        publish_hugo._run_git(blog, "branch", "-D", branch, check=False)
    _rmtree_all([_bundle_dir(root, j) for j in jobs])


def open_batch_pr(root: Path, q: Queue, lang: str, jobs: list[Job]) -> str | None:
    """staged -> opening_pr -> pr_open (un PR por lote e idioma). Devuelve la URL o None si falló (jobs en failed)."""
    if not gh_authenticated():
        for j in jobs:
            q.move(j.id, "opening_pr")
            q.fail(j.id, PermanentError("gh no está autenticado (corre `gh auth login`)", code="gh_auth"), branch=j.branch)
        return None
    cfg = locale_cfg(root, jobs[0].site, lang)
    resume = next((j.branch for j in jobs if j.branch), None)
    branch = resume or _branch_for(lang, jobs)
    for j in jobs:
        q.move(j.id, "opening_pr")
    try:
        if resume:
            url = publish_hugo.resume_pr(root, cfg, resume)
        else:
            msg = f"content({lang}): add {len(jobs)} post(s): " + ", ".join(j.slug for j in jobs)
            url = open_pr_call(root, cfg, jobs[0].slug, branch=branch, slugs=[j.slug for j in jobs], message=msg)
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            raise
        text = str(exc.code) if isinstance(exc, SystemExit) else str(exc)
        if _PUSHED in text:  # la rama ya está en origin: se reanuda sin reescribir nada
            for j in jobs:
                q.fail(j.id, PermanentError(text, code="pr_create"), branch=branch)
        else:
            _cleanup_failed_pr(root, cfg, jobs, branch)
            for j in jobs:
                q.fail(j.id, as_error(exc))
        return None
    for j in jobs:
        q.move(j.id, "pr_open", pr_url=url, branch=branch)
    return url


def sync_site(root: Path, q: Queue) -> list[Job]:
    """pr_open -> published (PR fusionado; marca el backlog) | failed (PR cerrado). Luego actualiza main del clon."""
    changed: list[Job] = []
    for j in [x for x in q.list() if x.state == "pr_open"]:
        blog, _ = publish_hugo.blog_base(root, locale_cfg(root, j.site, j.lang))
        try:
            state = pr_state(j.pr_url or "", blog)
        except PostsPublishError as exc:
            q._event(j.id, "pr_open", "pr_open", f"sync falló (se reintenta en el próximo): {exc}")
            continue
        if state == "MERGED":
            changed.append(q.move(j.id, "published", "PR fusionado"))
            if j.lang == "es":
                _mark_backlog(root, j)
        elif state == "CLOSED":
            changed.append(q.fail(j.id, PermanentError(f"el PR {j.pr_url} se cerró sin fusionar", code="pr_closed")))
    if changed:
        _pull_main(root, q.site)
    return changed


def _mark_backlog(root: Path, job: Job) -> None:
    try:
        pipeline.set_status(root, job.slug, "published", job.site)
    except FileNotFoundError:
        pass  # sitio sin backlog.csv: no es un error de publicación


def _pull_main(root: Path, site: str) -> None:
    blog, is_repo = publish_hugo.blog_base(root, load_config(root, site))
    if is_repo and publish_hugo._run_git(blog, "rev-parse", "--abbrev-ref", "HEAD", check=False) == "main":
        publish_hugo._run_git(blog, "pull", "--ff-only", "origin", "main", check=False)
