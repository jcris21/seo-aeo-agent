"""Revisión humana registrada: `approve` deja runs/.../approved.json con el hash del texto; `posts-publish` lo exige.

El hash ignora las imágenes (línea `cover:` y `![..](..)`) para que images-publish no invalide la aprobación,
pero cualquier cambio de texto la invalida y obliga a revisar de nuevo."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path

from .config import run_dir_for

_IMG_LINE = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)\s*$")


def _dir(root: Path, site: str, slug: str, lang: str) -> Path:
    base = run_dir_for(root, site, slug)
    return base if lang == "es" else base / lang


def text_hash(md: str) -> str:
    lines = [ln.rstrip() for ln in md.replace("\r\n", "\n").split("\n")
             if not ln.startswith("cover:") and not _IMG_LINE.match(ln)]
    squeezed = re.sub(r"\n{2,}", "\n\n", "\n".join(lines)).strip()
    return hashlib.sha256(squeezed.encode("utf-8")).hexdigest()


def approve(root: Path, site: str, slug: str, lang: str, *, by: str) -> Path:
    if not by.strip():
        raise SystemExit("approve: --by NOMBRE es obligatorio (quién revisó el texto)")
    run = _dir(root, site, slug, lang)
    try:
        md = (run / "final.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SystemExit(f"approve: no existe {run / 'final.md'}")
    out = run / "approved.json"
    payload = {"by": by.strip(), "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "sha256": text_hash(md)}
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def check_approval(root: Path, site: str, slug: str, lang: str) -> tuple[bool, str]:
    run = _dir(root, site, slug, lang)
    try:
        saved = json.loads((run / "approved.json").read_text(encoding="utf-8"))
        md = (run / "final.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        return False, f"{slug} ({lang}) sin revisión humana registrada; corre `approve {slug} --lang {lang} --by NOMBRE`"
    if saved.get("sha256") != text_hash(md):
        return False, f"{slug} ({lang}): el texto cambió desde que {saved.get('by')} lo aprobó; revísalo y vuelve a correr `approve`"
    return True, f"aprobado por {saved.get('by')} el {saved.get('at')}"
