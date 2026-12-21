"""Estado en disco de la cola: un JSON por job (escritura atómica), un log de eventos y un lock por marca.

Todo vive bajo runs/<site>/_queue/ (ignorado por git, repo público). El lock solo protege la fase que toca git
del clon del blog; la preparación (solo lectura) corre en paralelo."""
from __future__ import annotations

import dataclasses
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

from .models import Job, PermanentError, PostsPublishError, can_move, now_iso

_KEYS = re.compile(r"(AIza|AQ\.|sk-|tvly-|ghp_|github_pat_)[A-Za-z0-9_.\-]+")


def mask(text: str) -> str:
    """Oculta claves de API que pudieran venir en mensajes de error antes de guardarlas o mostrarlas."""
    return _KEYS.sub(lambda m: m.group(1) + "<KEY>", str(text))


def queue_dir(root: Path, site: str) -> Path:
    return root / "runs" / site / "_queue"


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class Queue:
    """Jobs de un sitio. Cada cambio de estado se valida (models._ALLOWED) y deja un evento."""

    def __init__(self, root: Path, site: str) -> None:
        self.site = site
        self.dir = queue_dir(root, site)
        self.jobs_dir = self.dir / "jobs"
        self.events_path = self.dir / "events.jsonl"
        self._mutex = threading.RLock()  # los hilos de preparación comparten esta instancia

    def _path(self, job_id: str) -> Path:
        _, lang, slug = job_id.split(":", 2)
        return self.jobs_dir / f"{lang}-{slug}.json"

    def _write(self, job: Job) -> Job:
        _atomic_write(self._path(job.id), json.dumps(dataclasses.asdict(job), indent=2, ensure_ascii=False) + "\n")
        return job

    def _event(self, job_id: str, src: str | None, dst: str, note: str = "") -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"ts": now_iso(), "job": job_id, "from": src, "to": dst, "note": mask(note)}, ensure_ascii=False)
        with self.events_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def add(self, job: Job) -> Job:
        with self._mutex:
            if self._path(job.id).exists():
                raise PermanentError(f"{job.id} ya está en la cola (usa retry o cancel)", code="duplicate")
            self._write(job)
            self._event(job.id, None, job.state, "enqueued")
            return job

    def get(self, job_id: str) -> Job:
        try:
            data = json.loads(self._path(job_id).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise PermanentError(f"{job_id} no está en la cola", code="unknown_job")
        return Job(**data)

    def list(self) -> list[Job]:
        if not self.jobs_dir.exists():
            return []
        return [Job(**json.loads(p.read_text(encoding="utf-8"))) for p in sorted(self.jobs_dir.glob("*.json"))]

    def move(self, job_id: str, dst: str, note: str = "", **fields) -> Job:
        with self._mutex:
            job = self.get(job_id)
            if not can_move(job.state, dst):
                raise PermanentError(f"transición inválida {job.state} -> {dst} en {job_id}", code="bad_transition")
            self._event(job_id, job.state, dst, note)
            return self._write(job.with_(state=dst, **fields))

    def fail(self, job_id: str, exc: PostsPublishError, **fields) -> Job:
        err = {"kind": exc.kind, "code": exc.code, "message": mask(exc)}
        return self.move(job_id, "failed", f"{exc.code}: {exc}", error=err, **fields)

    def retry(self, job_id: str) -> Job:
        job = self.get(job_id)
        if job.state != "failed":
            raise PermanentError(f"{job_id} está en {job.state}; solo se reintenta lo que falló", code="not_failed")
        # Si la rama ya se subió y solo faltó el PR, se reanuda desde staged (sin reescribir bundles).
        dst = "staged" if job.branch and (job.error or {}).get("code") == "pr_create" else "queued"
        return self.move(job_id, dst, "reintento", error=None, attempts=job.attempts + 1)


class LockBusy(PermanentError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="lock_busy")


class SiteLock:
    """Exclusión mutua por marca para la fase git. Un lock más viejo que `stale_s` se considera huérfano
    (el proceso murió); quien lo tenga vivo debe llamar a `touch()` entre pasos largos."""

    def __init__(self, root: Path, site: str, stale_s: float = 900.0) -> None:
        self.path = queue_dir(root, site) / "git.lock"
        self.stale_s = stale_s
        self._token = uuid.uuid4().hex

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    age = time.time() - self.path.stat().st_mtime
                except FileNotFoundError:
                    continue
                if age > self.stale_s:
                    self.path.unlink(missing_ok=True)  # huérfano
                    continue
                raise LockBusy(f"otra publicación de {self.path.parent.parent.name} está en curso (lock {self.path})")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(f"{os.getpid()} {self._token}\n")
            return
        raise LockBusy(f"no pude tomar el lock {self.path}")

    def touch(self) -> None:
        os.utime(self.path, None)

    def release(self) -> None:
        try:
            if self._token in self.path.read_text(encoding="utf-8"):
                self.path.unlink(missing_ok=True)
        except FileNotFoundError:
            pass

    def __enter__(self) -> "SiteLock":
        self.acquire()
        return self

    def __exit__(self, *exc) -> None:
        self.release()
