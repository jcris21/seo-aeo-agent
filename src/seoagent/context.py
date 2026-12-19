"""Context manager: per-stage curated packs with hard budgets (selective loading, no context bloat)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import DEFAULT_SITE, read_yaml

TRUNC = "\n…[truncated]"


@dataclass(frozen=True)
class ContextPack:
    text: str
    sources: tuple  # ({"path":..., "chars":...}, ...) — logged in traces to debug context rot


def build_pack(root: Path, stage: str, site: str = DEFAULT_SITE) -> ContextPack:
    manifest_path = root / "context" / "manifest.yaml" if site == DEFAULT_SITE else root / "context" / site / "manifest.yaml"
    manifest = read_yaml(manifest_path)
    spec = (manifest.get("stages") or {}).get(stage)
    if spec is None:
        return ContextPack("", ())
    budget = int(spec.get("budget_chars", 10000))
    parts: list[str] = []
    used: list[dict] = []
    total = 0
    for src in spec.get("sources", []):
        path = root / src["path"]
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if "tail_lines" in src:
            text = "\n".join(text.splitlines()[-int(src["tail_lines"]):])
        elif len(text) > int(src.get("max_chars", budget)):
            text = text[: int(src["max_chars"])] + TRUNC
        if total + len(text) > budget:
            break  # drop lowest-priority (later) sources rather than overflow
        parts.append(f"<source path=\"{src['path']}\">\n{text}\n</source>")
        used.append({"path": src["path"], "chars": len(text)})
        total += len(text)
    return ContextPack("\n\n".join(parts), tuple(used))
