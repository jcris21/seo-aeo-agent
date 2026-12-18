# CLAUDE.md — seo-aeo-agent

Guía de trabajo para Claude Code y para cualquier persona que toque este repo. Léela entera antes de cambiar nada. Aquí está lo que **no se puede romper** y dónde está cada cosa; el detalle vive en [`docs/`](docs/) y la especificación completa del sistema en [`MASTER.md`](MASTER.md).

## Qué es

Motor agéntico local y agnóstico de LLM que investiga, redacta, evalúa y prepara para publicar artículos SEO/AEO en blogs Hugo. Meta: Top 3 en Google y ser citado por motores de respuesta (AEO).

- **Perfil activo:** CreaNovas B2C (programa de tecnoemprendimiento con IA para hij@s de 10–17 años; oferta en `jcris21/CreanovasLP`).
- **Destino:** blog Hugo `jcris21/CreaNovaBlog` → https://blog.creanovas.cc (GitHub Pages; el deploy ocurre al fusionar a `main`).
- **Es un workflow, no un agente autónomo.** El LLM solo interviene donde hace falta juicio: `brief`, `draft`, `judge` e `images`. Investigación (scoring), lint, formato AEO, publicación y medición son reglas deterministas. Ver [`docs/decisions.md`](docs/decisions.md) (D1).

## Reglas no negociables

1. **Un humano aprueba cada publicación.** La publicación es un PR al repo del blog. No uses `publish --pr`, no abras ni fusiones PRs, ni empujes al blog sin que el usuario lo pida en esta conversación.
2. **Este repo es público.** Nunca subas secretos, `.env`, trazas de corridas (`runs/`), exports de Search Console, ni perfiles o contexto internos de otros clientes. `.env.example` lleva solo nombres de variables. Antes de commitear, repasa `git status` y busca claves.
3. **Menores.** Los ejemplos son ficticios. Ningún nombre, foto ni dato de un menor real sin consentimiento documentado de su familia (hoy aprobado únicamente el caso TechSparks, sin nombres). Imágenes generadas: sin personas reales, sin texto ni logos.
4. **Solo afirmaciones respaldadas.** Toda cifra o hecho sale de `context/proof-points.yaml` o `context/entity-facts.md`; el lint bloquea cualquier `NN%` no respaldado. No inventes testimonios, estudios, precios ni garantías (siguen en TODO).
5. **Marca y público canónicos:** **CreaNovas** (con "s") y edad **10–17**. "CreaNova" solo aparece en material heredado.
6. **Los casos reales no se ilustran con imágenes generadas** (`images.real_cases` en `config/project.yaml`): solo material real aprobado por la familia.
7. **Medidas de imagen fijas** (portada 1200×630, interior 780×520, vertical 600×800), iguales en todos los posts. No se inventan tamaños por post.

## Mapa del repo

| Ruta | Qué contiene | Cuándo se toca |
|---|---|---|
| `MASTER.md` | Especificación del sistema: estrategia, arquitectura, harness, evals, loops, conectores | Cambia el diseño |
| `docs/` | Arquitectura de ejecución, publicación a Hugo, imágenes, operación, decisiones, portabilidad, roadmap | Cambia cómo se opera |
| `config/project.yaml` | **Única fuente de configuración**: sitio, publicación, LLM por etapa, presupuestos, umbrales de lint, presets de imagen | Cambias un umbral o un preset |
| `config/connectors.yaml` | Allowlist de herramientas por etapa (mínimo privilegio) + variables de entorno | Añades un conector |
| `context/` | Perfil CreaNovas del blog: `offer`, `icp`, `entity-facts`, `brand-voice`, `proof-points`, `visual-style`, `manifest.yaml` (presupuesto de contexto por etapa) | Cambia la oferta o la marca |
| `agents/` | Prompts de sistema: `briefer`, `writer`, `critic`, `image_director` | Calibras el comportamiento del LLM |
| `src/seoagent/` | Código: `cli`, `pipeline`, `harness`, `context`, `llm`, `mock`, `aeo`, `measure`, `images`, `publish_hugo`, `evals/`, `tools/` | Cambia la lógica |
| `data/` | `backlog.csv` (temas priorizados), `aeo_queries.csv` (preguntas a sondear); `gsc/`, `serp/`, `metrics/` son locales e ignorados | Nuevo tema o consulta |
| `memory/learnings.md` | Aprendizajes acumulados (solo se añaden; el writer ve las últimas 40 líneas) | Tras publicar y medir |
| `tests/` | 35 tests offline (`mock`); `conftest.py` aísla del `.env` | Siempre que cambies código |
| `brands/`, `skills/` | **Capa compartida** con `Content-agentic-system` y LinkedinOS: contexto de marca/ICP e investigación genérica | Ver [`docs/decisions.md`](docs/decisions.md) (D8) |
| `runs/` | Salidas por post (`brief.json`, `draft.vN.md`, `eval.vN.json`, `images.json`, `status.json`). **Ignorado por git** | Nunca se versiona |

## Comandos

PowerShell (Windows). Python ≥ 3.10.

