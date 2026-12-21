"""Subcomandos `approve` y `posts-publish ...` (el parser y los manejadores; cli.py solo delega)."""
from __future__ import annotations

import json
from pathlib import Path

from .. import approve as approve_mod
from ..config import DEFAULT_SITE
from . import dashboard, importer, stages, worker
from .models import PermanentError, PostsPublishError, make_job
from .store import Queue

SUBCOMMANDS = ("enqueue", "run", "status", "retry", "cancel", "sync", "import-published", "dashboard")


def all_sites(root: Path) -> list[str]:
    names = [DEFAULT_SITE if p.name == "project.yaml" else p.name[len("project."):-len(".yaml")]
             for p in sorted((root / "config").glob("project*.yaml"))]
    return sorted(set(names))


def add_parsers(sub) -> None:
    ap = sub.add_parser("approve", help="registra que un humano revisó el texto de un post (lo exige posts-publish)")
    ap.add_argument("slug", nargs="+")
    ap.add_argument("--lang", default="es")
    ap.add_argument("--by", required=True, help="quién lo revisó")
    pp = sub.add_parser("posts-publish", help="cola de publicación ES/EN con estados (ver docs/posts-publish.md)")
    pp.add_argument("--all-sites", action="store_true", help="aplica a todas las marcas (default: solo --site)")
    ps = pp.add_subparsers(dest="pp_cmd", required=True)
    e = ps.add_parser("enqueue", help="encola posts aprobados")
    e.add_argument("slug", nargs="+")
    e.add_argument("--lang", default="es")
    r = ps.add_parser("run", help="prepara (hasta 3 en paralelo por marca) y escribe los bundles; con --pr abre el PR")
    r.add_argument("--pr", action="store_true", help="abre un PR por lote e idioma (HUMANO revisa; solo si el usuario lo pide)")
    r.add_argument("--workers", type=int, default=worker.DEFAULT_WORKERS)
    st = ps.add_parser("status")
    st.add_argument("--json", action="store_true")
    for name in ("retry", "cancel"):
        p = ps.add_parser(name)
        p.add_argument("slug", nargs="+")
        p.add_argument("--lang", default="es")
    ps.add_parser("sync", help="marca como publicados los PR fusionados y actualiza main del clon")
    ip = ps.add_parser("import-published", help="importa lo que ya está en main del blog (o slugs concretos con --lang)")
    ip.add_argument("slug", nargs="*")
    ip.add_argument("--lang", default="es")
    ds = ps.add_parser("dashboard", help="genera runs/dashboard.html")
    ds.add_argument("--out")


def _sites(root: Path, args, site: str) -> list[str]:
    return all_sites(root) if args.all_sites else [site]


def _job_ids(args, site: str) -> list[str]:
    return [f"{site}:{args.lang}:{s}" for s in args.slug]


def _status(root: Path, sites: list[str], as_json: bool) -> None:
    snap = dashboard.snapshot(root, sites)
    if as_json:
        print(json.dumps(snap, indent=2, ensure_ascii=False))
        return
    for site, data in snap["sites"].items():
        print(f"[{site}] " + (", ".join(f"{k}={v}" for k, v in sorted(data["counts"].items())) or "cola vacía"))
        for j in data["jobs"]:
            err = j["error"]
            print(f"  {j['state']:14s} {j['lang']} {j['slug']}" + (f"  ! {err['kind']}/{err['code']}: {err['message']}" if err else "")
                  + (f"  {j['pr_url']}" if j["pr_url"] else ""))


def handle(root: Path, args, site: str) -> int:
    if args.cmd == "approve":
        for slug in args.slug:
            print(approve_mod.approve(root, site, slug, args.lang, by=args.by))
        return 0
    try:
        return _handle_pp(root, args, site)
    except PostsPublishError as exc:
        raise SystemExit(f"posts-publish: {exc}")


def _handle_pp(root: Path, args, site: str) -> int:
    sites, cmd = _sites(root, args, site), args.pp_cmd
    if cmd == "enqueue":
        for slug in args.slug:
            Queue(root, site).add(make_job(site, slug, args.lang))
            print(f"encolado {site}:{args.lang}:{slug}")
    elif cmd == "run":
        results = worker.run_all(root, sites, workers=args.workers, open_pr=args.pr)
        for res in results:
            print(f"[{res['site']}] preparados={len(res['prepared'])} bundles={len(res['staged'])} PR={res['pr'] or '-'}"
                  + (" (otra publicación en curso: lock ocupado)" if res["locked"] else ""))
        _status(root, sites, False)
        return 1 if any(j.state == "failed" for s in sites for j in Queue(root, s).list()) else 0
    elif cmd == "status":
        _status(root, sites, args.json)
    elif cmd in ("retry", "cancel"):
        for job_id in _job_ids(args, site):
            q = Queue(root, site)
            job = q.retry(job_id) if cmd == "retry" else _cancel(q, job_id)
            print(f"{job.id} -> {job.state}")
    elif cmd == "sync":
        for s in sites:
            for j in stages.sync_site(root, Queue(root, s)):
                print(f"{j.id} -> {j.state}")
    elif cmd == "import-published":
        for s in sites:
            items = [(slug, args.lang) for slug in args.slug] if args.slug else importer.detect_published(root, s)
            print(f"[{s}] importados: {importer.import_published(root, s, items) or 'nada nuevo'}")
    elif cmd == "dashboard":
        print(dashboard.write_dashboard(root, sites, Path(args.out) if args.out else None))
    return 0


def _cancel(q: Queue, job_id: str):
    job = q.get(job_id)
    if job.state in ("staged", "opening_pr", "writing_bundle", "verifying"):
        raise PermanentError(f"{job_id} ya tiene bundles escritos en el blog ({job.state}); ábrelo con `run --pr` o "
                             "descarta el árbol del blog a mano antes de cancelar", code="cancel_staged")
    return q.move(job_id, "cancelled", "cancelado por el usuario")
