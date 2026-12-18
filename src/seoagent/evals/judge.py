"""Layer-2 evals: LLM-as-judge with a fixed rubric. Use a DIFFERENT model than the writer (llm.stages.judge)."""
from __future__ import annotations

import json

CRITERIA = ("intent_match", "information_gain", "eeat_specificity", "aeo_extractability", "brand_accuracy", "conversion_path")


def judge(h, system_prompt: str, context: str, brief: dict, md: str, loop_cfg: dict) -> dict:
    user = (f"KEYWORD: {brief['keyword']}\n\n<context>\n{context}\n</context>\n\n"
            f"<brief>\n{json.dumps(brief)}\n</brief>\n\n<article>\n{md}\n</article>")
    data = h.call_json("judge", system_prompt, user, ("scores", "fixes"))
    scores = {k: float(data["scores"].get(k, 0)) for k in CRITERIA}
    avg = sum(scores.values()) / len(CRITERIA)
    passed = avg >= loop_cfg["pass_score"] and min(scores.values()) >= loop_cfg["min_score"]
    return {"scores": scores, "avg": round(avg, 2), "passed": passed, "fixes": list(data.get("fixes", []))}
