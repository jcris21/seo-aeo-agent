# SEO/AEO Agent

Pipeline agéntico de generación de contenido SEO/AEO (blog) para los dos blogs de Cris:

- **CreanovaBlog** (`jcris21/CreanovaBlog`, `blog.creanovas.cc`) — Spanish-only, marca CreaNovas.
- **LeverestBlog** (`jcris21/LeverestBlog`, `blog.aileverest.online`) — bilingüe ES/EN, marca AI Leverest Academy, pensado para SEO y AEO (citación en answer engines).

## Capa compartida (transversal con `Content-agentic-system` y `LinkedinOS`)

Este repo reutiliza, sin reescribir, los mismos dos skills transversales que ya existen en
[`jcris21/Content-agentic-system`](https://github.com/jcris21/Content-agentic-system):

- **`skills/00_brand_icp_core`** — contexto permanente de marca/voz/ICP. Lee `brands/<brand_id>/brand_icp.json`.
- **`skills/01_content_researcher`** — research de tendencias, competidores y Voice of Customer, filtrado por el ICP del brand activo.

Ambas skills son **channel-agnostic a propósito**: lo único que cambia entre este repo, el de carrusel y
LinkedinOS es la capa de abajo (content strategist → calendario → formato final), no cómo se genera el
contexto de marca ni el research.

`brands/` trae los dos perfiles existentes:

| Brand | Estado |
|---|---|
| `brands/creanovas/brand_icp.json` | Voz e ICP completos (viene de Content-agentic-system). |
| `brands/aileverest/brand_icp.json`, `brand_voice_guide.md`, `icp_avatar_matrix.md` | Solo datos estructurales confirmados (ecosistema de 3 propiedades, modelo B2C/LatAm, Hotmart). Voz de marca y psicografía marcados `[TODO]` — **no generar copy real para este brand hasta validarlos con Cris.** |

> Nota: no se copiaron `style_rules.json` ni `tokens.json` de CreaNovas — son tokens visuales del motor de
> carrusel (Instagram/TikTok), no aplican a contenido de blog en texto.

## El pipeline de este repo

Motor agéntico **local y agnóstico de LLM** que investiga, redacta, evalúa y prepara para publicar artículos de blog. Es un *workflow* con cuatro puntos de juicio (brief, draft, judge, images); el resto son reglas deterministas. **La publicación es siempre un PR revisado por una persona.** Perfil activo: CreaNovas B2C → `CreaNovaBlog`.

```powershell
pip install -r requirements.txt
$env:PYTHONPATH="src"; $env:PYTHONIOENCODING="utf-8"
python -m seoagent doctor                 # configuración y archivos de contexto
python -m seoagent research               # prioriza el backlog
python -m seoagent run <slug>             # brief -> draft -> lint + judge
python -m seoagent images <slug>          # plan de imágenes + prompts (Nano Banana)
python -m seoagent publish <slug>         # escribe el post en el clon del blog (--pr abre el PR)
pytest -q                                 # 35 tests, sin red
```

Por defecto usa el proveedor `mock` (no publicable). Para contenido real: copia `.env.example` a `.env` y elige un LLM ([`docs/operations.md`](docs/operations.md)).

### Estado frente a lo planeado

| Pieza | Estado |
|---|---|
| Research SEO/AEO (scoring de SERP, backlog priorizado) | Hecho (sin volumen/dificultad de keywords; ver roadmap) |
| Brief, draft, evals (lint + judge), bucle de corrección | Hecho; validado con Gemini 2.5 Flash |
| Pipeline de imágenes (plan, prompts, presets, WebP) | Hecho; la generación es manual |
| Integración con Hugo (post, FAQ/JSON-LD, UTM, PR) | Hecho; imágenes y `cover_alt` aún manuales |
| `02_content_strategist` propio (clústeres pilar/satélite) | Parcial: lo cubren `research` + `backlog.csv` |
| `03_calendar_generator` propio | Pendiente |
| Medición (Search Console) y share-of-model (AEO) | Hecho; sin datos reales aún |

## Estructura

```
CLAUDE.md          guía de trabajo (empieza aquí)
MASTER.md          especificación completa del sistema
docs/              architecture · images · publishing · operations · decisions · porting · roadmap
config/            project.yaml (única fuente de configuración) · connectors.yaml
context/           perfil CreaNovas del blog: offer, icp, entity-facts, brand-voice, proof-points, visual-style
agents/            prompts: briefer · writer · critic · image_director
src/seoagent/      cli, pipeline, harness, llm, images, publish_hugo, evals/, tools/
data/              backlog.csv · aeo_queries.csv (+ carpetas locales ignoradas)
brands/ · skills/  capa compartida de marca e investigación (ver arriba)
tests/ · .github/  tests offline · CI y plantilla de PR
```

## Documentación

| Quiero… | Lee |
|---|---|
| Trabajar en el repo (reglas, comandos, trampas) | [`CLAUDE.md`](CLAUDE.md) |
| Entender la estrategia y el diseño completo | [`MASTER.md`](MASTER.md) |
| Saber cómo corre un post y cómo se evalúa | [`docs/architecture.md`](docs/architecture.md) |
| Generar y procesar imágenes | [`docs/images.md`](docs/images.md) |
| Publicar en el blog y qué exige la plantilla | [`docs/publishing.md`](docs/publishing.md) |
| Instalar, configurar y resolver problemas | [`docs/operations.md`](docs/operations.md) |
| Entender por qué se decidió así | [`docs/decisions.md`](docs/decisions.md) |
| Reutilizarlo para otra marca | [`docs/porting.md`](docs/porting.md) |
| Ver qué falta | [`docs/roadmap.md`](docs/roadmap.md) |

## Regla de arquitectura (no negociable)

Ningún insight del research compartido pasa a un artículo publicado sin pasar primero por el `content
strategist` de este repo — así se evita contenido genérico o "reciclado" entre CreanovaBlog, LeverestBlog,
los carruseles de Instagram/TikTok y los posts de LinkedIn, aunque todos beban del mismo research.
