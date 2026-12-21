"""EN locale: cfg merge, localize stage (reuses ES final.md) and publish to content/en/posts.
Sin red ni LLM real: el arnés se sustituye por un doble."""
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from seoagent import localize as lz
from seoagent import publish_hugo
from seoagent.config import cfg_for_lang, load_config

ROOT = Path(__file__).resolve().parents[1]
SLUG = "mi-post"
ES = """---
title: "Costo de contratar una agencia de IA"
description: "d"
cover: "mi-post-portada.webp"
---

# Costo de contratar una agencia de IA

Intro.

## Qué incluye

![Diagrama del proceso](mi-post-inline.webp)

Texto.
"""
EN_OK = """---
title: "Cost of hiring an AI agency"
description: "d"
summary: "s"
tags: [a]
categories: [b]
cover: "mi-post-portada.webp"
---

# Cost of hiring an AI agency

Intro.

## What it includes

![Process diagram](mi-post-inline.webp)

Text.
"""


class FakeHarness:
    def __init__(self, run_dir, outputs):
        self.run_dir, self.outputs, self.calls = run_dir, list(outputs), []
        self.root = None

    def is_mock(self, stage="draft"):
        return False

    def call(self, stage, system, user, **kw):
        self.calls.append((stage, user))
        return SimpleNamespace(text=self.outputs.pop(0))


@pytest.fixture()
def project(tmp_path):
    root, blog = tmp_path / "root", tmp_path / "blog"
    (blog / "content" / "es" / "posts" / SLUG).mkdir(parents=True)
    (blog / "hugo.toml").write_text("baseURL = 'x'\n", encoding="utf-8")
    for f in ("mi-post-portada.webp", "mi-post-inline.webp"):
        (blog / "content" / "es" / "posts" / SLUG / f).write_bytes(b"RIFFxxxxWEBP")
    (root / "config").mkdir(parents=True)
    cfg = load_config(ROOT, "aileverest")
    cfg["publish"] = {**cfg["publish"], "blog_repo_path": str(blog)}
    (root / "config" / "project.aileverest.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    for rel in ("context/aileverest/manifest.yaml", "agents/aileverest/localizer.en.md"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text((ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")
    run = root / "runs" / "aileverest" / SLUG
    run.mkdir(parents=True)
    (run / "final.md").write_text(ES, encoding="utf-8")
    (run / "brief.json").write_text(json.dumps({"keyword": "costo agencia ia"}), encoding="utf-8")
    (run / "status.json").write_text(json.dumps({"slug": SLUG, "status": "pass", "mock": False}), encoding="utf-8")
    return {"root": root, "blog": blog, "run": run, "cfg": cfg}


# ---- cfg_for_lang ---------------------------------------------------------------------------
def test_cfg_for_lang_overrides_paths_without_mutating():
    cfg = load_config(ROOT, "aileverest")
    en = cfg_for_lang(cfg, "en")
    assert en["publish"]["posts_dir"] == "content/en/posts"
    assert en["site"]["posts_base_url"].endswith("/en/posts")
    assert en["site"]["posts_url_prefix"] == "/en/posts"
    assert en["publish"]["blog_repo_path"] == cfg["publish"]["blog_repo_path"]
    assert cfg["publish"]["posts_dir"] == "content/es/posts"  # original intacto


def test_cfg_for_lang_unknown_language():
    with pytest.raises(ValueError, match="fr"):
        cfg_for_lang(load_config(ROOT, "aileverest"), "fr")


# ---- image_issues ---------------------------------------------------------------------------
def test_image_issues_ok_and_missing():
    assert lz.image_issues(ES, EN_OK) == []
    no_cover = EN_OK.replace('cover: "mi-post-portada.webp"\n', "")
    no_inline = EN_OK.replace("![Process diagram](mi-post-inline.webp)\n", "")
    assert any("cover" in i for i in lz.image_issues(ES, no_cover))
    assert any("mi-post-inline.webp" in i for i in lz.image_issues(ES, no_inline))


# ---- localize_article -----------------------------------------------------------------------
def _ok(passed=True):
    return lambda h, cfg, md, brief, site: {"lint": [], "judge": {"avg": 4.5}, "passed": passed}


def test_localize_writes_only_under_en_and_passes(project):
    h = FakeHarness(project["run"], [EN_OK])
    res = lz.localize_article(project["root"], SLUG, "aileverest", "en", "ai agency cost", h=h, evaluate_fn=_ok())
    en = project["run"] / "en"
    assert res["status"] == "pass"
    assert (en / "final.md").read_text(encoding="utf-8") == EN_OK
    assert json.loads((en / "status.json").read_text(encoding="utf-8"))["lang"] == "en"
    assert (project["run"] / "final.md").read_text(encoding="utf-8") == ES  # ES intacto
    assert "Costo de contratar" in h.calls[0][1]  # recibe el artículo ES como fuente


