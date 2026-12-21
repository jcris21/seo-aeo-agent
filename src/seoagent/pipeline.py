"""Pipeline = deterministic workflow with LLM steps only where judgment is needed (brief, draft, judge)."""
from __future__ import annotations

import csv
import json
import re
import shutil
from pathlib import Path

from . import aeo, publish_hugo
from .config import DEFAULT_SITE, agents_dir, context_dir, data_dir, load_config, load_connectors, run_dir_for
from .context import build_pack
from .evals.judge import judge
from .evals.lint import lint
from .harness import Harness

FIELDS = ["slug", "keyword", "intent", "icp_fit", "business_value", "status", "score", "notes"]
BRIEF_KEYS = ("keyword", "intent", "title", "meta_description", "h2_outline", "faq", "entities",
              "information_gain", "internal_links", "cta")


def read_backlog(root: Path, site: str = DEFAULT_SITE) -> list[dict]:
    with (data_dir(root, site) / "backlog.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def write_backlog(root: Path, rows: list[dict], site: str = DEFAULT_SITE) -> None:
    with (data_dir(root, site) / "backlog.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def set_status(root: Path, slug: str, status: str, site: str = DEFAULT_SITE) -> None:
    write_backlog(root, [{**r, "status": status} if r["slug"] == slug else r for r in read_backlog(root, site)], site)


def prompt(root: Path, name: str, site: str = DEFAULT_SITE) -> str:
    return (agents_dir(root, site) / f"{name}.md").read_text(encoding="utf-8")


def make_harness(root: Path, slug: str, site: str = DEFAULT_SITE) -> tuple[Harness, dict]:
    cfg = load_config(root, site)
    return Harness(cfg, load_connectors(root), root, run_dir_for(root, site, slug), site), cfg


def known_paths(root: Path, cfg: dict, site: str = DEFAULT_SITE) -> set[str]:
    """Internal URLs that really exist (published in backlog, or present in the blog clone / staging)."""
    prefix = cfg.get("site", {}).get("posts_url_prefix", "/posts")
    paths = {"/", f"{prefix}/"}
    if not cfg.get("lang"):  # el backlog describe lo publicado en el idioma base; otro idioma solo cuenta lo que existe en el blog
        paths |= {f"{prefix}/{r['slug']}/" for r in read_backlog(root, site) if r["status"] == "published"}
    pub = cfg.get("publish", {})
    for base in ((root / pub.get("blog_repo_path", "")).resolve(), root / "site" / "hugo"):
        posts = base / pub.get("posts_dir", "content/posts")
        if posts.is_dir():
            paths |= {f"{prefix}/{d.name}/" for d in posts.iterdir() if d.is_dir()}
    return paths


# ---- stage 1: research (deterministic scoring, no LLM) ----
def _stem(w: str) -> str:
    return w[:5]


def _classify(result: dict, keyword: str, rc: dict) -> dict:
    """Evidence flags for one SERP result."""
    host = result["url"].split("/")[2].lower() if "//" in result["url"] else ""
    tokens = {_stem(t) for t in keyword.lower().split() if len(t) > 3}
    hay = (result["title"] + " " + result["url"]).lower()
    cover = sum(t in hay for t in tokens) / max(1, len(tokens))
    ugc = any(d in host for d in rc["ugc_domains"])
    authority = any(host.endswith(t) for t in rc.get("authority_tlds", [])) or any(d in host for d in rc.get("authority_domains", []))
    competitor = any(d in host for d in rc.get("competitor_domains", []))
    return {"title": result["title"], "url": result["url"], "host": host, "ugc": ugc,
            "authority": authority, "competitor": competitor, "kw_coverage": round(cover, 2)}


def research(root: Path, limit: int = 20, site: str = DEFAULT_SITE) -> list[dict]:
    """Score backlog keywords from SERP evidence; persist the evidence for human review.
    weakness = 0.3*ugc + 0.3*(1 - keyword coverage in titles/urls) + 0.4*(1 - strong results)
    where 'strong' = authority domains or direct competitors."""
    h, cfg = make_harness(root, "_research", site)
    rc = cfg["research"]
    out, scored, evidence = [], 0, {}
    for row in read_backlog(root, site):
        if row["status"] != "idea" or scored >= limit:
            out.append(row)
            continue
        serp = h.use_tool("research", "serp_search", query=row["keyword"], n=rc["top_n_serp"])
        detail = [_classify(r, row["keyword"], rc) for r in serp["results"]]
        n = max(1, len(detail))
        ugc_share = sum(d["ugc"] for d in detail) / n
        weak_title = 1 - sum(d["kw_coverage"] for d in detail) / n
        strong_share = sum(d["authority"] or d["competitor"] for d in detail) / n
        weakness = 0.3 * ugc_share + 0.3 * weak_title + 0.4 * (1 - strong_share)
        score = round(2 * float(row["business_value"]) + 2 * float(row["icp_fit"]) + 6 * weakness, 2)
        evidence[row["slug"]] = {"keyword": row["keyword"], "source": serp["source"], "ugc_share": round(ugc_share, 2),
                                 "weak_title": round(weak_title, 2), "strong_share": round(strong_share, 2),
                                 "weakness": round(weakness, 2), "score": score, "results": detail}
        out.append({**row, "score": score})
        scored += 1
    out.sort(key=lambda r: -float(r.get("score") or 0))
    write_backlog(root, out, site)
    (data_dir(root, site) / "metrics").mkdir(parents=True, exist_ok=True)
    (data_dir(root, site) / "metrics" / "research_evidence.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


# ---- stage 2: brief ----
def brief(h: Harness, cfg: dict, row: dict, site: str = DEFAULT_SITE) -> dict:
    serp = h.use_tool("brief", "serp_search", query=row["keyword"], n=cfg["research"]["top_n_serp"])
    pages = []
    for r in serp["results"][:3]:
        try:
            pages.append(h.use_tool("brief", "fetch_page", url=r["url"]))
        except Exception as exc:  # a blocked/slow competitor page must not kill the brief
            pages.append({"url": r["url"], "error": str(exc)[:120], "word_count": 0, "headings": []})
    ctx = build_pack(h.root, "brief", site)
    known = sorted(known_paths(h.root, cfg, site))
    user = (f"KEYWORD: {row['keyword']}\nINTENT HINT: {row['intent']}\n\n<context>\n{ctx.text}\n</context>\n\n"
            f"<serp source=\"{serp['source']}\">\n{json.dumps(serp['results'])}\n</serp>\n\n"
            f"<competitor_outlines>\n{json.dumps(pages)}\n</competitor_outlines>\n\n"
            f"<existing_posts>\n{json.dumps(known)}\n</existing_posts>")
    data = h.call_json("brief", prompt(h.root, "briefer", site), user, BRIEF_KEYS)
    data["internal_links"] = [u for u in data["internal_links"] if u in known and u != "/"]
    if "/posts/" not in data["internal_links"]:
        data["internal_links"].append("/posts/")  # the blog index always exists: guarantees >= 2 links while the blog is small
    data["serp_source"] = serp["source"]
    data["serp_median_words"] = (lambda w: sorted(w)[len(w) // 2] if w else 0)([p["word_count"] for p in pages if p.get("word_count")])
    data["evidence_level"] = "low" if data["serp_median_words"] < 200 else "ok"  # thin competitor data => claims are hypotheses
    (h.run_dir / "brief.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


# ---- stage 3-4: draft <-> evaluate loop ----
def evaluate(h: Harness, cfg: dict, md: str, brief_data: dict, site: str = DEFAULT_SITE, critic: str = "critic") -> dict:
    cdir = context_dir(h.root, site)
    allowed = "\n".join((cdir / p).read_text(encoding="utf-8") for p in ("proof-points.yaml", "offer.md"))
    issues = lint(md, keyword=brief_data["keyword"], ev=cfg["eval"], cta_url=cfg["site"].get("cta_url", ""),
                  allowed_text=allowed, mock=h.is_mock("draft"), known_paths=known_paths(h.root, cfg, site))
    result = {"lint": [i.__dict__ for i in issues], "judge": None, "passed": False}
    if issues:  # cheap gate first: don't pay the judge for an article that fails lint
        return result
    ctx = build_pack(h.root, "judge", site)
    result["judge"] = judge(h, prompt(h.root, critic, site), ctx.text, brief_data, md, cfg["loop"])
    result["passed"] = result["judge"]["passed"]
    return result


def strip_fence(text: str) -> str:
    """Return only the markdown document: drop chatter before the front matter, code fences and trailing notes."""
    lines = text.strip().splitlines()
    start = next((i for i, ln in enumerate(lines)
                  if ln.strip() == "---" and i + 1 < len(lines) and re.match(r"\w+:", lines[i + 1])), None)
    if start is None:
        return text.strip()
    rest = lines[start:]
    fenced = start > 0 and lines[start - 1].strip().startswith("```")
    if fenced:  # the document ends at the closing fence; anything after is chatter
        close = next((i for i in range(len(rest) - 1, -1, -1) if rest[i].strip() == "```"), None)
        rest = rest[:close] if close is not None else rest
    body = rest
    return "\n".join(body).strip()


def draft(h: Harness, brief_data: dict, feedback: list[str] | None, previous: str | None, site: str = DEFAULT_SITE) -> str:
    ctx = build_pack(h.root, "draft", site)
    user = f"KEYWORD: {brief_data['keyword']}\n\n<context>\n{ctx.text}\n</context>\n\n<brief>\n{json.dumps(brief_data)}\n</brief>"
    if feedback and previous:
        user += "\n\n<previous_draft>\n" + previous + "\n</previous_draft>\n<fix_these>\n- " + "\n- ".join(feedback) + "\n</fix_these>"
    return strip_fence(h.call("draft", prompt(h.root, "writer", site), user, temperature=0.5, max_tokens=14000).text)


def run_brief(root: Path, slug: str, site: str = DEFAULT_SITE) -> dict:
    h, cfg = make_harness(root, slug, site)
    row = next((r for r in read_backlog(root, site) if r["slug"] == slug), None)
    if row is None:
        raise SystemExit(f"slug not in backlog: {slug}")
    data = brief(h, cfg, row, site)
    set_status(root, slug, "briefed", site)
    return data


def run_article(root: Path, slug: str, site: str = DEFAULT_SITE) -> dict:
    h, cfg = make_harness(root, slug, site)
    row = next((r for r in read_backlog(root, site) if r["slug"] == slug), None)
    if row is None:
        raise SystemExit(f"slug not in backlog: {slug}")
    bpath = h.run_dir / "brief.json"
    brief_data = json.loads(bpath.read_text(encoding="utf-8")) if bpath.exists() else brief(h, cfg, row, site)
    md, feedback, history = None, None, []
    for attempt in range(1, cfg["loop"]["max_revisions"] + 2):
        md = draft(h, brief_data, feedback, md, site)
        (h.run_dir / f"draft.v{attempt}.md").write_text(md, encoding="utf-8")
        ev = evaluate(h, cfg, md, brief_data, site)
        (h.run_dir / f"eval.v{attempt}.json").write_text(json.dumps(ev, indent=2), encoding="utf-8")
        history.append(ev)
        if ev["passed"]:
            break
        feedback = [i["message"] for i in ev["lint"]] + (ev["judge"]["fixes"] if ev["judge"] else [])
    status = "pass" if history[-1]["passed"] else "needs_human"
    shutil.copyfile(h.run_dir / f"draft.v{len(history)}.md", h.run_dir / "final.md")
    aeo.dump(aeo.build_schema(md, slug, cfg), h.run_dir / "schema.json")
    state = {"slug": slug, "status": status, "attempts": len(history), "llm_calls": h.calls, "mock": h.is_mock("draft")}
    (h.run_dir / "status.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    set_status(root, slug, "drafted" if status == "pass" else "needs_human", site)
    return state


# ---- stage 5: publish (human-approved) ----
def publish(root: Path, slug: str, force: bool = False, site: str = DEFAULT_SITE) -> Path:
    cfg = load_config(root, site)
    run = run_dir_for(root, site, slug)
    state = json.loads((run / "status.json").read_text(encoding="utf-8"))
    if state["mock"] and not force:
        raise SystemExit("refusing to publish MOCK output (use --force only for demos)")
    if state["status"] != "pass" and not force:
        raise SystemExit("article did not pass evals; review runs/<slug>/ then re-run or use --force")
    final = (run / "final.md").read_text(encoding="utf-8")
    if cfg.get("publish", {}).get("target") == "hugo":
        dest = publish_hugo.write_post(root, cfg, slug, publish_hugo.to_hugo_post(final, slug, cfg))
    else:  # generic markdown target: md + JSON-LD + llms.txt
        out = root / "site" / "content"
        out.mkdir(parents=True, exist_ok=True)
        dest = out / f"{slug}.md"
        shutil.copyfile(run / "final.md", dest)
        shutil.copyfile(run / "schema.json", out / f"{slug}.schema.json")
        aeo.write_llms_txt(root, cfg)
    set_status(root, slug, "published", site)
    return dest
