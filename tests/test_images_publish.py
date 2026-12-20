"""images-publish: originales -> WebP en el page bundle del blog + imágenes enlazadas en final.md.
Todo o nada: si algo falla en la validación, no se escribe nada. Sin red ni LLM."""
import json
import subprocess
from pathlib import Path

import pytest
import yaml
from PIL import Image

from seoagent import images_publish as ip
from seoagent import publish_hugo
from seoagent.config import load_config

ROOT = Path(__file__).resolve().parents[1]
SLUG = "mi-post"
FINAL = """---
title: "Mi post de prueba"
description: "x"
---

# Mi post de prueba

Intro.

## Primera sección

Texto uno.

## Segunda sección: con dos puntos

Texto dos.
"""


def _slots():
    return [
        {"slot_id": "s1", "purpose": "cover", "after_heading": "cover", "aspect_ratio": "1.91:1",
         "filename": "mi-post-portada.webp", "alt_es": "Portada abstracta del post"},
        {"slot_id": "s2", "purpose": "inline", "after_heading": "Segunda sección: con dos puntos",
         "aspect_ratio": "3:2", "filename": "mi-post-segunda.webp", "alt_es": "Diagrama de la segunda sección"},
    ]


def _png(path: Path, size=(1600, 900), color=(30, 60, 90)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path)


