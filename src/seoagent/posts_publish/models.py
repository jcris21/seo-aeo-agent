"""posts-publish: el job (un post en un idioma de un sitio), sus estados y los errores que puede dar."""
from __future__ import annotations

import dataclasses
import datetime as dt
import re
from dataclasses import dataclass

STATES = ("queued", "preflight", "ready", "writing_bundle", "verifying", "staged", "opening_pr", "pr_open",
          "published", "failed", "cancelled")
TERMINAL = ("published", "cancelled")
# Estados que el dashboard muestra como "en curso" (hay un worker tocándolos).
ACTIVE = ("preflight", "writing_bundle", "verifying", "opening_pr")

_ALLOWED: dict[str, tuple[str, ...]] = {
    "queued": ("preflight", "cancelled", "failed"),
    "preflight": ("ready", "failed", "cancelled"),
    "ready": ("writing_bundle", "cancelled", "failed"),
    "writing_bundle": ("verifying", "failed"),
    "verifying": ("staged", "failed"),
    "staged": ("opening_pr", "failed"),
    "opening_pr": ("pr_open", "failed"),
    "pr_open": ("published", "failed"),
    "failed": ("queued", "staged", "cancelled"),
    "published": (),
    "cancelled": (),
}


class PostsPublishError(Exception):
    kind = "permanent"

    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.code = code


class PermanentError(PostsPublishError):
    """No se arregla reintentando: falta una aprobación, un lint, un archivo, una regla."""
    kind = "permanent"


class RetryableError(PostsPublishError):
    """Red, límites de tasa u otra falla transitoria: `retry` puede resolverla."""
    kind = "retryable"


def can_move(src: str, dst: str) -> bool:
    return dst in _ALLOWED.get(src, ())


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class Job:
    id: str
    site: str
    slug: str
    lang: str
    state: str = "queued"
    error: dict | None = None
    attempts: int = 0
    pr_url: str | None = None
    branch: str | None = None
    batch: str | None = None
    created: str = ""
    updated: str = ""

    def with_(self, **changes) -> "Job":
        return dataclasses.replace(self, updated=now_iso(), **changes)


_SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
_LANG = re.compile(r"[a-z]{2}")


def make_job(site: str, slug: str, lang: str, state: str = "queued") -> Job:
    """Valida lo que acaba siendo nombre de archivo y de carpeta (también corta `../` y caracteres raros)."""
    if not _SLUG.fullmatch(slug):
        raise PermanentError(f"slug inválido {slug!r}: solo minúsculas, números y guiones", code="bad_slug")
    if not _LANG.fullmatch(lang):
        raise PermanentError(f"idioma inválido {lang!r}: se espera un código de dos letras (es, en)", code="bad_lang")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", site):
        raise PermanentError(f"sitio inválido {site!r}", code="bad_site")
    ts = now_iso()
    return Job(id=f"{site}:{lang}:{slug}", site=site, slug=slug, lang=lang, state=state, created=ts, updated=ts)