```powershell
pip install -r requirements.txt
$env:PYTHONPATH="src"; $env:PYTHONIOENCODING="utf-8"
python -m seoagent doctor                       # qué LLM/tools están configurados y qué archivos faltan
python -m seoagent research                     # puntúa y prioriza el backlog (determinista)
python -m seoagent run <slug>                   # brief → draft → lint + judge (≤2 revisiones)
python -m seoagent images <slug>                # cuántas imágenes, dónde, y prompts (Nano Banana)
python -m seoagent images-process SRC DST.webp --preset cover|inline|portrait [--zoom Z --focus X Y]
python -m seoagent publish <slug>               # escribe content/posts/<slug>/index.md en el clon del blog
python -m seoagent publish <slug> --pr          # rama seo/<slug> + push + PR (HUMANO revisa; solo si el usuario lo pide)
python -m seoagent measure --gsc data/gsc/queries.csv
python -m seoagent aeo-probe
pytest -q                                       # 35 tests, sin red
```

Por defecto el proveedor es `mock` (salida marcada `mock: true`, **no publicable** sin `--force`). Para contenido real, copia `.env.example` a `.env` y elige un LLM. Ver [`docs/operations.md`](docs/operations.md).

## Flujo de un post

`backlog` → **research** (scoring) → **brief** (LLM + SERP + contexto) → bucle interno: **draft** (LLM) → **lint** determinista → **judge** (LLM) → corregir lo señalado, máx. 2 veces → `pass` o `needs_human` → **images** (plan + prompts) → *(humano genera y procesa las imágenes)* → **publish** → PR al blog → revisión humana → deploy al fusionar → **measure** / **aeo-probe** → `learnings.md`.

Detalle en [`docs/architecture.md`](docs/architecture.md), imágenes en [`docs/images.md`](docs/images.md), contrato con el blog en [`docs/publishing.md`](docs/publishing.md).

## Convenciones de código

- Python 3.10+, tipos en las firmas públicas, funciones cortas, archivos de menos de ~400 líneas.
- **Sin mutación de estructuras recibidas**: devuelve copias nuevas (el patrón de `set_status`/`write_backlog`).
- Errores explícitos y con mensaje útil (`SystemExit` en CLI, `ValueError`/`LLMError` en librería); nada de `except: pass`.
- Toda salida del LLM que se usa como dato pasa por `Harness.call_json` (esquema + reintento de reparación) y por un lint determinista.
- Tests primero para lo nuevo; todo debe pasar offline con `mock`. Si añades una regla de lint, añade el caso que falla y el que pasa.
- Los textos de cara al usuario y la documentación van en español; los prompts de imagen, en inglés (los entiende mejor Nano Banana).
- Commits: `tipo: descripción` (`feat`, `fix`, `docs`, `test`, `refactor`, `chore`).

## Trampas conocidas

- **Proveedor `cli` (`claude -p`) en Windows** falla con prompts largos. Para corridas reales usa un proveedor de API (`gemini`, `openai_compat`, `anthropic`).
- **Gemini** se usa por el endpoint compatible con OpenAI (`LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-2.5-flash`, `LLM_API_KEY` en `.env`). Los modelos de **imagen** de Google devuelven 429 en el plan gratuito (límite 0): el paso `images` solo escribe prompts y las imágenes se generan a mano.
- **`publish` no copia imágenes ni escribe `cover_alt`** (el front matter sale con `images: [default_image]`). Ese paso es manual; ver [`docs/images.md`](docs/images.md). Pon las imágenes en la carpeta del post **antes** de `--pr` para que viajen en el mismo PR.
- **Acoplamiento con el CSS del blog:** `images.presets.*.display_max_px` debe coincidir con los anchos de `static/css/style.css` del blog. Si cambias uno, cambia el otro. Hoy se mantiene a mano (ver [`docs/roadmap.md`](docs/roadmap.md)).
- **Los tests no deben tocar un LLM real.** `tests/conftest.py` fuerza `mock`; no lo quites.
- **Borradores con cercas de código** (```` ```markdown ````) se limpian con `strip_fence`; si un modelo nuevo rompe el formato, empieza por ahí.
- **Dos fuentes de marca.** `brands/creanovas/brand_icp.json` (capa compartida) y `context/*` (curado para el blog) pueden divergir, por ejemplo en palabras vetadas. No las "arregles" en silencio: ver D8.
- **El juez y el writer usan hoy el mismo modelo** (Gemini 2.5 Flash). La política es que difieran; está pendiente (ver roadmap).

## Cuándo actualizar qué

| Cambió… | Actualiza |
|---|---|
| Un umbral de lint, un preset o el presupuesto | `config/project.yaml` + `docs/` correspondiente + test |
| La oferta, el ICP, la marca o un dato canónico | `context/*`; si es transversal, también `brands/` |
| Un prompt de agente | `agents/*.md` + un test o un caso en el golden set (cuando exista) |
| Cómo se publica o qué espera el blog | `docs/publishing.md` + `MASTER.md` §12 |
| Una decisión de diseño | `docs/decisions.md` (nueva entrada, no se reescribe la historia) |
| Algo pendiente o un riesgo | `docs/roadmap.md` |
