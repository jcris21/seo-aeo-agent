"""Offline provider so the whole pipeline runs with zero keys. Output is flagged `mock: true`
and can never be published without --force."""
from __future__ import annotations

import json
import re

from .llm import LLMResponse


def _kw(text: str) -> str:
    m = re.search(r"KEYWORD:\s*(.+)", text)
    return (m.group(1).strip() if m else "tecnoemprendimiento infantil")[:40]


def _article(kw: str) -> str:
    title = f"{kw.capitalize()}: guía práctica"
    desc = f"Guía práctica de {kw} para madres y padres: qué es, cómo empezar en familia, errores comunes y un plan simple para esta semana."
    para = (
        "Empiecen por un problema pequeño que su hijo o hija haya vivido, anoten qué quiere mejorar y "
        "prueben una primera versión con tres personas reales. Avanzar poco a poco da más confianza que un gran plan."
    )
    return f"""---
title: "{title}"
description: "{desc}"
summary: "Qué es {kw}, cómo empezar en familia sin saber programar y un plan simple para la primera semana."
tags: ["Tecnoemprendimiento", "IA para niños"]
categories: ["Guías para padres"]
mock: true
---
# {title}

{kw.capitalize()} significa guiar a tu hijo o hija para convertir una idea en un proyecto real usando la inteligencia artificial como herramienta de creación, no solo de consumo. No hace falta saber programar: tu papel es acompañar el proceso de pensar, probar y aprender.

## Qué necesitan antes de empezar
{para}

## Cómo se ve el proceso paso a paso
{para} Revisen el avance cada semana en familia. Pueden consultar [recursos de Technovation](https://technovationchallenge.org/) para ver ejemplos de proyectos reales.

## Errores comunes que conviene evitar
{para} Evita elegir el problema por ellos y no uses la IA para dar "la respuesta": que comparen opciones y decidan.

## Cómo usar la IA de forma segura
{para} Acompañen siempre el uso de herramientas de IA y revisen juntos lo que generan. Más ideas en [nuestra guía de tecnoemprendimiento](/posts/tecnoemprendimiento-infantil-con-ia/) y en [UNESCO](https://www.unesco.org/es/digital-education). Conoce más en [CreaNova](/posts/) y en la [ruta completa](https://creanovas.cc).

## Preguntas frecuentes

### ¿A qué edad pueden empezar?
Con acompañamiento, desde los 10 años pueden trabajar proyectos guiados y simples.

### ¿Necesito saber programar?
No. Tu rol es acompañar la reflexión, las pruebas y el aprendizaje del proceso.

### ¿Cuánto tiempo toma el primer proyecto?
Un primer prototipo simple puede lograrse en un fin de semana.
"""


def _images_plan(user: str) -> dict:
    """Offline director: a cover + every other candidate section, within the deterministic cap."""
    m = re.search(r"<plan>\s*(\{.*?\})\s*</plan>", user, re.S)
    pl = json.loads(m.group(1)) if m else {"target_count": 1, "candidates": []}
    slug = (re.search(r"SLUG:\s*(\S+)", user) or [None, "post"])[1]
    base = {"avoid": "text, logos, detailed faces", "caption_es": "", "risk_flags": []}
    slots = [{**base, "slot_id": "s1", "after_heading": "cover", "purpose": "cover", "aspect_ratio": "1.91:1", "source": "generate",
              "prompt": "Flat vector illustration of a teenager and a parent building a small prototype together, rounded shapes, "
                        "night-blue #150F2E background, one yellow #FFC857 focal object, clean composition, no text",
              "alt_es": "Una adolescente y su madre construyen juntas un prototipo", "filename": f"{slug}-portada.webp"}]
    picked = [c for c in pl["candidates"] if c.get("real_case")][:1] + [c for c in pl["candidates"][::2] if not c.get("real_case")]
    for c in picked:
        if len(slots) >= pl["target_count"]:
            break
        if c.get("real_case"):
            slots.append({**base, "slot_id": f"s{len(slots) + 1}", "after_heading": c["heading"], "purpose": "aeo", "aspect_ratio": "3:2",
                          "source": "real_asset", "prompt": "", "alt_es": "Material real del caso, aprobado por la familia",
                          "caption_es": "Requiere material real y aprobación de la familia", "risk_flags": ["caso_real", "menores"],
                          "filename": f"{slug}-caso-real.webp"})
            continue
        slots.append({**base, "slot_id": f"s{len(slots) + 1}", "after_heading": c["heading"], "purpose": "comprension",
                      "aspect_ratio": "3:2", "source": "generate",
                      "prompt": "Flat vector illustration of a calm adult stepping back while a teenager leads a project, "
                                "soft lavender #B4A9DE background, rounded shapes, no text",
                      "alt_es": "Un adulto acompaña a un adolescente que lidera su proyecto",
                      "filename": f"{slug}-ilustracion-{len(slots)}.webp"})
    return {"slots": slots, "rationale": "mock: portada y secciones alternas dentro del cupo"}


class MockProvider:
    is_mock = True

    def complete(self, system, user, *, temperature=0.3, max_tokens=4000, stage="") -> LLMResponse:
        kw = _kw(user)
        if stage == "brief":
            body = json.dumps(
                {
                    "keyword": kw,
                    "intent": "informational",
                    "title": f"{kw.capitalize()}: guía práctica",
                    "meta_description": f"Guía práctica de {kw}.",
                    "h2_outline": ["Qué necesitan antes de empezar", "Cómo se ve el proceso", "Errores comunes", "Uso seguro de la IA"],
                    "faq": ["¿A qué edad pueden empezar?", "¿Necesito saber programar?", "¿Cuánto tiempo toma?"],
                    "entities": ["tecnoemprendimiento", "IA", "familia"],
                    "information_gain": ["Plan de 4 pasos para la primera semana"],
                    "internal_links": ["/posts/tecnoemprendimiento-infantil-con-ia/"],
                    "cta": "Conoce el programa",
                }
            )
        elif stage == "judge":
            keys = ("intent_match", "information_gain", "eeat_specificity", "aeo_extractability", "brand_accuracy", "conversion_path")
            body = json.dumps({"scores": {k: 4 for k in keys}, "fixes": []})
        elif stage == "images":
            body = json.dumps(_images_plan(user), ensure_ascii=False)
        elif stage == "aeo_probe":
            body = "Mock answer. No live web access."
        else:
            body = _article(kw)
        return LLMResponse(body, len(user) // 4, len(body) // 4, (), "mock")
