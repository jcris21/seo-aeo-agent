"""posts-publish: preflight, preparación concurrente, bundles todo-o-nada, PR en lote y reanudación.
Remoto git local (bare) y `gh` sustituido: nada sale a la red."""
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from seoagent import publish_hugo
from seoagent.approve import approve
from seoagent.config import load_config
from seoagent.posts_publish import stages, worker
from seoagent.posts_publish.models import make_job
from seoagent.posts_publish.preflight import check_job
from seoagent.posts_publish.store import Queue, SiteLock

ROOT = Path(__file__).resolve().parents[1]
SITE = "aileverest"
ES_MD = """---
title: "Costo de contratar una agencia de IA"
description: "d"
summary: "s"
tags: [a]
categories: [b]
---

# Costo de contratar una agencia de IA

Intro.

## Qué incluye

Texto.
"""
EN_MD = """---
title: "Cost of hiring an AI agency"
description: "d"
summary: "s"
tags: [a]
categories: [b]
cover: "{slug}-portada.webp"
---

# Cost of hiring an AI agency

Intro.

## What it includes

![Process]({slug}-inline.webp)

Text.
"""


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def _png(path):
    from PIL import Image
    Image.new("RGB", (1600, 1000), (200, 80, 40)).save(path)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    remote, blog, root = tmp_path / "remote.git", tmp_path / "LeverestBlog", tmp_path / "Seo"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(remote), str(blog)], check=True, capture_output=True)
    for k, v in (("user.email", "t@t"), ("user.name", "t")):
        _git(blog, "config", k, v)
    (blog / "hugo.toml").write_text("x", encoding="utf-8")
    _git(blog, "checkout", "-b", "main")
    _git(blog, "add", ".")
    _git(blog, "commit", "-m", "init")
    _git(blog, "push", "-u", "origin", "main")
    (root / "config").mkdir(parents=True)
    cfg = load_config(ROOT, SITE)
    cfg["publish"] = {**cfg["publish"], "blog_repo_path": str(blog)}
    (root / "config" / f"project.{SITE}.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    (root / "data" / SITE).mkdir(parents=True)
    calls = []
    monkeypatch.setattr(publish_hugo, "_gh_pr_create", lambda base, **kw: calls.append(kw) or "https://github.com/x/y/pull/1")
    monkeypatch.setattr(stages, "gh_authenticated", lambda: True)
    return {"root": root, "blog": blog, "remote": remote, "calls": calls}


def make_es(env, slug, *, approved=True, status="pass", originals=True):
    run = env["root"] / "runs" / SITE / slug
    (run / "originals").mkdir(parents=True)
    (run / "final.md").write_text(ES_MD, encoding="utf-8")
    (run / "status.json").write_text(json.dumps({"slug": slug, "status": status, "mock": False}), encoding="utf-8")
    plan = {"slots": [{"slot_id": "s1", "purpose": "cover", "after_heading": "cover", "aspect_ratio": "1.91:1",
                       "alt_es": "Portada de prueba", "filename": f"{slug}-portada.webp"},
                      {"slot_id": "s2", "purpose": "comprension", "after_heading": "Qué incluye", "aspect_ratio": "3:2",
                       "alt_es": "Diagrama de prueba", "filename": f"{slug}-inline.webp"}], "issues": []}
    (run / "images.json").write_text(json.dumps(plan), encoding="utf-8")
    if originals:
        _png(run / "originals" / "s1.png")
        _png(run / "originals" / "s2.png")
    if approved:
        approve(env["root"], SITE, slug, "es", by="Cris")
    return run


def test_preflight_ok_for_complete_es_job(env):
    make_es(env, "uno")
    assert check_job(env["root"], make_job(SITE, "uno", "es")) == []


def test_preflight_reports_all_problems_together(env):
    make_es(env, "dos", approved=False, status="needs_human")
    problems = check_job(env["root"], make_job(SITE, "dos", "es"))
    assert any("approve" in p for p in problems) and any("needs_human" in p for p in problems)


def test_preflight_blocks_missing_blog_clone_and_dirty_tree(env, tmp_path):
    make_es(env, "tres")
    (env["blog"] / "stray.txt").write_text("x", encoding="utf-8")
    assert any("sucio" in p for p in check_job(env["root"], make_job(SITE, "tres", "es")))
    (env["blog"] / "stray.txt").unlink()
    cfg_path = env["root"] / "config" / f"project.{SITE}.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg["publish"]["blog_repo_path"] = str(tmp_path / "no-existe")
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert any("clon" in p for p in check_job(env["root"], make_job(SITE, "tres", "es")))


def test_preflight_refuses_unsupported_language_for_creanovas(env):
    (env["root"] / "config" / "project.yaml").write_text((ROOT / "config" / "project.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    assert any("idioma" in p for p in check_job(env["root"], make_job("creanovas", "x", "en")))


def test_preflight_en_requires_es_merged_in_main(env):
    make_es(env, "cuatro")
    en = env["root"] / "runs" / SITE / "cuatro" / "en"
    en.mkdir()
    (en / "final.md").write_text(EN_MD.format(slug="cuatro"), encoding="utf-8")
    (en / "status.json").write_text(json.dumps({"status": "pass", "mock": False}), encoding="utf-8")
    approve(env["root"], SITE, "cuatro", "en", by="Cris")
    assert any("ES" in p and "main" in p for p in check_job(env["root"], make_job(SITE, "cuatro", "en")))
    bundle = env["blog"] / "content" / "es" / "posts" / "cuatro"
    bundle.mkdir(parents=True)
    for f in ("cuatro-portada.webp", "cuatro-inline.webp", "index.md"):
        (bundle / f).write_bytes(b"x")
    _git(env["blog"], "add", ".")
    _git(env["blog"], "commit", "-m", "es")
    assert check_job(env["root"], make_job(SITE, "cuatro", "en")) == []


# ---- preparación concurrente y fase de bundles ------------------------------------------------
def _enqueue(env, *slugs, lang="es"):
    q = Queue(env["root"], SITE)
    for s in slugs:
        q.add(make_job(SITE, s, lang))
    return q


def test_prepare_marks_ready_or_failed_with_reason(env):
    make_es(env, "ok1")
    make_es(env, "mal", approved=False)
    q = _enqueue(env, "ok1", "mal")
    worker.prepare_all(env["root"], q, workers=3)
    assert q.get(f"{SITE}:es:ok1").state == "ready"
    bad = q.get(f"{SITE}:es:mal")
    assert bad.state == "failed" and bad.error["kind"] == "permanent" and "approve" in bad.error["message"]


def test_stage_writes_bundles_for_ready_jobs_and_stops_before_pr(env):
    make_es(env, "a1")
    make_es(env, "a2")
    q = _enqueue(env, "a1", "a2")
    res = worker.run_site(env["root"], SITE, open_pr=False)
    assert {j.state for j in q.list()} == {"staged"}, [j.error for j in q.list()]
    assert res["pr"] == {}
    for s in ("a1", "a2"):
        d = env["blog"] / "content" / "es" / "posts" / s
        assert (d / "index.md").exists() and len(list(d.glob("*.webp"))) == 2
    assert env["calls"] == []  # nada hacia afuera


def test_stage_is_all_or_nothing_when_one_bundle_fails(env, monkeypatch):
    make_es(env, "b1")
    make_es(env, "b2")
    q = _enqueue(env, "b1", "b2")
    real = stages.verify_bundle

    def boom(dest):
        return ["falta x.webp"] if dest.parent.name == "b2" else real(dest)

    monkeypatch.setattr(stages, "verify_bundle", boom)
    worker.run_site(env["root"], SITE, open_pr=False)
    assert not (env["blog"] / "content" / "es" / "posts" / "b1").exists()  # revertido
    assert not (env["blog"] / "content" / "es" / "posts" / "b2").exists()
    states = {j.slug: j for j in q.list()}
    assert states["b2"].state == "failed" and states["b1"].state == "failed"
    assert states["b1"].error["code"] == "batch_rolled_back" and states["b1"].error["kind"] == "retryable"
    assert _git(env["blog"], "status", "--porcelain") == ""


def test_pr_opens_one_pr_per_lang_batch_and_returns_to_main(env):
    make_es(env, "c1")
    make_es(env, "c2")
    q = _enqueue(env, "c1", "c2")
    res = worker.run_site(env["root"], SITE, open_pr=True)
    assert list(res["pr"].values()) == ["https://github.com/x/y/pull/1"]
    assert {j.state for j in q.list()} == {"pr_open"} and {j.pr_url for j in q.list()} == {"https://github.com/x/y/pull/1"}
    assert _git(env["blog"], "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert "seo/es-batch" in _git(env["blog"], "ls-remote", "--heads", "origin")
    assert _git(env["blog"], "status", "--porcelain") == ""


def test_pr_create_failure_after_push_is_resumable(env, monkeypatch):
    make_es(env, "d1")
    q = _enqueue(env, "d1")

    def fail(base, **kw):
        if kw.get("head") is None:
            raise SystemExit("gh pr create falló (la rama ya se subió; abre el PR a mano o reintenta): 502")
        return "https://github.com/x/y/pull/9"

    monkeypatch.setattr(publish_hugo, "_gh_pr_create", fail)
    worker.run_site(env["root"], SITE, open_pr=True)
    j = q.get(f"{SITE}:es:d1")
    assert j.state == "failed" and j.error["code"] == "pr_create" and j.branch == "seo/es-d1"
    q.retry(j.id)
    assert q.get(j.id).state == "staged"
    res = worker.run_site(env["root"], SITE, open_pr=True)
    assert q.get(j.id).state == "pr_open" and q.get(j.id).pr_url.endswith("/pull/9")
    assert res["pr"]


def test_failure_before_push_drops_branch_and_allows_clean_retry(env, monkeypatch):
    make_es(env, "e1")
    q = _enqueue(env, "e1")
    real_gh = publish_hugo._gh_pr_create

    def push_fails(*a, **k):
        publish_hugo._run_git(env["blog"], "checkout", "-b", "seo/es-e1")
        raise SystemExit("git push -u origin seo/es-e1 falló: Could not resolve host")

    monkeypatch.setattr(stages, "open_pr_call", push_fails)
    worker.run_site(env["root"], SITE, open_pr=True)
    j = q.get(f"{SITE}:es:e1")
    assert j.state == "failed" and j.error["kind"] == "retryable"
    assert _git(env["blog"], "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert _git(env["blog"], "branch", "--list", "seo/es-e1") == ""
    assert _git(env["blog"], "status", "--porcelain") == ""
    monkeypatch.undo()
    monkeypatch.setattr(publish_hugo, "_gh_pr_create", lambda base, **kw: "https://github.com/x/y/pull/2")
    monkeypatch.setattr(stages, "gh_authenticated", lambda: True)
    q.retry(j.id)
    worker.run_site(env["root"], SITE, open_pr=True)
    assert q.get(j.id).state == "pr_open"
    assert real_gh


def test_second_publisher_cannot_enter_while_lock_held(env):
    make_es(env, "f1")
    _enqueue(env, "f1")
    with SiteLock(env["root"], SITE):
        res = worker.run_site(env["root"], SITE, open_pr=False)
    assert res["locked"] and Queue(env["root"], SITE).get(f"{SITE}:es:f1").state == "ready"


def test_sync_marks_merged_pr_published(env, monkeypatch):
    from seoagent import pipeline
    make_es(env, "g1")
    pipeline.write_backlog(env["root"], [{"slug": "g1", "status": "pass"}, {"slug": "otro", "status": "idea"}], SITE)
    q = _enqueue(env, "g1")
    worker.run_site(env["root"], SITE, open_pr=True)
    monkeypatch.setattr(stages, "pr_state", lambda url, cwd: "MERGED")
    stages.sync_site(env["root"], q)
    assert q.get(f"{SITE}:es:g1").state == "published"
    assert {r["slug"]: r["status"] for r in pipeline.read_backlog(env["root"], SITE)} == {"g1": "published", "otro": "idea"}


def test_sync_closed_pr_fails_permanently(env, monkeypatch):
    make_es(env, "h1")
    q = _enqueue(env, "h1")
    worker.run_site(env["root"], SITE, open_pr=True)
    monkeypatch.setattr(stages, "pr_state", lambda url, cwd: "CLOSED")
    stages.sync_site(env["root"], q)
    j = q.get(f"{SITE}:es:h1")
    assert j.state == "failed" and j.error["code"] == "pr_closed"