@pytest.fixture()
def project(tmp_path):
    root, blog = tmp_path / "root", tmp_path / "blog"
    blog.mkdir()
    (blog / "hugo.toml").write_text("baseURL = 'x'\n", encoding="utf-8")
    (root / "config").mkdir(parents=True)
    cfg = load_config(ROOT, "aileverest")
    cfg["publish"] = {**cfg["publish"], "blog_repo_path": str(blog)}
    (root / "config" / "project.aileverest.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    run = root / "runs" / "aileverest" / SLUG
    (run / "originals").mkdir(parents=True)
    (run / "final.md").write_text(FINAL, encoding="utf-8")
    (run / "status.json").write_text(json.dumps({"slug": SLUG, "status": "pass", "mock": False}), encoding="utf-8")
    (run / "images.json").write_text(json.dumps({"slug": SLUG, "passed": True, "issues": [], "slots": _slots()}), encoding="utf-8")
    return {"root": root, "blog": blog, "run": run, "bundle": blog / cfg["publish"]["posts_dir"] / SLUG}


# ---- resolve_sources -------------------------------------------------------------------------
def test_resolve_by_slot_id_and_cover_alias(tmp_path):
    _png(tmp_path / "cover.png")
    _png(tmp_path / "S2.JPG")
    got = ip.resolve_sources(_slots(), tmp_path, {})
    assert got["s1"].name == "cover.png" and got["s2"].name == "S2.JPG"


def test_resolve_reports_every_missing_slot_with_a_hint(tmp_path):
    _png(tmp_path / "foto-cualquiera.png")
    with pytest.raises(ip.ApplyError) as err:
        ip.resolve_sources(_slots(), tmp_path, {})
    msg = str(err.value)
    assert "s1" in msg and "s2" in msg and "--map" in msg and "foto-cualquiera.png" in msg


def test_resolve_mapping_wins_and_rejects_reuse_or_missing_files(tmp_path):
    _png(tmp_path / "a.png")
    _png(tmp_path / "b.png")
    assert ip.resolve_sources(_slots(), tmp_path, {"s1": "a.png", "s2": "b.png"})["s1"].name == "a.png"
    with pytest.raises(ip.ApplyError, match="más de un slot"):
        ip.resolve_sources(_slots(), tmp_path, {"s1": "a.png", "s2": "a.png"})
    with pytest.raises(ip.ApplyError, match="no existe"):
        ip.resolve_sources(_slots(), tmp_path, {"s1": "a.png", "s2": "zzz.png"})


# ---- insert_images ---------------------------------------------------------------------------
INLINE = [("Segunda sección: con dos puntos", "mi-post-segunda.webp", "Diagrama de la segunda sección")]


def test_insert_images_wires_cover_and_inline_idempotently():
    once = ip.insert_images(FINAL, "mi-post-portada.webp", INLINE)
    twice = ip.insert_images(once, "mi-post-portada.webp", INLINE)
    assert once == twice
    assert once.count('cover: "mi-post-portada.webp"') == 1
    img = "![Diagrama de la segunda sección](mi-post-segunda.webp)"
    assert once.count(img) == 1
    lines = once.splitlines()
    assert lines[lines.index("## Segunda sección: con dos puntos") + 2] == img


def test_insert_images_unknown_heading_fails():
    with pytest.raises(ip.ApplyError, match="encabezado"):
        ip.insert_images(FINAL, "c.webp", [("No existe", "x.webp", "alt")])


# ---- apply_images ----------------------------------------------------------------------------
def _both_originals(p):
    _png(p["run"] / "originals" / "s1.png")
    _png(p["run"] / "originals" / "s2.png")


def test_apply_builds_bundle_and_updates_final(project):
    _both_originals(project)
    rep = ip.apply_images(project["root"], SLUG, "aileverest")
    assert Image.open(project["bundle"] / "mi-post-portada.webp").size == (1200, 630)
    assert Image.open(project["bundle"] / "mi-post-segunda.webp").size == (780, 520)
    final = (project["run"] / "final.md").read_text(encoding="utf-8")
    assert 'cover: "mi-post-portada.webp"' in final and "(mi-post-segunda.webp)" in final
    assert [r["slot_id"] for r in rep["slots"]] == ["s1", "s2"]


def test_apply_is_all_or_nothing_when_a_source_is_missing(project):
    _png(project["run"] / "originals" / "s1.png")  # falta s2
    before = (project["run"] / "final.md").read_text(encoding="utf-8")
    with pytest.raises(ip.ApplyError):
        ip.apply_images(project["root"], SLUG, "aileverest")
    assert not project["bundle"].exists()
    assert (project["run"] / "final.md").read_text(encoding="utf-8") == before


def test_apply_blocks_alt_over_limit_before_touching_anything(project):
    _both_originals(project)
    with pytest.raises(ip.ApplyError, match="125"):
        ip.apply_images(project["root"], SLUG, "aileverest", alts={"s2": "x" * 130})
    assert not project["bundle"].exists()


def test_apply_refuses_a_post_that_did_not_pass(project):
    _both_originals(project)
    (project["run"] / "status.json").write_text(json.dumps({"status": "needs_human", "mock": False}), encoding="utf-8")
    with pytest.raises(ip.ApplyError, match="pass"):
        ip.apply_images(project["root"], SLUG, "aileverest")
    assert not project["bundle"].exists()


def test_apply_dry_run_validates_but_writes_nothing(project):
    _both_originals(project)
    before = (project["run"] / "final.md").read_text(encoding="utf-8")
    rep = ip.apply_images(project["root"], SLUG, "aileverest", dry_run=True)
    assert rep["dry_run"] is True and len(rep["slots"]) == 2
    assert not project["bundle"].exists()
    assert (project["run"] / "final.md").read_text(encoding="utf-8") == before


# ---- open_pr endurecido ----------------------------------------------------------------------
def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def blog_repo(tmp_path):
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", str(origin)], check=True, capture_output=True)
    _git(origin, "symbolic-ref", "HEAD", "refs/heads/main")
    blog = tmp_path / "blog"
    subprocess.run(["git", "clone", str(origin), str(blog)], check=True, capture_output=True)
    _git(blog, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(blog, "config", "user.email", "t@t.t")
    _git(blog, "config", "user.name", "t")
    (blog / "hugo.toml").write_text("x", encoding="utf-8")
    _git(blog, "add", ".")
    _git(blog, "commit", "-m", "init")
    _git(blog, "push", "-u", "origin", "main")
    post = blog / "content" / "es" / "posts" / SLUG
    post.mkdir(parents=True)
    (post / "index.md").write_text("hola", encoding="utf-8")
    return blog, {"publish": {"blog_repo_path": str(blog), "posts_dir": "content/es/posts"}}


def test_open_pr_pushes_branch_and_returns_to_main(blog_repo, monkeypatch):
    blog, cfg = blog_repo
    monkeypatch.setattr(publish_hugo, "_gh_pr_create", lambda base: "https://pr/1")
    assert publish_hugo.open_pr(blog.parent, cfg, SLUG) == "https://pr/1"
    assert _git(blog, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert f"refs/heads/seo/{SLUG}" in _git(blog, "ls-remote", "--heads", "origin")


def test_open_pr_refuses_when_blog_clone_is_not_on_main(blog_repo):
    blog, cfg = blog_repo
    _git(blog, "checkout", "-b", "otra")
    with pytest.raises(SystemExit, match="main"):
        publish_hugo.open_pr(blog.parent, cfg, SLUG)


def test_open_pr_refuses_when_the_branch_already_exists(blog_repo):
    blog, cfg = blog_repo
    _git(blog, "branch", f"seo/{SLUG}")
    with pytest.raises(SystemExit, match="ya existe"):
        publish_hugo.open_pr(blog.parent, cfg, SLUG)


def test_open_pr_returns_to_main_even_if_gh_fails(blog_repo, monkeypatch):
    blog, cfg = blog_repo

    def boom(base):
        raise SystemExit("gh falló")

    monkeypatch.setattr(publish_hugo, "_gh_pr_create", boom)
    with pytest.raises(SystemExit, match="gh falló"):
        publish_hugo.open_pr(blog.parent, cfg, SLUG)
    assert _git(blog, "rev-parse", "--abbrev-ref", "HEAD") == "main"


# ---- verify_bundle ---------------------------------------------------------------------------
def test_verify_bundle_flags_images_missing_next_to_index(tmp_path):
    (tmp_path / "index.md").write_text(
        "---\nimages:\n- https://b/es/posts/p/portada.webp\n---\n\n![a](interior.webp)\n", encoding="utf-8")
    assert len(ip.verify_bundle(tmp_path / "index.md")) == 2
    (tmp_path / "portada.webp").write_bytes(b"x")
    (tmp_path / "interior.webp").write_bytes(b"x")
    assert ip.verify_bundle(tmp_path / "index.md") == []
