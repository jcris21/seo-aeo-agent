"""Image step: deterministic plan (how many + where) -> one LLM call (choose + write prompts) -> deterministic lint.

The model never decides the budget: `plan()` fixes the maximum count and the candidate sections; `lint_plan()` rejects
anything outside those rules. Generation of the pixels itself is human (or a later connector); this step only plans.
"""
from __future__ import annotations

import io
import json
import re
from pathlib import Path

from .config import DEFAULT_SITE, run_dir_for
from .context import build_pack
from .pipeline import make_harness, prompt

FILENAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\.webp$")
SOURCES = ("generate", "real_asset")


def preset_for_ratio(ratio: str, icfg: dict) -> str | None:
    return next((name for name, p in icfg["presets"].items() if p["ratio"] == ratio), None)


def process_image(src: Path, dst: Path, preset: str, icfg: dict, *, zoom: float = 1.0,
                  focus: tuple[float, float] = (0.5, 0.5)) -> dict:
    """Crop to the preset ratio, resize to its stored size, strip metadata and encode WebP under the preset's budget.

    `zoom` > 1 shrinks the crop window (closer on the subject); `focus` is the window centre as fractions of the image.
    """
    from PIL import Image  # local import: Pillow is only needed for this step

    if preset not in icfg["presets"]:
        raise ValueError(f"preset desconocido: {preset!r} (válidos: {sorted(icfg['presets'])})")
    spec = icfg["presets"][preset]
    tw, th = spec["size"]
    im = Image.open(src).convert("RGB")
    w, h = im.size
    ratio = tw / th
    cw, ch = (h * ratio, h) if w / h > ratio else (w, w / ratio)
    cw, ch = cw / max(zoom, 1.0), ch / max(zoom, 1.0)
    left = min(max(focus[0] * w - cw / 2, 0), w - cw)
    top = min(max(focus[1] * h - ch / 2, 0), h - ch)
    box = tuple(round(v) for v in (left, top, left + cw, top + ch))
    out = im.crop(box).resize((tw, th), Image.LANCZOS)  # a fresh image carries no EXIF/ICC metadata
    budget = int(spec["max_kb"]) * 1024
    for quality in range(90, 39, -5):
        buf = io.BytesIO()
        out.save(buf, "WEBP", quality=quality, method=6)
        if buf.tell() <= budget:
            dst.write_bytes(buf.getvalue())
            return {"preset": preset, "size": [tw, th], "kb": round(buf.tell() / 1024), "quality": quality, "crop": list(box)}
    raise ValueError(f"no cabe en max_kb={spec['max_kb']} ni a calidad 40: simplifique la imagen")


