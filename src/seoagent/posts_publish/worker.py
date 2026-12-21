"""Worker: prepara en paralelo (hasta `workers` por marca) y publica en serie por marca.

Qué corre en paralelo y qué no, a propósito:
- preparación (preflight, solo lectura): hilos, `workers` por marca (default 3). Las marcas son independientes.
- escritura de bundles y git: UNA a la vez por marca (SiteLock), porque todos los jobs de una marca comparten el
  mismo clon del blog (un solo árbol de trabajo y una sola rama activa).
- el PR solo se abre con open_pr=True (decisión humana explícita)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import stages
from .models import Job, PostsPublishError
from .store import LockBusy, Queue, SiteLock

LANG_ORDER = ("es", "en")  # ES primero: EN depende del bundle ES ya fusionado
DEFAULT_WORKERS = 3


def prepare_all(root: Path, q: Queue, workers: int = DEFAULT_WORKERS) -> list[Job]:
    ids = [j.id for j in q.list() if j.state == "queued"]

    def one(job_id: str) -> Job | None:
        try:
            return stages.prepare_job(root, q, job_id)
        except PostsPublishError:
            return None  # transición inválida: otro proceso lo tomó; no es de este worker

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return [j for j in pool.map(one, ids) if j is not None]


def run_site(root: Path, site: str, *, workers: int = DEFAULT_WORKERS, open_pr: bool = False) -> dict:
    q = Queue(root, site)
    result: dict = {"site": site, "prepared": [j.id for j in prepare_all(root, q, workers)], "staged": [],
                    "pr": {}, "locked": False}
    lock = SiteLock(root, site)
    try:
        lock.acquire()
    except LockBusy:
        result["locked"] = True
        return result
    try:
        for lang in LANG_ORDER:
            ready = [j for j in q.list() if j.state == "ready" and j.lang == lang]
            if ready:
                result["staged"] += [j.id for j in stages.stage_batch(root, q, ready, touch=lock.touch)]
            if open_pr:
                staged = [j for j in q.list() if j.state == "staged" and j.lang == lang]
                url = stages.open_batch_pr(root, q, lang, staged) if staged else None
                if url:
                    result["pr"][lang] = url
                lock.touch()
    finally:
        lock.release()
    return result


def run_all(root: Path, sites: list[str], **kw) -> list[dict]:
    """Una marca no espera a la otra: cada una tiene su propio clon, su cola y su lock."""
    with ThreadPoolExecutor(max_workers=max(1, len(sites))) as pool:
        return list(pool.map(lambda s: run_site(root, s, **kw), sites))
