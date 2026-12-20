"""images-publish: junta originales generados + blog + draft en un solo paso, todo o nada.

Igual para creanovas y aileverest (el sitio sale de --site). Orden de operaciones:
  1. Valida TODO sin escribir: post en `pass` y no mock, originales resueltos a slots, alts (<= images.alt_max_chars),
     presets, encabezados presentes en final.md.
  2. Procesa a WebP en un directorio temporal (un fallo aquí no deja nada a medias).
  3. Copia al page bundle del blog y reescribe final.md (cover + imágenes interiores) de forma atómica.
Cualquier problema de validación se reporta junto, como ApplyError, sin tocar nada.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from .config import DEFAULT_SITE, load_config, run_dir_for
from .images import preset_for_ratio, process_image
from .publish_hugo import blog_base

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
COVER_ALIASES = {"cover", "portada"}
_IMG_LINE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
_HEADING = re.compile(r"^#{2,6}\s")


class ApplyError(ValueError):
    """Problema de validación o procesado; el mensaje lista todo lo que hay que corregir."""


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lstrip("#").strip()).casefold()


def _is_cover(slot: dict) -> bool:
    return slot.get("purpose") == "cover" or slot.get("after_heading") == "cover"


def resolve_sources(slots: list[dict], originals: Path, mapping: dict[str, str]) -> dict[str, Path]:
    """slot_id -> archivo original. Prioridad: --map; si no, el nombre del archivo es el id del slot (s1.png)
    o, para la portada, cover/portada. Reporta todos los problemas juntos."""
    files = {p.name: p for p in sorted(originals.iterdir()) if p.suffix.lower() in IMAGE_EXTS} if originals.is_dir() else {}
    problems: list[str] = []
    chosen: dict[str, Path] = {}
    for slot in slots:
        sid = slot["slot_id"]
        if sid in mapping:
            found = files.get(mapping[sid])
            if found is None:
                problems.append(f"{sid}: el archivo {mapping[sid]!r} no existe en {originals}")
            else:
                chosen[sid] = found
            continue
        stems = {sid.lower()} | (COVER_ALIASES if _is_cover(slot) else set())
        hits = [p for p in files.values() if p.stem.lower() in stems]
        if len(hits) == 1:
            chosen[sid] = hits[0]
        elif hits:
            problems.append(f"{sid}: hay varios candidatos ({', '.join(h.name for h in hits)}); usa --map {sid}=ARCHIVO")
        else:
            problems.append(f"{sid}: no encuentro su original; nómbralo {sid}.png/.jpg o usa --map {sid}=ARCHIVO")
    for name, n in Counter(p.name for p in chosen.values()).items():
        if n > 1:
            problems.append(f"{name} está asignado a más de un slot")
    if problems:
        raise ApplyError("\n".join(problems + [f"archivos en {originals}: {sorted(files) or 'ninguno'}"]))
    return chosen


def _find_heading(lines: list[str], heading: str) -> int:
    target = _norm(heading)
    heads = [(i, _norm(ln)) for i, ln in enumerate(lines) if _HEADING.match(ln)]
    exact = [i for i, h in heads if h == target]
    loose = [i for i, h in heads if h.startswith(target) or target.startswith(h)]
    hits = exact or loose
    if len(hits) != 1:
        raise ApplyError(f"no encuentro (o es ambiguo) el encabezado {heading!r} en final.md")
    return hits[0]


def insert_images(md: str, cover: str, inline: list[tuple[str, str, str]]) -> str:
    """Devuelve un final.md nuevo con `cover:` en el front matter y cada imagen interior (encabezado, archivo, alt)
    justo bajo su encabezado. Idempotente: quita primero lo que ya hubiera de esos archivos."""
    lines = md.split("\n")
    close = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if not lines or lines[0].strip() != "---" or close is None:
        raise ApplyError("final.md no tiene front matter")
    front = [ln for ln in lines[1:close] if not ln.startswith("cover:")]
    at = next((i for i, ln in enumerate(front) if ln.startswith("title:")), -1) + 1
    front.insert(at, f'cover: "{cover}"')
    names = {fname for _, fname, _ in inline}
    body: list[str] = []
    for ln in lines[close + 1:]:
        m = _IMG_LINE.fullmatch(ln.strip())
        if m and m.group(1) in names:
            if body and body[-1] == "":
                body.pop()
            continue
        body.append(ln)
    for heading, fname, alt in inline:
        idx = _find_heading(body, heading)
        body[idx + 1:idx + 1] = ["", f"![{alt}]({fname})"]
    return "\n".join([lines[0], *front, lines[close], *body])


def _read_json(path: Path, hint: str) -> dict:
    if not path.exists():
        raise ApplyError(f"falta {path} ({hint})")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ApplyError(f"{path} no es JSON válido: {exc}") from exc


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _plan_slots(slots: list[dict], alts: dict[str, str], max_alt: int, icfg: dict, problems: list[str]) -> list[dict]:
    out = []
    covers = [s for s in slots if _is_cover(s)]
    if len(covers) != 1:
        problems.append(f"el plan debe tener exactamente 1 portada y tiene {len(covers)}")
    for s in slots:
        sid, fname = s["slot_id"], str(s.get("filename", ""))
        alt = (alts.get(sid) or s.get("alt_es") or "").strip()
        if not fname.endswith(".webp") or "/" in fname or "\\" in fname:
            problems.append(f"{sid}: filename inválido {fname!r} (debe ser un nombre .webp sin ruta)")
        if not alt:
            problems.append(f"{sid}: falta el alt (alt_es en images.json o --alt {sid}=TEXTO)")
        elif len(alt) > max_alt:
            problems.append(f"{sid}: el alt mide {len(alt)} caracteres y el máximo es {max_alt} (usa --alt {sid}=TEXTO)")
        preset = "cover" if _is_cover(s) else preset_for_ratio(str(s.get("aspect_ratio", "")), icfg)
        if preset is None:
            problems.append(f"{sid}: ratio {s.get('aspect_ratio')!r} no corresponde a ningún preset")
        out.append({"slot_id": sid, "preset": preset, "file": fname, "alt": alt, "heading": s.get("after_heading", ""),
                    "cover": _is_cover(s)})
    return out


def apply_images(root: Path, slug: str, site: str = DEFAULT_SITE, *, mapping: dict[str, str] | None = None,
                 alts: dict[str, str] | None = None, dry_run: bool = False) -> dict:
    mapping, alts = dict(mapping or {}), dict(alts or {})
    cfg = load_config(root, site)
    run = run_dir_for(root, site, slug)
    status = _read_json(run / "status.json", "corre `run` primero")
    plan = _read_json(run / "images.json", f"corre `images {slug}` primero")
    final_path = run / "final.md"
    problems: list[str] = []
    if status.get("status") != "pass":
        problems.append(f"el post no está en 'pass' (status={status.get('status')!r}); revísalo antes de ponerle imágenes")
    if status.get("mock"):
        problems.append("el post es MOCK: no se publica")
    if not final_path.exists():
        raise ApplyError(f"falta {final_path}")
    slots = [s for s in plan.get("slots", []) if isinstance(s, dict)]
    if not slots:
        raise ApplyError("images.json no trae slots")
    ids = {s["slot_id"] for s in slots}
    problems += [f"--map/--alt apuntan a un slot que no existe: {k}" for k in sorted((set(mapping) | set(alts)) - ids)]
    icfg = cfg["images"]
    info = _plan_slots(slots, alts, int(icfg.get("alt_max_chars", 125)), icfg, problems)
    sources: dict[str, Path] = {}
    try:
        sources = resolve_sources(slots, run / "originals", mapping)
    except ApplyError as exc:
        problems.append(str(exc))
    new_md = ""
    cover = next((i for i in info if i["cover"]), None)
    if cover and not problems:
        try:
            new_md = insert_images(final_path.read_text(encoding="utf-8"), cover["file"],
                                   [(i["heading"], i["file"], i["alt"]) for i in info if not i["cover"]])
        except ApplyError as exc:
            problems.append(str(exc))
    if problems:
        raise ApplyError("\n".join(problems))

    base, is_repo = blog_base(root, cfg)
    dest = base / cfg["publish"]["posts_dir"] / slug
    report = {"slug": slug, "site": site, "dry_run": dry_run, "dest": str(dest), "final": str(final_path),
              "blog_is_repo": is_repo, "plan_issues": plan.get("issues", []),
              "slots": [{"slot_id": i["slot_id"], "preset": i["preset"], "file": i["file"],
                         "source": sources[i["slot_id"]].name} for i in info]}
    if dry_run:
        return report
    copied: list[Path] = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for entry, i in zip(report["slots"], info):
                try:
                    done = process_image(sources[i["slot_id"]], Path(tmp) / i["file"], i["preset"], icfg)
                except (ValueError, OSError) as exc:
                    raise ApplyError(f"{i['slot_id']}: {exc}") from exc
                entry["kb"], entry["size"] = done["kb"], done["size"]
            dest.mkdir(parents=True, exist_ok=True)
            for i in info:
                shutil.copyfile(Path(tmp) / i["file"], dest / i["file"])
                copied.append(dest / i["file"])
        _atomic_write(final_path, new_md)
    except Exception:
        for path in copied:
            path.unlink(missing_ok=True)
        raise
    return report


def verify_bundle(index_md: Path) -> list[str]:
    """Comprueba que cada imagen que cita el post publicado (cuerpo y og:image) exista junto a index.md."""
    text = index_md.read_text(encoding="utf-8")
    refs = [r for r in _IMG_LINE.findall(text) if not r.startswith(("http", "/"))]
    m = re.search(r"^images:\s*\n-\s*(\S+)", text, re.M)
    if m and not m.group(1).endswith("og-default.png"):
        refs.append(m.group(1).rsplit("/", 1)[-1])
    return [f"falta {r} junto a {index_md.name}" for r in refs if not (index_md.parent / r).exists()]
