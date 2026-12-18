# MASTER — Sistema agentico de demanda SEO/AEO (motor portable) · perfil activo: CreaNova B2C

> **Perfil activo:** CreaNova, programa de tecnoemprendimiento con IA para hij@s de 10–17 años (propuesta central: repo `jcris21/CreanovasLP`, https://creanovas.cc). **Destino listo para deploy:** blog Hugo `jcris21/CreaNovaBlog` (https://blog.creanovas.cc, GitHub Pages, deploy al push a `main`).
> **Motor portable:** un "perfil" = `config/project.yaml` + `context/*` + `data/backlog.csv` + `data/aeo_queries.csv` + destino de publicación. Cambiar de oferta = cambiar de perfil (guía en [`docs/porting.md`](docs/porting.md)).
> **Documentación:** esta es la especificación del sistema. Para trabajar en el repo empieza por [`CLAUDE.md`](CLAUDE.md); el detalle operativo está en [`docs/`](docs/) (arquitectura, imágenes, publicación, operación, decisiones, portabilidad, roadmap).
> **Estado (2026-12-18):** MVP v0.2. 35 tests verdes (offline). Pipeline validado con `mock` **y con Gemini 2.5 Flash real**; 1 post generado por el agente y publicado por PR (`emprendimiento-para-adolescentes`); paso de imágenes con presets estándar. Pendientes en [`docs/roadmap.md`](docs/roadmap.md).

## 0. Lo que encontré en tus repos (y cómo lo usa el sistema)
**CreanovasLP** (oferta): programa online "Hijos que Crean el Futuro", 5 módulos (Tópico 0–4; hoy solo el 0 está disponible, 1–4 en construcción), 7 momentos por lección, comunidad, certificado, Diagnóstico EMF, ruta "CreaNova en Vivo" con mentor; prueba social verificable: Finalista Global Technovation Girls 2025 (Perú), +100 familias en 4 países. → resumido en `context/offer.md`, `icp.md`, `entity-facts.md`, `proof-points.yaml`.
**CreaNovaBlog** (destino): Hugo + Actions, un post ya publicado, y **AEO ya resuelto a nivel de plantilla**: JSON-LD `Article` + `FAQPage` generado desde front matter (`faq:`), `robots.txt` con bots de IA permitidos, `static/llms.txt`, sitemap, RSS, regla "respuesta primero". → el sistema NO duplica eso: genera el markdown con el front matter exacto (`title, date, lastmod, description, summary, tags, categories, images, faq`), mueve el FAQ del cuerpo al front matter (la plantilla lo renderiza) y quita el H1 (la plantilla ya pinta el título).
**Incoherencias detectadas al inicio y su estado:**
1. Edad: la LP decía **10–17** y un post decía "8–9 años". **Resuelto (2026-12-16):** la edad canónica es 10–17 y el post se corrigió.
2. Typo "tecoemprendimiento" en el post anterior. **Resuelto.**
3. Grafía "CreaNova" vs "CreaNovas". **Resuelto (2026-12-16):** canónica **CreaNovas**.
4. Faltan datos de perfil: **precio, garantía, perfiles sociales y fecha de apertura de los Tópicos 1–4** → siguen en `TODO`; el contenido no los menciona hasta completarlos (ver roadmap).

## 1. Objetivo y métricas (outputs → outcomes)
| Nivel | Métrica | Fuente |
|---|---|---|
| Output | Posts que pasan evals y se publican/semana (meta MVP 2–3) | `runs/`, PRs del blog |
| Outcome SEO | Keywords en Top 3/Top 10, impresiones, CTR | Google Search Console (`blog.creanovas.cc`) |
| Outcome AEO | Share-of-model: % de preguntas de padres donde CreaNova es mencionada/citada | `aeo-probe` |
| Outcome negocio | Clics a creanovas.cc con `utm_campaign=<slug>` → leads/compras | UTM (ya automático) → Hotmart/Meta CAPI (el worker `capi-worker` ya existe en la LP) |

## 2. Estrategia para llegar rápido a Top 3 (sin prometer lo imposible)
Nadie garantiza Top 3. Se maximiza probabilidad y velocidad así:
1. **Long-tail de intención parental en español** (cómo enseñar IA a mi hijo, proyectos con IA para niños, emprendimiento para adolescentes, curso programación vs emprendimiento, seguridad de ChatGPT para niños). Menos competencia que "cursos de programación para niños".
2. **Territorio propio: "tecnoemprendimiento social infantil con IA"** — término casi sin competencia; el blog ya lo ocupa; hay que construir un clúster (pilar + 10–12 satélites enlazados).
3. **Entidad con prueba verificable**: Technovation Girls 2025 es un diferencial citable (artículo "qué es Technovation Girls" + casos reales con consentimiento).
4. **SERP débil medible** (foros/UGC, títulos que no calzan con la intención) → puntaje de `research` (determinista).
5. **AEO desde el diseño:** respuesta directa 30–70 palabras, H2 como preguntas reales, FAQ en front matter, fechas, atribución, `llms.txt`.
6. **Autoridad fuera del blog (humano, semanal):** menciones/entrevistas con Technovation, colegios, medios educativos, comunidades de madres/padres, YouTube/Instagram enlazando. El mayor driver de citación en LLMs; el agente no debe fabricarlo.
**Riesgos propios de B2C con menores:** contenido masivo de bajo valor (política de spam de Google) → cuota baja + evals + PR humano; **menores** → ejemplos ficticios, nunca nombres/fotos sin consentimiento; sin promesas económicas/notas; temas de seguridad con IA (YMYL-ligero) → cautela y fuentes.

## 3. ¿Agente o workflow? (criterio de `/ai-agent-blueprint`)
Casi todo es **workflow determinista**; el LLM solo donde hay juicio: brief, draft, judge. Research (scoring), AEO/formato, publicación y medición→oportunidades son reglas. Patrones: **Reflection** (draft⇄critic), **Tool Use** acotado. Publicación = humano (PR).

## 4. Arquitectura
```
backlog.csv ─► research (Tavily/fixture → score determinista) ─► brief (LLM + SERP + contexto)
                                                                   │
   inner loop (≤2 revisiones): draft (LLM) ─► lint determinista ─► judge (LLM, otro modelo) ─┐
                                   ▲──────────────── correcciones ◄──────────────────────────┘
                 pass ─► Hugo post (front matter + faq + UTM) ─► PR a CreaNovaBlog (humano) ─► deploy Pages
 GSC CSV ─► measure → oportunidades        aeo-probe (Perplexity) ─► share-of-model
                     └──► loop semanal: refrescar/crear + memory/learnings.md
```

## 5. Context manager
`context/manifest.yaml`: carga selectiva y presupuesto duro por etapa (brief: entidad+ICP; draft: entidad+voz+oferta+ICP+pruebas+aprendizajes; judge: entidad+pruebas). Cada pack registra qué fuentes entraron. `memory/learnings.md` (append-only, últimas 40 líneas al writer) cierra el ciclo de feedback sin reentrenar. `entity-facts.md` = una sola fuente de verdad de marca. **Sincronización con la LP:** `offer.md` es un snapshot (2026-12-14); re-sincronizar cuando cambie la LP (siguiente mejora: leerlo del repo con `gh`).

## 6. Harness engineering
Presupuestos por corrida (llamadas/tokens) · allowlist de tools por etapa (`config/connectors.yaml`; el writer no tiene tools) · JSON estructurado con reintento de reparación · trazas `runs/<slug>/trace.jsonl` · artefactos versionados (`draft.vN.md`, `eval.vN.json`) · idempotencia (reusa `brief.json`) · gates de publicación (mock o evals fallidos ⇒ no publica) · fetch SSRF-safe · publicación solo por PR (`publish --pr` es explícito; sin él solo escribe archivos).

## 7. Evals
1. **Lint determinista:** título ≤60 con keyword; description 100–170; summary/tags/categories; 1 H1 con keyword; respuesta inicial 30–70 palabras; ≥4 H2; FAQ ≥3 (`## Preguntas frecuentes` / `### ¿…?`); longitud; ≥2 enlaces internos y ≥2 fuentes externas (el CTA no cuenta); CTA a creanovas.cc; frases prohibidas (es); placeholders; **cifras no respaldadas** (todo `NN%` debe estar en proof-points/oferta).
2. **LLM-judge** (`agents/critic.md`, 6 criterios; pasa con promedio ≥4.0 y mínimo ≥3; modelo ≠ writer). `brand_accuracy` vigila además menores identificables y promesas de resultados.
3. **Outcome evals:** GSC + share-of-model + UTM. Si una regla de lint no predice resultados, se corrige la regla.
Siguiente: *golden set* (10 posts buenos/malos) para no regresionar prompts.

## 8. Loops
| Loop | Cadencia | Disparador → acción | Parada |
|---|---|---|---|
| Inner | por post | fallo lint/judge → corregir solo lo señalado | pass o 2 revisiones ⇒ `needs_human` |
| Outer | semanal | `measure`: `push_top3` (pos 4–10), `rewrite_title_meta` (CTR bajo), `striking_distance` (11–20), `check_indexing` (0 imp.) | cuota semanal |
| Meta | quincenal | resultados reales → ajustar `agents/*.md`/lint + `learnings.md` | no mergear cambio que empeore el golden set |
| AEO | semanal | `aeo-probe` → brechas de cita → contenido/menciones | tendencia 4 semanas |

## 9. Conectores (API / MCP)
| Capacidad | MVP (en el repo) | Fase 2 | Notas |
|---|---|---|---|
| LLM | `openai_compat` (OpenAI, **Ollama**, LM Studio, vLLM, OpenRouter, Groq, DeepSeek, Gemini-compat), `anthropic`, `cli` (`claude -p`), `mock` | routing por etapa | 3 variables de entorno |
| SERP | Tavily o `data/serp/<slug>.json` | DataForSEO (MCP), Bright Data SERP, Apify | Tavily no es rank tracker; usar `gl=`/idioma ES-LATAM al integrar |
| Keywords/volumen | CSV (Ahrefs/Semrush) | Ahrefs/Semrush MCP (verificar plan), Google Keyword Planner, SimilarWeb | confirmar volumen en español por país |
| Resultados SEO | export CSV de **GSC** | GSC API | verificar propiedad `blog.creanovas.cc` |
| Resultados AEO | `aeo-probe` vía Perplexity | panel multi-motor | LLM sin web ≠ respuesta real |
| Publicación | Hugo post en clon local de CreaNovaBlog + `--pr` (git + `gh`) | GitHub MCP | deploy automático al merge |
| Conversión | UTM por post | Hotmart + Meta CAPI (`capi-worker` de la LP), GA4 | cierra outcome de negocio |
| Social/YouTube | — | vidIQ/Canva MCP para derivados (Reels, Pins) | reciclar cada post |
Skills útiles en tu entorno: `ai-native-os:geo-content`, `ai-native-os:share-of-model-audit`, `ai-native-os:eval-and-safety-harness`, `ai-native-os:design-a-loop`, `ecc:seo`, `brightdata-plugin:seo-audit`.

## 10. Agnóstico de LLM
```powershell
$env:LLM_PROVIDER="openai_compat"; $env:LLM_BASE_URL="http://localhost:11434/v1"; $env:LLM_MODEL="llama3.1"   # abierto/local (Ollama)
$env:LLM_PROVIDER="openai_compat"; $env:LLM_API_KEY="..."; $env:LLM_MODEL="..."                                 # cerrado (API OpenAI-compatible)
$env:LLM_PROVIDER="anthropic"; $env:ANTHROPIC_API_KEY="..."; $env:LLM_MODEL="claude-sonnet-5-5"               # Claude API
$env:LLM_PROVIDER="cli"; $env:LLM_CLI_CMD="claude -p"                                                           # sin API key
```
Por etapa (judge ≠ writer) en `config/project.yaml → llm.stages`. Modelos locales pequeños fallarán más lint en español: el loop lo expone.

## 11. File system
```
creanovas-seo-aeo-agent/
├─ CLAUDE.md · MASTER.md · README.md · .env.example · requirements.txt · pyproject.toml
├─ docs/        architecture · images · publishing · operations · decisions · porting · roadmap
├─ brands/ · skills/   capa compartida de marca e investigación (con Content-agentic-system y LinkedinOS)
├─ config/      project.yaml (sitio, publish, LLM, umbrales) · connectors.yaml
├─ context/     manifest.yaml · offer · icp · entity-facts · brand-voice · proof-points · visual-style   ← perfil CreaNovas B2C
├─ agents/      briefer · writer · critic · image_director   (anatomía rol/objetivo/tools/límites/salida/parada)
├─ src/seoagent/ cli · pipeline · harness · context · llm · mock · aeo · measure · images · publish_hugo · tools/ · evals/
├─ data/        backlog.csv · aeo_queries.csv · serp/ · gsc/ · metrics/
├─ memory/ · runs/ (gitignored) · site/hugo/ (staging si no hay clon del blog)
├─ tests/       test_core.py · test_images.py · conftest.py (fuerza `mock`)
└─ .github/     ci.yml · pull_request_template.md
```

## 12. Runbook local
```powershell
pip install -r requirements.txt ; $env:PYTHONPATH="src"
git clone https://github.com/jcris21/CreaNovaBlog ..\CreaNovaBlog      # destino, clon HERMANO (opcional: sin clon escribe en site/hugo/)
python -m seoagent doctor
python -m seoagent research                    # prioriza backlog
python -m seoagent run como-ensenar-a-mi-hijo-a-usar-ia
# revisar runs/<slug>/final.md + eval.vN.json
python -m seoagent images <slug>               # plan de imágenes + prompts (generación manual en Nano Banana)
python -m seoagent images-process SRC DST.webp --preset cover|inline|portrait   # medidas estándar, WebP sin metadatos
python -m seoagent publish <slug>              # escribe content/posts/<slug>/index.md (bloquea mock/fallidos; NO copia imágenes)
python -m seoagent publish <slug> --pr         # rama seo/<slug> + push + PR (HITL); deploy al merge
python -m seoagent measure --gsc data/gsc/queries.csv ; python -m seoagent aeo-probe ; pytest -q
```
Portar a otra oferta: ver [`docs/porting.md`](docs/porting.md).

## 13. Iteración lean
- **Sem 1:** completar TODOs (§0.4), decidir edad/grafía canónicas, conectar 1 LLM real + Tavily, correr 3 posts del backlog, publicar 1–2 tras revisión (PR). Baseline `aeo-probe`. Verificar GSC.
- **Sem 2–3:** 2–3 posts/sem (pilar + satélites enlazados), perfiles oficiales con `entity-facts.md`, 1–2 menciones externas/sem (humano).
- **Sem 3+:** GSC → loop outer semanal; 1 aprendizaje/semana en `learnings.md`.
- **Sem 4–6:** golden set; routing de modelos; refrescar posts en pos. 4–10; reciclar posts a Reels/Pins.
- **Sem 6–8:** DataForSEO/Ahrefs, panel AEO multi-motor, atribución UTM→Hotmart/CAPI.
Regla: si un cambio no mueve una métrica de §1 en 2–3 semanas, se revierte.

## 14. Alcance de `/ai-agent-blueprint`
**Ayuda (~20–25%, decisiones de diseño):** ¿agente o workflow? (evitó sobre-agentizar → §3), tipo/patrón/modalidad, anatomía de prompts (`agents/*.md`), entregable "Blueprint".
**Queda corto:** no conoce SEO/AEO (intención, SERP, E-E-A-T, schema, llms.txt, spam); no genera código ni file system; no cubre context manager, harness, evals, loops, mapa de conectores/MCP, medición real (GSC/AEO), ni portabilidad entre ofertas/destinos (Hugo/UTM/PR). Úsalo como filtro de decisión inicial y plantilla de prompts, no como sustituto del diseño del sistema.

## 15. Paso de imágenes (resumen)
Plan determinista (1 imagen por cada 500 palabras, máx. 5, portada obligatoria, casos reales solo con material real) + una llamada al LLM para prompts y alt + lint. Generación manual; `images-process` deja cada imagen en un preset estándar (cover 1200×630, inline 780×520, portrait 600×800, WebP sin metadatos). Detalle en [`docs/images.md`](docs/images.md); decisiones D5, D6 y D10 en [`docs/decisions.md`](docs/decisions.md).

## 16. Limitaciones (v0.2)
- **Validado:** flujo completo con `mock` y con Gemini 2.5 Flash; `publish --pr` contra GitHub (PR del post y de las imágenes); build de Hugo 0.168.0 con posts generados; despliegue y verificación en vivo.
- **No probado o pendiente:** Perplexity (`aeo-probe`) con datos reales; Search Console real (`measure`); LCP/Lighthouse; revisión visual en pantalla; modelos locales pequeños en español.
- **Limitaciones de diseño:** `research` usa 3–5 resultados sin volumen ni dificultad; `offer.md` es un snapshot manual de la landing; el juez usa hoy el mismo modelo que el redactor (D3); `publish` no copia imágenes; el lint y los prompts están calibrados solo para español LATAM.
- Lista completa y priorizada en [`docs/roadmap.md`](docs/roadmap.md).
