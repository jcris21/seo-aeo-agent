"""CLI: python -m seoagent <command>. Runs fully offline with the default mock provider."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path

from . import images, images_publish, localize, measure, pipeline, publish_hugo
from .config import DEFAULT_SITE, agents_dir, cfg_for_lang, context_dir, data_dir, load_config, load_connectors, project_root, run_dir_for, stage_spec
from .posts_publish import commands as posts_commands


def _pairs(items: list[str] | None, flag: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in items or []:
        key, sep, value = item.partition("=")
        if not sep or not key.strip() or not value.strip():
            raise SystemExit(f"{flag} espera CLAVE=VALOR (recibí {item!r})")
        out[key.strip()] = value.strip()
    return out


def _images_publish(root, args, site: str) -> None:
    if args.dry_run and (args.publish or args.pr):
        raise SystemExit("images-publish: --dry-run no se combina con --publish/--pr")
    try:
        rep = images_publish.apply_images(root, args.slug, site, mapping=_pairs(args.map, "--map"),
                                          alts=_pairs(args.alt, "--alt"), dry_run=args.dry_run)
    except images_publish.ApplyError as exc:
        raise SystemExit(f"images-publish: NO se escribió nada.\n{exc}")
    print(f"{'DRY-RUN ' if args.dry_run else ''}OK [{site}] {args.slug} -> {rep['dest']}")
    for s in rep["slots"]:
        extra = f" {s['size'][0]}x{s['size'][1]} {s['kb']} KB" if "kb" in s else ""
        print(f"  {s['slot_id']} {s['preset']:6s} {s['source']} -> {s['file']}{extra}")
    for issue in rep["plan_issues"]:
        print(f"  aviso del plan: {issue}")
    if args.dry_run or not (args.publish or args.pr):
        return
    dest = pipeline.publish(root, args.slug, False, site)
    problems = images_publish.verify_bundle(dest)
    if problems:
        raise SystemExit("images-publish: el post quedó escrito pero NO se abrió PR:\n" + "\n".join(problems))
    print(dest)
    if args.pr:
        print(publish_hugo.open_pr(root, load_config(root, site), args.slug))


def _doctor(root, site: str) -> int:
    cfg, conn = load_config(root, site), load_connectors(root)
    print(f"root: {root}")
    print(f"site: {site}")
    for stage in ("brief", "draft", "judge", "aeo_probe"):
        s = stage_spec(cfg, stage)
        print(f"  {stage:10s} -> {s.get('provider')} / {s.get('model') or '-'}")
    for cap, keys in conn.get("env", {}).items():
        print(f"  {cap:12s} env: " + ", ".join(f"{k}={'set' if os.getenv(k) else 'missing'}" for k in keys))
    pub = cfg.get("publish", {})
    if pub:
        base, is_repo = publish_hugo.blog_base(root, cfg)
        print(f"  publish: {pub.get('target')} -> {base} ({'blog clone found' if is_repo else 'staging; clone the blog repo to ' + str(pub.get('blog_repo_path'))})")
    cdir, adir, ddir = context_dir(root, site), agents_dir(root, site), data_dir(root, site)
    for label, p in (("context/offer.md", cdir / "offer.md"), ("context/icp.md", cdir / "icp.md"),
                     ("context/entity-facts.md", cdir / "entity-facts.md"), ("agents/writer.md", adir / "writer.md"),
                     ("data/backlog.csv", ddir / "backlog.csv")):
        print(f"  {'ok     ' if p.exists() else 'MISSING'} {label} ({p})")
    return 0


def _publish_lang(root, args, site: str) -> int:
    """publish --lang: escribe todos los bundles localizados; solo si TODOS salen bien abre un único PR."""
    if args.branch and not args.pr:
        raise SystemExit("publish: --branch solo tiene sentido con --pr")
    for slug in args.slug:  # validar antes de escribir cualquier cosa del lote
        try:
            state = json.loads((run_dir_for(root, site, slug) / args.lang / "status.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise SystemExit(f"publish --lang {args.lang}: {slug} no tiene versión {args.lang}; corre `localize {slug} --lang {args.lang} --keyword ...`")
        if (state.get("status") != "pass" or state.get("mock")) and not args.force:
            raise SystemExit(f"publish --lang {args.lang}: {slug} no pasó los evals ({state.get('status')}); nada se escribió")
    for slug in args.slug:
        print(localize.publish_locale(root, slug, site, args.lang, force=args.force))
    if args.pr:
        cfg = cfg_for_lang(load_config(root, site), args.lang)
        branch = args.branch or (f"seo/{args.lang}-{args.slug[0]}" if len(args.slug) == 1 else f"seo/{args.lang}-batch")
        msg = f"content({args.lang}): add {len(args.slug)} localized post(s): " + ", ".join(args.slug)
        print(publish_hugo.open_pr(root, cfg, args.slug[0], branch=branch, slugs=list(args.slug), message=msg))
    return 0


def main(argv: list[str] | None = None) -> int:
    root = project_root()
    ap = argparse.ArgumentParser(prog="seoagent")
    ap.add_argument("--site", default=DEFAULT_SITE,
                    help=f"site profile to run against (default: {DEFAULT_SITE}); must come before the subcommand")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    r = sub.add_parser("research")
    r.add_argument("--limit", type=int, default=20)
    for name in ("brief", "run", "publish"):
        p = sub.add_parser(name)
        p.add_argument("slug", nargs="+" if name == "publish" else None)
        if name == "publish":
            p.add_argument("--force", action="store_true")
            p.add_argument("--pr", action="store_true", help="open a PR in the blog repo (outward-facing)")
            p.add_argument("--lang", help="publica la versión localizada (p. ej. en) reutilizando las imágenes ES; admite varios slugs en un solo PR")
            p.add_argument("--branch", help="rama del PR (solo con --lang; default seo/<lang>-<slug> o seo/<lang>-batch)")
    lo = sub.add_parser("localize", help="adapta el post ES aprobado a otro idioma (ángulo propio) -> runs/<slug>/<lang>/")
    lo.add_argument("slug")
    lo.add_argument("--lang", required=True, help="idioma destino (definido en `locales` de la config; hoy: en)")
    lo.add_argument("--keyword", required=True, help="keyword objetivo en ese idioma (va en título, H1 y primer párrafo)")
    im = sub.add_parser("images", help="plan how many images the post needs, where, and the Nano Banana prompts")
    im.add_argument("slug")
    im.add_argument("--file", help="markdown to analyse instead of runs/<slug>/final.md (e.g. the published post)")
    ip = sub.add_parser("images-process", help="crop/resize/convert an image to a standard preset (WebP, no metadata)")
    ip.add_argument("src")
    ip.add_argument("dst", help="output .webp path (e.g. the post's page-bundle folder)")
    ip.add_argument("--preset", required=True, help="cover | inline | portrait (see images.presets in config/project.yaml)")
    ip.add_argument("--zoom", type=float, default=1.0, help=">1 crops closer on the subject")
    ip.add_argument("--focus", type=float, nargs=2, default=(0.5, 0.5), metavar=("X", "Y"), help="crop centre as fractions 0-1")
    ipub = sub.add_parser("images-publish", help="originales -> WebP en el blog correcto + imágenes en final.md (todo o nada)")
    ipub.add_argument("slug")
    ipub.add_argument("--map", action="append", metavar="SLOT=ARCHIVO", help="original de un slot (si no se llama s1.png, s2.jpg, cover.png)")
    ipub.add_argument("--alt", action="append", metavar="SLOT=TEXTO", help="reemplaza el alt_es del plan")
    ipub.add_argument("--dry-run", action="store_true", help="solo valida y muestra qué haría; no escribe nada")
    ipub.add_argument("--publish", action="store_true", help="además escribe index.md en el blog (como `publish`)")
    ipub.add_argument("--pr", action="store_true", help="además abre el PR (implica --publish; HUMANO revisa; solo si el usuario lo pide)")
    m = sub.add_parser("measure")
    m.add_argument("--gsc", required=True, help="path to a GSC export CSV, relative to project root")
    sub.add_parser("aeo-probe")
    posts_commands.add_parsers(sub)
    args = ap.parse_args(argv)
    site = args.site

    if args.cmd in ("approve", "posts-publish"):
        return posts_commands.handle(root, args, site)
    if args.cmd == "doctor":
        return _doctor(root, site)
    if args.cmd == "research":
        for row in pipeline.research(root, args.limit, site)[:10]:
            print(f"{row.get('score') or '-':>6}  {row['status']:10s} {row['slug']}")
    elif args.cmd == "brief":
        print(json.dumps(pipeline.run_brief(root, args.slug, site), indent=2, ensure_ascii=False))
    elif args.cmd == "run":
        print(json.dumps(pipeline.run_article(root, args.slug, site), indent=2))
    elif args.cmd == "images":
        res = images.run_images(root, args.slug, args.file, site)
        print(f"{'OK' if res['passed'] else 'ISSUES'}: {len(res['slots'])} imágenes (cupo {res['target_count']}, {res['words']} palabras)")
        for s in res["slots"]:
            print(f"  {s['slot_id']} {s['source']:10s} {s['aspect_ratio']:6s} tras «{s['after_heading']}»")
        for i in res["issues"]:
            print(f"  ! {i}")
        print(f"-> {run_dir_for(root, site, args.slug)}/images.md")
        return 0 if res["passed"] else 1
    elif args.cmd == "images-process":
        res = images.process_image(Path(args.src), Path(args.dst), args.preset, load_config(root, site)["images"],
                                   zoom=args.zoom, focus=tuple(args.focus))
        print(f"{args.dst}: {res['preset']} {res['size'][0]}x{res['size'][1]} {res['kb']} KB (calidad {res['quality']})")
    elif args.cmd == "localize":
        st = localize.localize_article(root, args.slug, site, args.lang, args.keyword)
        print(f"{st['status'].upper()} ({args.lang}, {st['attempts']} intento(s)) -> {run_dir_for(root, site, args.slug) / args.lang}")
        for f in st["feedback"]:
            print(f"  ! {f}")
        return 0 if st["status"] == "pass" else 1
    elif args.cmd == "publish" and args.lang:
        return _publish_lang(root, args, site)
    elif args.cmd == "publish":
        if len(args.slug) != 1:
            raise SystemExit("publish: sin --lang se publica un slug por vez")
        dest = pipeline.publish(root, args.slug[0], args.force, site)
        print(dest)
        if args.pr:
            print(publish_hugo.open_pr(root, load_config(root, site), args.slug[0]))
    elif args.cmd == "images-publish":
        if args.pr:
            args.publish = True
        _images_publish(root, args, site)
    elif args.cmd == "measure":
        ddir = data_dir(root, site)
        opps = measure.opportunities(measure.read_gsc(root / args.gsc))
        (ddir / "metrics" / "opportunities.json").write_text(json.dumps(opps, indent=2), encoding="utf-8")
        for o in opps[:15]:
            print(f"{o['position']:>5.1f}  imp={o['impressions']:<6.0f} {o['key'][:50]:50s} {o['action']}")
    elif args.cmd == "aeo-probe":
        ddir = data_dir(root, site)
        h, cfg = pipeline.make_harness(root, "_aeo", site)
        with (ddir / "aeo_queries.csv").open(encoding="utf-8", newline="") as fh:
            queries = [r["query"] for r in csv.DictReader(fh)]
        rows = measure.aeo_probe(h, cfg, queries)
        out = ddir / "metrics" / f"aeo_probe_{dt.date.today().isoformat()}.csv"
        with out.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"share-of-model: {sum(r['mentioned'] for r in rows) / len(rows):.0%} ({len(rows)} queries) -> {out}")
    return 0
