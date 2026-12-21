"""posts-publish: dashboard, importación de lo ya publicado y subcomandos del CLI."""
import json
import subprocess

import pytest

from seoagent import cli
from seoagent.posts_publish import commands, dashboard, importer
from seoagent.posts_publish.models import PermanentError, make_job
from seoagent.posts_publish.store import Queue

from test_posts_publish_flow import SITE, _git, env, make_es  # noqa: F401  (fixture reutilizado)


def test_dashboard_renders_states_escapes_and_masks(env):
    q = Queue(env["root"], SITE)
    q.add(make_job(SITE, "a", "es"))
    j = q.add(make_job(SITE, "b", "en"))
    q.move(j.id, "preflight")
    q.fail(j.id, PermanentError("falló con sk-SECRET123456 en <b>x</b> <script>x</script>", code="preflight"))
    page = dashboard.render(dashboard.snapshot(env["root"], [SITE]))
    assert "<script>x</script>" not in page and "&lt;script&gt;" in page
    assert "sk-SECRET123456" not in page and "&lt;b&gt;x&lt;/b&gt;" in page
    assert "failed" in page and "queued" in page and "retry" in page
    out = dashboard.write_dashboard(env["root"], [SITE])
    assert out == env["root"] / "runs" / "dashboard.html" and out.read_text(encoding="utf-8").startswith("<!doctype html>")


@pytest.mark.parametrize("slug,lang", [("../x", "es"), ("<script>", "es"), ("A b", "es"), ("ok", "english"), ("ok", "../en")])
def test_make_job_rejects_unsafe_slug_or_lang(slug, lang):
    with pytest.raises(PermanentError):
        make_job(SITE, slug, lang)


def test_dashboard_only_links_https_prs(env):
    q = Queue(env["root"], SITE)
    j = q.add(make_job(SITE, "p", "es", state="queued"))
    for s in ("preflight", "ready", "writing_bundle", "verifying", "staged", "opening_pr"):
        q.move(j.id, s)
    q.move(j.id, "pr_open", pr_url="javascript:alert(1)")
    assert "javascript:" not in dashboard.render(dashboard.snapshot(env["root"], [SITE])).replace("&quot;", "")


def test_import_published_detects_what_is_in_main_and_is_idempotent(env):
    make_es(env, "viejo")
    bundle = env["blog"] / "content" / "es" / "posts" / "viejo"
    bundle.mkdir(parents=True)
    (bundle / "index.md").write_text("x", encoding="utf-8")
    _git(env["blog"], "add", ".")
    _git(env["blog"], "commit", "-m", "es")
    make_es(env, "nuevo")
    assert importer.detect_published(env["root"], SITE) == [("viejo", "es")]
    assert importer.import_published(env["root"], SITE, [("viejo", "es")]) == [f"{SITE}:es:viejo"]
    assert importer.import_published(env["root"], SITE, [("viejo", "es")]) == []
    assert Queue(env["root"], SITE).get(f"{SITE}:es:viejo").state == "published"


def test_cli_end_to_end_approve_enqueue_run_status(env, monkeypatch, capsys):
    monkeypatch.setenv("SEO_ROOT", str(env["root"]))
    make_es(env, "cli1", approved=False)
    assert cli.main(["--site", SITE, "approve", "cli1", "--by", "Cris"]) == 0
    assert cli.main(["--site", SITE, "posts-publish", "enqueue", "cli1"]) == 0
    assert cli.main(["--site", SITE, "posts-publish", "run"]) == 0
    assert Queue(env["root"], SITE).get(f"{SITE}:es:cli1").state == "staged"
    assert env["calls"] == []  # sin --pr nada sale
    capsys.readouterr()
    assert cli.main(["--site", SITE, "posts-publish", "status", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["sites"][SITE]["counts"] == {"staged": 1}
    assert cli.main(["--site", SITE, "posts-publish", "run", "--pr"]) == 0
    assert Queue(env["root"], SITE).get(f"{SITE}:es:cli1").state == "pr_open"


def test_cli_run_returns_nonzero_when_a_job_fails(env, monkeypatch):
    monkeypatch.setenv("SEO_ROOT", str(env["root"]))
    make_es(env, "cli2", approved=False)
    cli.main(["--site", SITE, "posts-publish", "enqueue", "cli2"])
    assert cli.main(["--site", SITE, "posts-publish", "run"]) == 1


def test_cancel_refuses_staged_and_retry_refuses_non_failed(env):
    q = Queue(env["root"], SITE)
    j = q.add(make_job(SITE, "z", "es"))
    for s in ("preflight", "ready", "writing_bundle", "verifying", "staged"):
        q.move(j.id, s)
    with pytest.raises(PermanentError, match="bundles"):
        commands._cancel(q, j.id)
    with pytest.raises(PermanentError, match="solo se reintenta"):
        q.retry(j.id)


def test_all_sites_discovers_profiles(env):
    (env["root"] / "config" / "project.yaml").write_text("x: 1", encoding="utf-8")
    assert commands.all_sites(env["root"]) == ["aileverest", "creanovas"]
    assert subprocess  # import usado por el fixture compartido
