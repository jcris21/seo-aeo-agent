"""Layer-1 evals: deterministic, free, instant. Cheap gates run BEFORE the LLM judge."""
from __future__ import annotations

import re
from dataclasses import dataclass

import yaml

PLACEHOLDERS = ("TODO", "[INSERT", "lorem ipsum")


@dataclass(frozen=True)
class Issue:
    code: str
    message: str


def split_frontmatter(md: str) -> tuple[dict, str]:
    if md.startswith("---"):
        parts = md.split("---", 2)
        if len(parts) >= 3:
            return (yaml.safe_load(parts[1]) or {}), parts[2].lstrip("\n")
    return {}, md


def words(text: str) -> int:
    return len(re.findall(r"[\w'’-]+", text))


FAQ_HEADINGS = ("Preguntas frecuentes", "FAQ", "Frequently Asked Questions")


def faq_pairs(body: str, headings: tuple = FAQ_HEADINGS) -> list[tuple[str, str]]:
    m = re.search(r"^##\s+(?:" + "|".join(re.escape(h) for h in headings) + r").*$", body, re.M | re.I)
    if not m:
        return []
    section = re.split(r"^## ", body[m.end():], maxsplit=1, flags=re.M)[0]
    pairs = []
    for chunk in re.split(r"^### +", section, flags=re.M)[1:]:
        q, _, a = chunk.partition("\n")
        if q.strip().endswith("?") and a.strip():
            pairs.append((q.strip(), a.strip()))
    return pairs


def _norm(text: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace (accents are kept).
    A search query has no punctuation but a natural title does, so 'a: b' must match 'a b'."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def lint(md: str, *, keyword: str, ev: dict, cta_url: str, allowed_text: str, mock: bool = False, known_paths: set | None = None) -> list[Issue]:
    fm, body = split_frontmatter(md)
    issues: list[Issue] = []

    def add(code: str, msg: str) -> None:
        issues.append(Issue(code, msg))

    kw = _norm(keyword)
    title, desc = str(fm.get("title", "")), str(fm.get("description", ""))

    if not title or len(title) > ev["title_max_chars"]:
        add("title_len", f"title must exist and be <= {ev['title_max_chars']} chars (now {len(title)})")
    if kw not in _norm(title):
        add("title_kw", "target keyword missing from title")
    lo, hi = ev["description_range"]
    if not lo <= len(desc) <= hi:
        add("desc_len", f"meta description must be {lo}-{hi} chars (now {len(desc)})")

    if not str(fm.get("summary", "")).strip():
        add("summary", "frontmatter needs a 'summary' (TL;DR shown above the post)")
    if not fm.get("tags") or not fm.get("categories"):
        add("taxonomy", "frontmatter needs non-empty 'tags' and 'categories'")

    h1s = re.findall(r"^# (.+)$", body, re.M)
    if len(h1s) != 1:
        add("h1_count", f"exactly one H1 required (found {len(h1s)})")
    elif kw not in _norm(h1s[0]):
        add("h1_kw", "target keyword missing from H1")

    after_h1 = re.split(r"^# .+$", body, maxsplit=1, flags=re.M)[-1]
    blocks = [b.strip() for b in re.split(r"\n\s*\n", after_h1) if b.strip() and not b.strip().startswith("#")]
    capsule = blocks[0] if blocks else ""
    clo, chi = ev["capsule_words_range"]
    if not clo <= words(capsule) <= chi:
        add("capsule", f"answer capsule (first paragraph) must be {clo}-{chi} words (now {words(capsule)})")
    if kw not in _norm(" ".join(body.split()[:100])):
        add("kw_first_100", "keyword missing from first 100 words")

    if len(re.findall(r"^## ", body, re.M)) < ev["min_h2"]:
        add("h2_count", f"need >= {ev['min_h2']} H2 sections")
    if len(faq_pairs(body, tuple(ev.get("faq_headings", FAQ_HEADINGS)))) < ev["min_faq"]:
        add("faq", f"need FAQ section with >= {ev['min_faq']} '### Question?' entries")

    min_words = ev["min_words_mock"] if mock else ev["min_words"]
    if words(body) < min_words:
        add("length", f"body too short: {words(body)} < {min_words} words")

    links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", body)
    if sum(1 for u in links if u.startswith("/")) < ev["min_internal_links"]:
        add("internal_links", f"need >= {ev['min_internal_links']} internal links (start with /)")
    if known_paths is not None:
        for u in links:
            if u.startswith("/"):
                path = u.split("#")[0].split("?")[0]
                path = path if path.endswith("/") else path + "/"
                if path not in known_paths:
                    add("broken_internal_link", f"internal link does not exist in the blog: {u}")
    if sum(1 for u in links if u.startswith("http") and not (cta_url and u.startswith(cta_url))) < ev["min_external_links"]:
        add("external_links", f"need >= {ev['min_external_links']} external citations")
    if cta_url and not any(u.startswith(cta_url) for u in links):
        add("cta", f"missing CTA link to {cta_url}")
    # cta_url == "" is a deliberate per-site choice (see docs/decisions.md D11): some blog
    # templates already render a fixed CTA block on every post, so the agent isn't required
    # to also drop one inline.

    low = body.lower()
    for phrase in ev.get("banned_phrases", []):
        if phrase in low:
            add("banned_phrase", f"banned phrase: {phrase!r}")
    for ph in PLACEHOLDERS:
        if re.search(r"(?<![\w])" + re.escape(ph) + r"(?![\w])", body, flags=0 if ph.isupper() else re.I):
            add("placeholder", f"placeholder left in text: {ph}")

    allowed = set(re.findall(r"\d+(?:\.\d+)?", allowed_text))
    for num in re.findall(r"(\d+(?:\.\d+)?)\s?%", body):
        if num not in allowed:
            add("unsupported_stat", f"{num}% is not in proof-points/offer; remove or source it")
    return issues
