# Roadmap y pendientes

Lo que **no** está hecho o verificado, ordenado por impacto. Regla del sistema: si un cambio no mueve una métrica de [`MASTER.md`](../MASTER.md) §1 en 2–3 semanas, se revierte.

## Pendientes de producto y contenido

| Pendiente | Responsable | Nota |
|---|---|---|
| Material real aprobado para el caso TechSparks (o confirmar si la niña de la foto actual es del equipo) | Fundador | Sin esto no se ilustra esa sección; el alt actual no lo afirma |
| Precio, garantía, fechas de los Tópicos 1–4 y perfiles sociales oficiales | Fundador | `TODO` en `offer.md` y `entity-facts.md`; el contenido no los menciona hasta completarlos |
| Pedir reindexación de los dos posts en Search Console | Fundador | Tarea humana |
| Subir la cadencia a 2–3 posts/semana en configuración y `MASTER.md` | Fundador + agente | Hoy no está reflejada en `project.yaml` |
| Importar volumen de palabras clave (Keyword Planner / Ahrefs / Semrush) al backlog | Fundador | `research` puntúa con 3–5 resultados SERP, sin volumen ni dificultad |
| Dar portada propia coherente al resto de los posts futuros (figura centrada para el recorte 2.2:1) | Agente | Añadirlo al prompt del `image_director` |

## Pendientes técnicos

| Pendiente | Por qué |
|---|---|
| **`publish` debe copiar imágenes y escribir `images` y `cover_alt`** | Hoy es manual y es fácil olvidarlo |
| **Test que compare `images.presets.*.display_max_px` con el CSS del blog** | El acoplamiento se mantiene a mano |
| **Modelo distinto para `judge`** (`llm.stages.judge`) | D3 incumplida: mismo modelo que el redactor |
| **Golden set** (10 posts buenos y malos) en `evals/` | Evitar regresiones al cambiar prompts o lint |
| Reconciliar `brands/creanovas` con `context/*` (D8) | Palabras vetadas y canales divergen |
| Sincronizar `context/offer.md` desde el repo de la landing (con `gh`) | Hoy es un snapshot manual del 2026-12-14 |
| Estratega propio (clústeres pilar/satélite, intención) y calendario de blog | Listados como faltantes en la capa compartida; hoy lo cubre en parte `research` + `backlog.csv` |
| ~~Variantes de lint y prompts por idioma~~ — **resuelto 2026-12-20**: `locales.en` + `localize` + `publish --lang en` (ver D11 y D13). Falta `locales` para otros idiomas/sitios | creanovas no tiene EN |
| `posts-publish`: sin servidor persistente para el dashboard (HTML que se regenera); no junta ES y EN en un mismo PR; el clon de `CreaNovaBlog` no existe como hermano, así que los jobs de `creanovas` fallan en el preflight hasta clonarlo | Ver D13 y `docs/posts-publish.md` |
| Rutas de LLM por etapa (modelo barato para `brief`/`images`, mejor para `draft`) | Coste y calidad |
| `mock.py` siempre genera contenido con sabor CreaNovas (marca, slugs `/posts/...`, paleta `#FFC857`) sin importar `--site` | Un `run --site aileverest` con `mock` pasa por el pipeline real pero el lint lo marca `needs_human` por enlaces internos inexistentes (`/posts/...` en vez de `/es/posts/...`) — es una limitación conocida del fixture de pruebas, no un bug del plumbing multi-sitio; no vale la pena hacer `mock.py` site-aware solo para esto |
| Page-bundle de imágenes (`cover.*`, `.Resources.GetMatch`) y `layouts/_default/_markup/render-image.html` no existen en `LeverestBlog` | A diferencia de `CreaNovaBlog`, hoy no hay convención de portada/miniatura ni ancho fijo por preset en el CSS del blog (solo `max-width:100%` dentro de `--max-w:720px`); `images.presets.*.display_max_px` del perfil `aileverest` es una aproximación sin verificar contra una regla CSS dedicada (ver D11) |
~~Validar voz de marca e ICP psicográfico de AI Leverest antes de generar contenido real~~ — **resuelto 2026-12-19**: Cris pobló `brands/aileverest/*` (tagline, personalidad, tabú, frases ancla, hooks, arquitectura dual Academy/Lab) y se propagó a `context/aileverest/{brand-voice.md,icp.md,offer.md}`; `CLAUDE.md` ya no bloquea proveedor real para este perfil por este motivo. Sigue aparte: precios/casos de cliente del Lab (ver fila de abajo).
| Research de dominios competidores para `aileverest` | `config/project.aileverest.yaml` → `research.competitor_domains` está vacío; la lista de autoridad es genérica (McKinsey, HBR, MIT…), no investigada para este nicho |
| Precios, garantías y casos de cliente reales del Lab/Academia de AI Leverest | `context/aileverest/{offer,entity-facts,proof-points}` tienen TODO explícitos; el sitio en vivo muestra el precio como placeholder (`USD [X]`) |

## Pendientes del blog (`CreaNovaBlog`)

- Las fechas del listado salen en inglés ("16 December 2026"); formatear en español.
- Medir LCP/Lighthouse de la portada y del listado (no se ha medido).
- Revisión visual en pantalla, escritorio y móvil, de las tarjetas y de los posts (las medidas se verificaron por HTML y cálculo).

## Pendientes del blog (`LeverestBlog`, perfil `aileverest`)

Verificado directamente contra las plantillas reales del repo `jcris21/LeverestBlog` (2026-12-18), comparado con el contrato ya documentado en [`publishing.md`](publishing.md) (escrito contra `CreaNovaBlog`):

- **Coincide:** `faq:` en el front matter → JSON-LD `FAQPage` (en `seo-head.html`); `images[0]` → `og:image`/`twitter:image`.
- **No coincide / no existe todavía:** convención de page-bundle `cover.*` + `.Resources.GetMatch`; partial `layouts/_default/_markup/render-image.html`; manejo de miniatura en `list.html` (hoy es texto puro, sin imagen).
- **Ruta real de contenido:** `defaultContentLanguageInSubdir = true` en `hugo.toml` → los posts en español viven en `content/es/posts/<slug>/index.md` y se sirven en `/es/posts/<slug>/` (NO en `/posts/<slug>/` como asume `CreaNovaBlog`). `config/project.aileverest.yaml` ya refleja esto (`posts_dir`, `posts_url_prefix`, `posts_base_url`).
- **CTA automático:** cada post trae un bloque fijo "Visitar el Lab" / "Visitar la Academia" (ver D11/D12) — no hay que inyectar uno.
- **Pendiente:** escribir un `docs/publishing-aileverest.md` paralelo a `publishing.md` documentando este contrato completo (hoy solo vive disperso en D11/D12 y en los comentarios de `config/project.aileverest.yaml`).

## Hitos

- **Hecho:** pipeline completo validado con `mock` y con Gemini real; 1 post generado por el agente y publicado por PR; paso de imágenes con presets; 35 tests offline; contrato de publicación documentado.
- **Siguiente:** 3 posts por semana con revisión humana, línea base de `aeo-probe`, primer ciclo de `measure` con datos de Search Console.
- **Después:** golden set, rutas de modelo por etapa, panel AEO multi-motor, atribución UTM → ventas.
