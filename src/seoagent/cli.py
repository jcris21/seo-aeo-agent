"""CLI: python -m seoagent <command>. Runs fully offline with the default mock provider."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path

from . import images, measure, pipeline, publish_hugo
from .config import DEFAULT_SITE, agents_dir, context_dir, data_dir, load_config, load_connectors, project_root, run_dir_for, stage_spec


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
        p.add_argument("slug")
        if name == "publish":
            p.add_argument("--force", action="store_true")
            p.add_argument("--pr", action="store_true", help="open a PR in the blog repo (outward-facing)")
    im = sub.add_parser("images", help="plan how many images the post needs, where, and the Nano Banana prompts")
    im.add_argument("slug")
    im.add_argument("--file", help="markdown to analyse instead of runs/<slug>/final.md (e.g. the published post)")
    ip = sub.add_parser("images-process", help="crop/resize/convert an image to a standard preset (WebP, no metadata)")
    ip.add_argument("src")
    ip.add_argument("dst", help="output .webp path (e.g. the post's page-bundle folder)")
    ip.add_argument("--preset", required=True, help="cover | inline | portrait (see images.presets in config/project.yaml)")
    ip.add_argument("--zoom", type=float, default=1.0, help=">1 crops closer on the subject")
    ip.add_argument("--focus", type=float, nargs=2, default=(0.5, 0.5), metavar=("X", "Y"), help="crop centre as fractions 0-1")
    m = sub.add_parser("measure")
    m.add_argument("--gsc", required=True, help="path to a GSC export CSV, relative to project root")
    sub.add_parser("aeo-probe")
    args = ap.parse_args(argv)
    site = args.site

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
    elif args.cmd == "publish":
        dest = pipeline.publish(root, args.slug, args.force, site)
        print(dest)
        if args.pr:
            print(publish_hugo.open_pr(root, load_config(root, site), args.slug))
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
