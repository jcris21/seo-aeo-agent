"""Outcome loop inputs: GSC export -> opportunities (deterministic), and AEO probe (share-of-model)."""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path


def _num(value: str) -> float:
    return float(str(value).replace("%", "").replace(",", "").strip() or 0)


def read_gsc(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            key = r.get("Top queries") or r.get("Query") or r.get("Top pages") or r.get("Page") or ""
            rows.append({"key": key, "clicks": _num(r.get("Clicks", 0)), "impressions": _num(r.get("Impressions", 0)),
                         "ctr": _num(r.get("CTR", 0)), "position": _num(r.get("Position", 0))})
    return rows


def opportunities(rows: list[dict]) -> list[dict]:
    """Rules that turn data into the next action. Cheap, explainable, no LLM."""
    out = []
    for r in rows:
        if 4 <= r["position"] <= 10 and r["impressions"] >= 50:
            out.append({**r, "action": "push_top3: refresh content, add internal links, strengthen answer capsule"})
        elif r["impressions"] >= 200 and r["ctr"] < 1.5 and r["position"] <= 10:
            out.append({**r, "action": "rewrite_title_meta: ranking but not clicked"})
        elif 11 <= r["position"] <= 20 and r["impressions"] >= 30:
            out.append({**r, "action": "striking_distance: expand sections, earn 1-2 backlinks/mentions"})
        elif r["impressions"] == 0:
            out.append({**r, "action": "check_indexing: no impressions"})
    return sorted(out, key=lambda x: -x["impressions"])


def aeo_probe(h, cfg: dict, queries: list[str]) -> list[dict]:
    """Ask a web-grounded model each buyer question; record brand mention + cited URLs.
    A model WITHOUT live search only reflects training data — use Perplexity-style providers."""
    terms = [t.lower() for t in cfg["site"]["brand_terms"]] + [cfg["site"]["domain"].split("//")[-1].lower()]
    rows = []
    for q in queries:
        resp = h.call("aeo_probe", "Answer as a helpful assistant to a business buyer. Cite sources.", q, max_tokens=800)
        blob = (resp.text + " " + " ".join(resp.citations)).lower()
        rows.append({"date": dt.date.today().isoformat(), "query": q, "mentioned": any(t in blob for t in terms),
                     "cited_urls": ";".join(resp.citations)})
    return rows
