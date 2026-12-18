# Arquitectura de ejecución

Cómo corre un post de punta a punta. La estrategia (qué temas, por qué Top 3, métricas) está en [`MASTER.md`](../MASTER.md); aquí está el *cómo*.

## Principio: workflow con cuatro puntos de juicio

```
backlog.csv ─► research ─► brief ─► draft ─► lint ─► judge ─┐
   (reglas)     (reglas)   (LLM)    (LLM)   (reglas)  (LLM)  │ corrige lo señalado, máx. 2 veces
                                      ▲────────────────────┘
        pass ─► images (LLM + reglas) ─► [humano: genera y procesa] ─► publish (reglas) ─► PR ─► humano ─► deploy
        GSC CSV ─► measure (reglas)         aeo-probe (LLM con web) ─► share-of-model
```

El LLM solo decide en `brief`, `draft`, `judge` e `images`. Todo lo demás es determinista, barato y reproducible. Un patrón *Reflection* (draft ⇄ critic) y *Tool Use* acotado; nada se auto-publica.

## Etapas, entradas y artefactos

| Etapa | Comando | LLM | Herramientas | Artefacto en `runs/<slug>/` |
|---|---|---|---|---|
| research | `research` | no | `serp_search` | actualiza `score` y `status` en `data/backlog.csv` |
| brief | `run` (1.ª fase) | sí | `serp_search`, `fetch_page` | `brief.json` (idempotente: se reutiliza) |
| draft | `run` | sí | ninguna | `draft.vN.md` |
| lint | `run` | no | — | parte de `eval.vN.json` |
| judge | `run` | sí (modelo ≠ writer, por política) | ninguna | `eval.vN.json` |
| cierre | `run` | — | — | `final.md`, `status.json` (`pass` / `needs_human`), `trace.jsonl` |
| images | `images` | sí | ninguna | `images.json`, `images.md` |
| publish | `publish [--pr]` | no | `git`, `gh` | `content/posts/<slug>/index.md` en el clon del blog |
| measure | `measure --gsc` | no | — | oportunidades (`push_top3`, `rewrite_title_meta`, `striking_distance`, `check_indexing`) |
| aeo-probe | `aeo-probe` | sí (con web) | Perplexity | citas y *share-of-model* |

Estados del backlog: `idea → briefed → drafted | needs_human → published`.

## Gestor de contexto (`context/manifest.yaml`)

Cada etapa recibe un *pack* con **presupuesto duro** y solo las fuentes que necesita (brief: entidad + ICP; draft: entidad + voz + oferta + ICP + pruebas + aprendizajes; judge: entidad + pruebas; images: estilo visual + entidad). El pack registra qué fuentes entraron. `context/entity-facts.md` es la única fuente de verdad de marca. `memory/learnings.md` cierra el ciclo de feedback sin reentrenar nada.

## Harness (`src/seoagent/harness.py`)

- **Presupuestos por corrida:** `budgets.max_calls_per_run`, `max_output_tokens_per_run`; al agotarse lanza `BudgetExceeded`.
- **Mínimo privilegio:** `config/connectors.yaml` lista las herramientas permitidas por etapa. El writer no tiene ninguna.
- **JSON estructurado:** `call_json` valida campos requeridos y reintenta con reparación.
- **Trazabilidad:** `trace.jsonl` por corrida (etapa, modelo, tokens).
- **Idempotencia y versionado:** artefactos `*.vN`, el brief se reutiliza.
- **Gates de publicación:** una corrida `mock` o con evals fallidos no se publica sin `--force`.
- **Fetch seguro:** `tools/fetch.py` rechaza destinos internos (SSRF).
- **Publicación explícita:** `publish` escribe archivos; el PR solo se abre con `--pr`.

## Evals

1. **Lint determinista** (`evals/lint.py`, umbrales en `eval:` de `project.yaml`): título ≤ 60 con keyword; descripción 100–170; resumen/tags/categorías; un H1 con keyword; respuesta inicial de 30–70 palabras; ≥ 4 H2; FAQ ≥ 3; longitud mínima; ≥ 2 enlaces internos **que existen** y ≥ 2 fuentes externas; CTA a `creanovas.cc`; frases prohibidas; marcadores sin resolver; **cifras sin respaldo**.
2. **LLM-judge** (`agents/critic.md`, 6 criterios): pasa con promedio ≥ 4.0 y mínimo ≥ 3. `brand_accuracy` vigila menores identificables y promesas de resultados.
3. **Evals de resultado:** Search Console, share-of-model y UTM. Si una regla de lint no predice resultados, se corrige la regla (loop meta).
4. **Pendiente:** *golden set* (10 posts buenos y malos) para no regresionar prompts. Ver [`roadmap.md`](roadmap.md).

## Loops

| Loop | Cadencia | Disparador → acción | Parada |
|---|---|---|---|
| Interno | por post | falla lint/judge → corregir solo lo señalado | `pass` o 2 revisiones ⇒ `needs_human` |
| Externo | semanal | `measure` → refrescar o crear | cuota semanal |
| Meta | quincenal | resultados reales → ajustar `agents/*.md`, lint y `learnings.md` | no fusionar cambios que empeoren el golden set |
| AEO | semanal | `aeo-probe` → brechas de cita → contenido o menciones | tendencia a 4 semanas |

## Proveedores de LLM

`llm.default` y `llm.stages.<etapa>` en `project.yaml`; la variable `LLM_PROVIDER` sobreescribe el *default*. Proveedores: `mock`, `openai_compat` (OpenAI, Ollama, LM Studio, vLLM, OpenRouter, Groq, DeepSeek, Perplexity), `gemini` (alias compatible con OpenAI), `anthropic`, `cli` (`claude -p`). Detalle y variables en [`operations.md`](operations.md).
