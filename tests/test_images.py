import json
import shutil
from pathlib import Path

import pytest

from seoagent import images
from seoagent.config import load_config

ROOT = Path(__file__).resolve().parents[1]
ICFG = load_config(ROOT)["images"]


def _words(n: int) -> str:
    return " ".join(["palabra"] * n)


def _post(sections: list[tuple[str, int]], intro: int = 60) -> str:
    out = ['---\ntitle: "T"\n---\n', _words(intro), ""]
    for heading, n in sections:
        out += [heading, "", _words(n), ""]
    return "\n".join(out)


LONG = _post([
    ("## Por qué importa", 200),
    ("## Qué cambia según la edad", 40),
    ("### De 10 a 12", 180),
    ("### De 13 a 15", 160),
    ("## El rol de la familia", 205),
    ("## Cómo usar la IA", 275),
    ("## Cuándo NO es el momento", 250),
    ("## Primeros pasos concretos", 190),
])


def test_target_count_scales_with_length_and_has_a_cap():
    p = images.plan(LONG, ICFG)
    assert p["target_count"] == min(ICFG["max_images"], p["words"] // ICFG["words_per_image"])
    assert 3 <= p["target_count"] <= ICFG["max_images"]
    assert images.plan(_post([("## Corto", 120)]), ICFG)["target_count"] == 1  # only the cover


def test_h3_words_are_merged_into_their_h2():
    sec = {s["heading"]: s for s in images.plan(LONG, ICFG)["candidates"]}
    assert sec["Qué cambia según la edad"]["words"] == 40 + 180 + 160


def test_skip_headings_and_short_sections_are_not_candidates():
    heads = [c["heading"] for c in images.plan(LONG, ICFG)["candidates"]]
    assert "Cuándo NO es el momento" not in heads
    assert "Primeros pasos concretos" not in heads
    assert "Por qué importa" in heads
    short = images.plan(_post([("## Corto", 100)]), ICFG)["candidates"]
    assert short == []


def _slot(**kw) -> dict:
    base = {"slot_id": "s1", "after_heading": "cover", "purpose": "cover", "aspect_ratio": "1.91:1", "source": "generate",
            "prompt": "Flat vector illustration of a teenager and a parent building a prototype together, soft purple palette, no text",
            "avoid": "text, logos, realistic faces", "alt_es": "Una adolescente y su madre construyen un prototipo juntas",
            "caption_es": "", "filename": "post-portada.webp", "risk_flags": []}
    return {**base, **kw}


def _lint(slots):
    return images.lint_plan(slots, images.plan(LONG, ICFG), ICFG)


def test_valid_plan_has_no_issues():
    assert _lint([_slot(), _slot(slot_id="s2", after_heading="El rol de la familia", purpose="comprension",
                                 aspect_ratio="3:2", filename="post-rol.webp")]) == []


@pytest.mark.parametrize("bad, fragment", [
    (dict(after_heading="Sección inventada", slot_id="s2"), "unknown_heading"),
    (dict(aspect_ratio="1:1"), "aspect_ratio"),
    (dict(aspect_ratio="16:9"), "aspect_ratio"),   # medidas estándar: solo los ratios de los presets
    (dict(alt_es="x" * 200), "alt_too_long"),
    (dict(alt_es=""), "alt_empty"),
    (dict(prompt="Photorealistic photo of a teenager at a desk"), "forbidden_prompt_term"),
    (dict(prompt="An illustration of the TechSparks team presenting their app"), "forbidden_prompt_term"),
    (dict(filename="Portada Final.PNG"), "filename"),
    (dict(prompt=""), "prompt_empty"),
    (dict(source="magic"), "source"),
])
def test_lint_rejects(bad, fragment):
    issues = _lint([_slot(**bad)])
    assert any(fragment in i for i in issues), issues


def test_lint_requires_cover_and_respects_cap():
    assert any("no_cover" in i for i in _lint([_slot(after_heading="El rol de la familia", filename="a.webp")]))
    many = [_slot(slot_id=f"s{i}", after_heading="cover" if i == 0 else "El rol de la familia", filename=f"a{i}.webp") for i in range(8)]
    assert any("too_many" in i for i in _lint(many))


def test_sections_that_mention_a_real_case_are_flagged_and_cannot_be_generated():
    md = '---\ntitle: "T"\n---\n\n## Un caso real\n\nEl equipo TechSparks fue finalista. ' + _words(600) + "\n\n## Otra sección\n\n" + _words(500) + "\n"
    pl = images.plan(md, ICFG)
    flags = {c["heading"]: c["real_case"] for c in pl["candidates"]}
    assert flags == {"Un caso real": True, "Otra sección": False}
    gen = _slot(slot_id="s2", after_heading="Un caso real", filename="a-caso.webp", prompt="Flat vector illustration of a team celebrating, no text")
    assert any("real_case_generated" in i for i in images.lint_plan([_slot(), gen], pl, ICFG))
    real = {**gen, "source": "real_asset", "prompt": ""}
    assert images.lint_plan([_slot(), real], pl, ICFG) == []


def test_real_asset_needs_no_prompt():
    real = _slot(slot_id="s2", after_heading="El rol de la familia", source="real_asset", prompt="", filename="post-real.webp")
    assert _lint([_slot(), real]) == []


def test_run_images_end_to_end_with_mock(tmp_path):
    root = tmp_path / "proj"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__", "site", ".env", "runs", "*.pyc"))
    (root / "runs" / "demo").mkdir(parents=True)
    (root / "runs" / "demo" / "final.md").write_text(LONG, encoding="utf-8")
    out = images.run_images(root, "demo")
    assert out["passed"] is True, out
    saved = json.loads((root / "runs" / "demo" / "images.json").read_text(encoding="utf-8"))
    assert saved["slots"][0]["after_heading"] == "cover"
    assert (root / "runs" / "demo" / "images.md").exists()


# ---- presets y procesado: medidas estándar replicables en cada post ----
def _gradient(w=1344, h=756):
    from PIL import Image
    im = Image.new("RGB", (w, h))
    px = im.load()
    for x in range(w):
        for y in range(h):
            px[x, y] = (x * 255 // w, y * 255 // h, 128)
    return im


def test_every_allowed_ratio_has_exactly_one_preset():
    ratios = {p["ratio"] for p in ICFG["presets"].values()}
    assert ratios == set(ICFG["aspect_ratios"])
    assert images.preset_for_ratio("1.91:1", ICFG) == "cover"
    assert images.preset_for_ratio("3:2", ICFG) == "inline"
    assert images.preset_for_ratio("3:4", ICFG) == "portrait"
    assert images.preset_for_ratio("1:1", ICFG) is None


@pytest.mark.parametrize("preset", ["cover", "inline", "portrait"])
def test_process_image_outputs_exact_preset_size_under_budget_without_metadata(tmp_path, preset):
    from PIL import Image
    src = tmp_path / "src.png"
    im = _gradient()
    exif = Image.Exif(); exif[0x010F] = "SecretCam"
    im.save(src, exif=exif)
    dst = tmp_path / "out.webp"
    res = images.process_image(src, dst, preset, ICFG)
    spec = ICFG["presets"][preset]
    out = Image.open(dst)
    assert list(out.size) == spec["size"]
    assert dst.stat().st_size <= spec["max_kb"] * 1024
    assert not out.getexif()
    assert res["preset"] == preset and res["size"] == spec["size"]


def test_process_image_focus_and_zoom_pick_the_region(tmp_path):
    from PIL import Image
    im = Image.new("RGB", (1344, 756), (0, 0, 0))
    im.paste((255, 255, 255), (672, 0, 1344, 756))   # right half white
    src = tmp_path / "half.png"; im.save(src)
    dst = tmp_path / "o.webp"
    images.process_image(src, dst, "inline", ICFG, zoom=2.0, focus=(1.0, 0.5))
    assert sum(Image.open(dst).convert("L").resize((1, 1)).getdata()) > 240       # all white
    images.process_image(src, dst, "inline", ICFG, zoom=2.0, focus=(0.0, 0.5))
    assert sum(Image.open(dst).convert("L").resize((1, 1)).getdata()) < 15        # all black


def test_process_image_rejects_unknown_preset_and_unreachable_budget(tmp_path):
    import os
    from PIL import Image
    src = tmp_path / "noise.png"
    Image.frombytes("RGB", (1344, 756), os.urandom(1344 * 756 * 3)).save(src)
    with pytest.raises(ValueError, match="preset"):
        images.process_image(src, tmp_path / "x.webp", "banner", ICFG)
    with pytest.raises(ValueError, match="max_kb"):
        images.process_image(src, tmp_path / "x.webp", "cover", ICFG)
