"""Dashboard local: una página HTML autocontenida (sin JS ni red) con los jobs de cada marca y su estado.

Se regenera con `posts-publish dashboard`; el navegador la refresca solo (meta refresh). Todo el texto va escapado
y los mensajes de error ya vienen con las claves enmascaradas (store.mask). Vive en runs/ (ignorado por git)."""
from __future__ import annotations

import dataclasses
import html
from collections import Counter
from pathlib import Path

from .models import ACTIVE, STATES, now_iso
from .store import Queue, mask

_COLORS = {"queued": "#6b7280", "preflight": "#2563eb", "ready": "#0891b2", "writing_bundle": "#2563eb",
           "verifying": "#2563eb", "staged": "#7c3aed", "opening_pr": "#2563eb", "pr_open": "#d97706",
           "published": "#16a34a", "failed": "#dc2626", "cancelled": "#9ca3af"}
_NEXT = {"queued": "`run`", "ready": "`run`", "staged": "`run --pr` (abre el PR)", "pr_open": "fusionar el PR y `sync`",
         "failed": "`retry`"}


def snapshot(root: Path, sites: list[str]) -> dict:
    out: dict = {"generated": now_iso(), "sites": {}}
    for site in sites:
        jobs = Queue(root, site).list()
        out["sites"][site] = {"counts": dict(Counter(j.state for j in jobs)), "jobs": [dataclasses.asdict(j) for j in jobs]}
    return out


def _badge(state: str) -> str:
    pulse = " ⟳" if state in ACTIVE else ""
    return f'<span class="b" style="background:{_COLORS.get(state, "#6b7280")}">{html.escape(state)}{pulse}</span>'


def _pr_link(url: str | None) -> str:
    if url and url.startswith("https://"):
        return f'<a href="{html.escape(url, quote=True)}">PR</a>'
    return "—"


def _row(j: dict) -> str:
    err = j.get("error") or {}
    detail = f'{err.get("kind", "")}/{err.get("code", "")}: {mask(err.get("message", ""))}' if err else ""
    nxt = _NEXT.get(j["state"], "")
    return ("<tr>" + "".join(f"<td>{c}</td>" for c in (
        html.escape(j["slug"]), html.escape(j["lang"]), _badge(j["state"]), j.get("attempts", 0), _pr_link(j.get("pr_url")),
        html.escape(j.get("updated", "")), f'<span class="e">{html.escape(detail)}</span>', html.escape(nxt))) + "</tr>")


def render(snap: dict) -> str:
    parts = ["<!doctype html><html lang='es'><head><meta charset='utf-8'><meta http-equiv='refresh' content='10'>",
             "<title>posts-publish</title><style>body{font:14px system-ui;margin:24px;color:#111}",
             "table{border-collapse:collapse;width:100%;margin:8px 0 24px}td,th{border-bottom:1px solid #e5e7eb;"
             "padding:6px 8px;text-align:left;vertical-align:top}.b{color:#fff;border-radius:10px;padding:2px 8px;"
             "font-size:12px}.e{color:#b91c1c}.c{display:inline-block;margin-right:12px}</style></head><body>",
             f"<h1>posts-publish</h1><p>Generado {html.escape(snap['generated'])} · se refresca cada 10 s</p>"]
    for site, data in snap["sites"].items():
        parts.append(f"<h2>{html.escape(site)}</h2><p>")
        parts += [f'<span class="c">{_badge(s)} {data["counts"].get(s, 0)}</span>' for s in STATES if data["counts"].get(s)]
        parts.append("</p>")
        if data["jobs"]:
            parts.append("<table><tr><th>post</th><th>idioma</th><th>estado</th><th>intentos</th><th>PR</th>"
                         "<th>actualizado</th><th>error</th><th>siguiente paso</th></tr>")
            parts += [_row(j) for j in data["jobs"]]
            parts.append("</table>")
        else:
            parts.append("<p>Sin jobs en la cola.</p>")
    parts.append("</body></html>")
    return "".join(parts)


def write_dashboard(root: Path, sites: list[str], out: Path | None = None) -> Path:
    target = out or (root / "runs" / "dashboard.html")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(snapshot(root, sites)), encoding="utf-8")
    return target