def test_localize_retries_once_on_missing_image_then_passes(project):
    bad = EN_OK.replace("![Process diagram](mi-post-inline.webp)\n", "")
    h = FakeHarness(project["run"], [bad, EN_OK])
    res = lz.localize_article(project["root"], SLUG, "aileverest", "en", "k", h=h, evaluate_fn=_ok())
    assert res["status"] == "pass" and len(h.calls) == 2
    assert "mi-post-inline.webp" in h.calls[1][1]  # el segundo intento recibe el problema


def test_localize_needs_human_when_evals_fail(project):
    h = FakeHarness(project["run"], [EN_OK] * 3)
    res = lz.localize_article(project["root"], SLUG, "aileverest", "en", "k", h=h, evaluate_fn=_ok(False))
    assert res["status"] == "needs_human"


def test_localize_refuses_es_not_pass(project):
    (project["run"] / "status.json").write_text(json.dumps({"status": "needs_human", "mock": False}), encoding="utf-8")
    with pytest.raises(SystemExit, match="pass"):
        lz.localize_article(project["root"], SLUG, "aileverest", "en", "k", h=FakeHarness(project["run"], []), evaluate_fn=_ok())


# ---- publish_locale -------------------------------------------------------------------------
def _approve(project):
    en = project["run"] / "en"
    en.mkdir()
    (en / "final.md").write_text(EN_OK, encoding="utf-8")
    (en / "status.json").write_text(json.dumps({"status": "pass", "mock": False, "lang": "en"}), encoding="utf-8")


def test_publish_locale_builds_en_bundle(project):
    _approve(project)
    dest = lz.publish_locale(project["root"], SLUG, "aileverest", "en")
    assert dest == project["blog"] / "content" / "en" / "posts" / SLUG / "index.md"
    for f in ("mi-post-portada.webp", "mi-post-inline.webp"):
        assert (dest.parent / f).exists()
    text = dest.read_text(encoding="utf-8")
    assert "https://blog.aileverest.online/en/posts/mi-post/mi-post-portada.webp" in text
    assert "cover:" not in text.split("---")[1]


def test_publish_locale_refuses_unapproved_and_missing_images(project):
    with pytest.raises(SystemExit):
        lz.publish_locale(project["root"], SLUG, "aileverest", "en")  # sin en/final.md
    _approve(project)
    (project["blog"] / "content" / "es" / "posts" / SLUG / "mi-post-inline.webp").unlink()
    with pytest.raises(SystemExit, match="mi-post-inline.webp"):
        lz.publish_locale(project["root"], SLUG, "aileverest", "en")
    assert not (project["blog"] / "content" / "en").exists()  # todo o nada


# ---- open_pr con rama/paths propios ---------------------------------------------------------
def test_open_pr_custom_branch_and_paths(tmp_path, monkeypatch):
    remote, blog = tmp_path / "remote.git", tmp_path / "blog"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(remote), str(blog)], check=True, capture_output=True)
    for k, v in (("user.email", "t@t"), ("user.name", "t")):
        subprocess.run(["git", "-C", str(blog), "config", k, v], check=True)
    (blog / "hugo.toml").write_text("x", encoding="utf-8")
    subprocess.run(["git", "-C", str(blog), "checkout", "-b", "main"], capture_output=True)
    subprocess.run(["git", "-C", str(blog), "add", "."], check=True)
    subprocess.run(["git", "-C", str(blog), "commit", "-m", "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(blog), "push", "-u", "origin", "main"], check=True, capture_output=True)
    for s in ("a", "b"):
        (blog / "content" / "en" / "posts" / s).mkdir(parents=True)
        (blog / "content" / "en" / "posts" / s / "index.md").write_text(s, encoding="utf-8")
    monkeypatch.setattr(publish_hugo, "_gh_pr_create", lambda base, **kw: "PR-URL")
    cfg = {"publish": {"blog_repo_path": str(blog), "posts_dir": "content/en/posts"}}
    url = publish_hugo.open_pr(tmp_path, cfg, "a", branch="seo/en-batch", slugs=["a", "b"], message="content(en): add 2 posts")
    assert url == "PR-URL"
    out = subprocess.run(["git", "-C", str(blog), "ls-remote", "--heads", "origin", "seo/en-batch"], capture_output=True, text=True).stdout
    assert "seo/en-batch" in out
    shown = subprocess.run(["git", "-C", str(blog), "show", "--stat", "--format=%s", "seo/en-batch"], capture_output=True, text=True).stdout
    assert "content(en): add 2 posts" in shown and "a/index.md" in shown and "b/index.md" in shown
    assert subprocess.run(["git", "-C", str(blog), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() == "main"
