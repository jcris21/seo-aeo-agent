"""Localización: reutiliza la salida ES aprobada (runs/<slug>/final.md) para producir la versión EN.

No investiga ni re-redacta desde cero: el LLM adapta un artículo ya validado con el ángulo propio del
idioma (ver agents/<site>/localizer.<lang>.md). Todo lo que sale pasa por el mismo lint determinista (con la
config del idioma) y por un juez en ese idioma; las imágenes del bundle ES se reutilizan sin tocarlas."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Callable

from . import images_publish, pipeline, publish_hugo
from .config import cfg_for_lang, load_config, load_connectors, run_dir_for
from .context import build_pack
from .evals.lint import split_frontmatter
from .harness import Harness

_IMG = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


def image_refs(md: str) -> set[str]:
    """Archivos del page bundle que usa un artículo: `cover:` del front matter + imágenes locales del cuerpo."""
    fm, body = split_frontmatter(md)
    files = {m for m in _IMG.findall(body) if "/" not in m and "://" not in m}
    if fm.get("cover"):
        files.add(str(fm["cover"]))
    return files


def image_issues(es_md: str, en_md: str) -> list[str]:
    """Problemas deterministas de imágenes: la versión EN debe usar exactamente las mismas que la ES."""
    es_fm, _ = split_frontmatter(es_md)
    en_fm, _ = split_frontmatter(en_md)
    issues: list[str] = []
    if es_fm.get("cover") and en_fm.get("cover") != es_fm["cover"]:
        issues.append(f"el front matter debe conservar `cover: \"{es_fm['cover']}\"` (portada del bundle ES)")
    es_refs, en_refs = image_refs(es_md), image_refs(en_md)
    for f in sorted(es_refs - en_refs):
        issues.append(f"falta la imagen {f}: conserva el nombre de archivo y traduce solo el alt")
    for f in sorted(en_refs - es_refs):
        issues.append(f"imagen {f} no existe en el bundle ES: no inventes imágenes")
    return issues


def _read_es(root: Path, slug: str, site: str) -> tuple[Path, str]:
    run = run_dir_for(root, site, slug)
    try:
        state = json.loads((run / "status.json").read_text(encoding="utf-8"))
        es_md = (run / "final.md").read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SystemExit(f"localize: falta la salida ES de {slug} ({exc.filename}); corre `run` primero")
    if state.get("status") != "pass" or state.get("mock"):
        raise SystemExit(f"localize: el post ES debe estar en estado pass y no ser mock (hoy: {state.get('status')}, mock={state.get('mock')})")
    return run, es_md


def _user_prompt(keyword: str, ctx: str, es_md: str, es_keyword: str, links: list[str], feedback: list[str],
                 previous: str | None) -> str:
    user = (f"TARGET KEYWORD (EN): {keyword}\nSPANISH SOURCE KEYWORD: {es_keyword}\n\n<context>\n{ctx}\n</context>\n\n"
            f"<allowed_internal_links>\n" + "\n".join(links) + "\n</allowed_internal_links>\n\n"
            f"<spanish_article>\n{es_md}\n</spanish_article>")
    if feedback and previous:
        user += "\n\n<previous_english_draft>\n" + previous + "\n</previous_english_draft>\n<fix_these>\n- " + "\n- ".join(feedback) + "\n</fix_these>"
    return user


def _default_eval(lang: str) -> Callable:
    return lambda h, cfg, md, brief, site: pipeline.evaluate(h, cfg, md, brief, site, critic=f"critic.{lang}")


def localize_article(root: Path, slug: str, site: str, lang: str, keyword: str, *, h=None,
                     evaluate_fn: Callable | None = None) -> dict:
    run, es_md = _read_es(root, slug, site)
    cfg = cfg_for_lang(load_config(root, site), lang)
    out = run / lang
    out.mkdir(parents=True, exist_ok=True)
    h = h or Harness(cfg, load_connectors(root), root, out, site)
    evaluate_fn = evaluate_fn or _default_eval(lang)
    brief_path = run / "brief.json"
    es_keyword = json.loads(brief_path.read_text(encoding="utf-8")).get("keyword", "") if brief_path.exists() else ""
    ctx = build_pack(root, "localize", site).text
    system = pipeline.prompt(root, f"localizer.{lang}", site)
    links = sorted(p for p in pipeline.known_paths(root, cfg, site) if p != "/")
    feedback: list[str] = []
    previous: str | None = None
    attempts = 1 + int(cfg.get("loop", {}).get("max_revisions", 2))
    result: dict = {"passed": False}
    md = ""
    for n in range(1, attempts + 1):
        text = h.call("localize", system, _user_prompt(keyword, ctx, es_md, es_keyword, links, feedback, previous),
                      temperature=0.4, max_tokens=14000).text
        md = pipeline.strip_fence(text)
        (out / f"draft.v{n}.md").write_text(md + "\n", encoding="utf-8")
        img = image_issues(es_md, md)
        if img:
            result = {"lint": [{"code": "images", "message": m} for m in img], "judge": None, "passed": False}
            feedback = img
        else:
            result = evaluate_fn(h, cfg, md, {"keyword": keyword}, site)
            feedback = [i["message"] for i in result["lint"]] + list((result.get("judge") or {}).get("fixes", []))
        (out / f"eval.v{n}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        if result["passed"]:
            break
        previous = md
    status = "pass" if result["passed"] else "needs_human"
    (out / "final.md").write_text(md + "\n", encoding="utf-8")
    state = {"slug": slug, "lang": lang, "status": status, "keyword": keyword, "attempts": n,
             "mock": bool(h.is_mock("localize")), "feedback": feedback if not result["passed"] else []}
    (out / "status.json").write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def publish_locale(root: Path, slug: str, site: str, lang: str, *, force: bool = False) -> Path:
    """Escribe content/<lang>/posts/<slug>/ en el blog reutilizando los WebP del bundle ES. Todo o nada."""
    run = run_dir_for(root, site, slug) / lang
    try:
        state = json.loads((run / "status.json").read_text(encoding="utf-8"))
        md = (run / "final.md").read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SystemExit(f"publish --lang {lang}: falta {exc.filename}; corre `localize {slug} --lang {lang}` primero")
    if (state.get("mock") or state.get("status") != "pass") and not force:
        raise SystemExit(f"publish --lang {lang}: la versión {lang} de {slug} no pasó los evals (status={state.get('status')}, mock={state.get('mock')})")
    base_cfg = load_config(root, site)
    cfg = cfg_for_lang(base_cfg, lang)
    blog, _ = publish_hugo.blog_base(root, base_cfg)
    src = blog / base_cfg["publish"]["posts_dir"] / slug
    missing = sorted(f for f in image_refs(md) if not (src / f).is_file())
    if missing:
        raise SystemExit(f"publish --lang {lang}: faltan en el bundle ES ({src}): {', '.join(missing)}. Corre `images-publish {slug}` primero.")
    dest = publish_hugo.write_post(root, cfg, slug, publish_hugo.to_hugo_post(md, slug, cfg))
    try:
        for f in sorted(image_refs(md)):
            shutil.copyfile(src / f, dest.parent / f)
        problems = images_publish.verify_bundle(dest)
        if problems:
            raise SystemExit("publish --lang: el bundle quedó incompleto:\n" + "\n".join(problems))
    except BaseException:
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise
    return dest
