import json
import shutil
from pathlib import Path

import pytest
import yaml

from seoagent import pipeline
from seoagent.config import load_config
from seoagent.context import build_pack
from seoagent.evals.lint import lint
from seoagent.harness import Harness, ToolNotAllowed, _extract_json
from seoagent.mock import _article
from seoagent.measure import opportunities

ROOT = Path(__file__).resolve().parents[1]
CFG = load_config(ROOT)
KW = "tecnoemprendimiento infantil"


def _lint(md, allowed=""):
    return lint(md, keyword=KW, ev=CFG["eval"], cta_url=CFG["site"]["cta_url"], allowed_text=allowed, mock=True)


def test_mock_article_passes_lint():
    assert _lint(_article(KW)) == []


def test_lint_blocks_unsupported_stat_and_banned_phrase():
    bad = _article(KW).replace("Con acompañamiento", "Mejora notas 93% con resultados garantizados. Con acompañamiento")
    codes = {i.code for i in _lint(bad, allowed="100 familias")}
    assert {"unsupported_stat", "banned_phrase"} <= codes


def test_lint_requires_faq_and_cta():
    md = _article(KW).split("## Preguntas frecuentes")[0].replace("https://creanovas.cc", "https://otro.cc")
    codes = {i.code for i in _lint(md)}
    assert {"faq", "cta"} <= codes


def test_context_pack_respects_budget():
    pack = build_pack(ROOT, "draft")
    assert len(pack.text) <= 24000 + 600 and pack.sources


def test_extract_json_handles_fences():
    assert _extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        _extract_json("no json")


def test_tool_allowlist_enforced(tmp_path):
    h = Harness(CFG, {"stages": {"draft": []}}, ROOT, tmp_path)
    with pytest.raises(ToolNotAllowed):
        h.use_tool("draft", "serp_search", query="x")


def test_opportunities_rules():
    rows = [{"key": "q", "clicks": 1, "impressions": 100, "ctr": 1, "position": 6},
            {"key": "z", "clicks": 0, "impressions": 0, "ctr": 0, "position": 0}]
    actions = [o["action"].split(":")[0] for o in opportunities(rows)]
    assert actions == ["push_top3", "check_indexing"]


def test_end_to_end_mock_run_and_publish_guard(tmp_path):
    root = tmp_path / "proj"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("runs", "__pycache__", ".git", "site", ".env"))
    (root / "site" / "content").mkdir(parents=True)
    state = pipeline.run_article(root, "como-ensenar-a-mi-hijo-a-usar-ia")
    assert state["status"] == "pass" and state["mock"] is True
    assert json.loads((root / "runs/como-ensenar-a-mi-hijo-a-usar-ia/schema.json").read_text())["@graph"][1]["@type"] == "FAQPage"
    with pytest.raises(SystemExit):
        pipeline.publish(root, "como-ensenar-a-mi-hijo-a-usar-ia")  # mock output must not publish
    dest = pipeline.publish(root, "como-ensenar-a-mi-hijo-a-usar-ia", force=True)
    post = dest.read_text(encoding="utf-8")
    assert dest.parts[-4:-1] == ("content", "posts", "como-ensenar-a-mi-hijo-a-usar-ia")
    fm = yaml.safe_load(post.split("---")[1])
    assert len(fm["faq"]) == 3 and fm["images"] and "Preguntas frecuentes" not in post.split("---", 2)[2]
    assert not post.split("---", 2)[2].lstrip().startswith("# ")  # Hugo renders the title
    assert "utm_campaign=como-ensenar-a-mi-hijo-a-usar-ia" in post


def test_strip_fence_keeps_frontmatter():
    from seoagent.pipeline import strip_fence
    out = strip_fence("```markdown\n---\ntitle: x\n---\n\nbody\n```")
    assert out.startswith("---") and out.endswith("body")


def test_todo_placeholder_is_not_the_word_todos():
    from seoagent.evals.lint import PLACEHOLDERS
    import re
    assert not re.search(r"(?<![\w])TODO(?![\w])", "No todos los adolescentes")
    assert re.search(r"(?<![\w])TODO(?![\w])", "texto TODO aquí")


def test_strip_fence_drops_chatter_before_and_after():
    from seoagent.pipeline import strip_fence
    raw = "Aquí está el artículo:\n\n---\n\n```markdown\n---\ntitle: x\n---\n\ncuerpo\n```\n\nNotas: cambié 6 cosas."
    out = strip_fence(raw)
    assert out.startswith("---\ntitle: x") and out.endswith("cuerpo") and "Notas" not in out
