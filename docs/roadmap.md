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
| Variantes de lint y prompts por idioma | Para blogs bilingües |
| Rutas de LLM por etapa (modelo barato para `brief`/`images`, mejor para `draft`) | Coste y calidad |

## Pendientes del blog (`CreaNovaBlog`)

- Las fechas del listado salen en inglés ("16 December 2026"); formatear en español.
- Medir LCP/Lighthouse de la portada y del listado (no se ha medido).
- Revisión visual en pantalla, escritorio y móvil, de las tarjetas y de los posts (las medidas se verificaron por HTML y cálculo).

## Hitos

- **Hecho:** pipeline completo validado con `mock` y con Gemini real; 1 post generado por el agente y publicado por PR; paso de imágenes con presets; 35 tests offline; contrato de publicación documentado.
- **Siguiente:** 3 posts por semana con revisión humana, línea base de `aeo-probe`, primer ciclo de `measure` con datos de Search Console.
- **Después:** golden set, rutas de modelo por etapa, panel AEO multi-motor, atribución UTM → ventas.