def split_front_matter(md: str) -> tuple[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", md.strip(), re.S)
    return (m.group(1), m.group(2)) if m else ("", md)


def _title(front: str) -> str:
    m = re.search(r'^title:\s*"?(.+?)"?\s*$', front, re.M)
    return m.group(1) if m else ""


def _word_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


def _sections(body: str) -> list[dict]:
    """H2 sections. Heading lines are not counted; the text under an H3 counts toward its parent H2."""
    sections: list[dict] = []
    texts: list[list[str]] = []
    for line in body.splitlines():
        h2 = re.match(r"^##\s+(?!#)(.+?)\s*$", line)
        if h2:
            sections.append({"heading": h2.group(1), "words": 0})
            texts.append([])
        elif sections and not line.startswith("#"):
            sections[-1]["words"] += _word_count(line)
            texts[-1].append(line)
    return [{**s, "text": "\n".join(t)} for s, t in zip(sections, texts)]


def plan(md: str, icfg: dict) -> dict:
    """Deterministic budget and candidate sections for an article."""
    _, body = split_front_matter(md)
    words = _word_count(body)
    target = min(int(icfg["max_images"]), max(1, words // int(icfg["words_per_image"])))
    skip = [s.lower() for s in icfg.get("skip_headings", [])]
    cases = [c.lower() for c in icfg.get("real_cases", [])]
    candidates = [
        {"heading": s["heading"], "words": s["words"], "real_case": any(c in s["text"].lower() for c in cases)}
        for s in _sections(body)
        if s["words"] >= int(icfg["min_section_words"]) and not any(k in s["heading"].lower() for k in skip)
    ]
    return {"words": words, "target_count": target, "candidates": candidates}


def lint_plan(slots: list[dict], pl: dict, icfg: dict) -> list[str]:
    issues: list[str] = []
    heads = {c["heading"] for c in pl["candidates"]} | {"cover"}
    real_case_heads = {c["heading"] for c in pl["candidates"] if c.get("real_case")}
    if not any(s.get("after_heading") == "cover" for s in slots):
        issues.append("no_cover: falta la portada (after_heading='cover')")
    if len(slots) > pl["target_count"]:
        issues.append(f"too_many: {len(slots)} imágenes > cupo {pl['target_count']}")
    seen: set[str] = set()
    forbidden = [t.lower() for t in icfg.get("forbid_in_prompt", [])]
    for s in slots:
        sid = s.get("slot_id", "?")
        if s.get("source") not in SOURCES:
            issues.append(f"{sid} source: debe ser {SOURCES}")
        if s.get("after_heading") not in heads:
            issues.append(f"{sid} unknown_heading: {s.get('after_heading')!r}")
        elif s["after_heading"] in seen:
            issues.append(f"{sid} duplicate_heading: {s['after_heading']!r}")
        seen.add(s.get("after_heading", ""))
        if s.get("aspect_ratio") not in icfg["aspect_ratios"]:
            issues.append(f"{sid} aspect_ratio: {s.get('aspect_ratio')!r} no permitido")
        alt = (s.get("alt_es") or "").strip()
        if not alt:
            issues.append(f"{sid} alt_empty")
        elif len(alt) > int(icfg["alt_max_chars"]):
            issues.append(f"{sid} alt_too_long: {len(alt)} > {icfg['alt_max_chars']}")
        if not FILENAME_RE.match(s.get("filename") or ""):
            issues.append(f"{sid} filename: use minúsculas-con-guiones.webp")
        if s.get("source") == "generate" and s.get("after_heading") in real_case_heads:
            issues.append(f"{sid} real_case_generated: la sección cuenta un caso real; usa source='real_asset'")
        if s.get("source") == "generate":
            p = (s.get("prompt") or "").strip()
            if not p:
                issues.append(f"{sid} prompt_empty")
            hit = [t for t in forbidden if t in p.lower()]
            if hit:
                issues.append(f"{sid} forbidden_prompt_term: {hit}")
    return issues


def _checklist(slug: str, slots: list[dict], issues: list[str], pl: dict) -> str:
    lines = [f"# Plan de imágenes: {slug}", "",
             f"Palabras: {pl['words']} · cupo: {pl['target_count']} · imágenes planeadas: {len(slots)}", ""]
    for s in slots:
        lines += [f"## {s['slot_id']} · {s['purpose']} · tras «{s['after_heading']}» · {s['aspect_ratio']} · {s['source']}",
                  f"- Archivo: `{s['filename']}`", f"- Alt: {s['alt_es']}"]
        if s.get("caption_es"):
            lines.append(f"- Pie: {s['caption_es']}")
        if s["source"] == "generate":
            lines += ["- Prompt (Nano Banana):", "", f"  > {s['prompt']}", "", f"- Evitar: {s.get('avoid', '')}"]
        if s.get("risk_flags"):
            lines.append(f"- Riesgos: {', '.join(s['risk_flags'])}")
        lines.append("")
    lines += ["## Revisión humana antes de publicar", "- [ ] Sin rostros detallados ni menores identificables",
              "- [ ] Sin texto dentro de la imagen", "- [ ] WebP < 100 KB, con width/height", "- [ ] Casos reales: solo material real aprobado"]
    if issues:
        lines += ["", "## Problemas del lint", *[f"- {i}" for i in issues]]
    return "\n".join(lines) + "\n"


def _source_markdown(root: Path, slug: str, file: str | None, site: str = DEFAULT_SITE) -> str:
    path = Path(file) if file else run_dir_for(root, site, slug) / "final.md"
    if not path.exists():
        raise SystemExit(f"no encuentro el artículo: {path} (usa --file para apuntar al .md)")
    return path.read_text(encoding="utf-8")


def run_images(root: Path, slug: str, file: str | None = None, site: str = DEFAULT_SITE) -> dict:
    md = _source_markdown(root, slug, file, site)
    h, cfg = make_harness(root, slug, site)
    icfg = cfg["images"]
    pl = plan(md, icfg)
    front, body = split_front_matter(md)
    ctx = build_pack(root, "images", site)
    user = (f"SLUG: {slug}\n\n<context>\n{ctx.text}\n</context>\n\n<plan>\n{json.dumps(pl, ensure_ascii=False)}\n</plan>\n\n"
            f"<post>\nTÍTULO: {_title(front)}\n\n{body}\n</post>")
    data = h.call_json("images", prompt(root, "image_director", site), user, ("slots",), max_tokens=6000)
    slots = [s for s in data["slots"] if isinstance(s, dict)]
    issues = lint_plan(slots, pl, icfg) if slots else ["no_slots: el director no devolvió imágenes (¿falta visual-style.md?)"]
    result = {"slug": slug, "passed": not issues, "issues": issues, "target_count": pl["target_count"],
              "words": pl["words"], "rationale": data.get("rationale", ""), "slots": slots, "mock": h.is_mock("images")}
    (h.run_dir / "images.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (h.run_dir / "images.md").write_text(_checklist(slug, slots, issues, pl), encoding="utf-8")
    return result
