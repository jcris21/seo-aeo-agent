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

## Qué falta construir aquí (específico de este repo, no transversal)

- `02_content_strategist` propio — keyword clustering + mapeo pillar/cluster + intención de búsqueda (distinto del strategist de carrusel, que piensa en hooks/arquetipos).
- `03_calendar_generator` propio — cadencia de publicación de blog (no la cadencia diaria/semanal de carrusel o LinkedIn).
- Pipeline de research técnico SEO/AEO: keyword research, gap de competidores, estructura de contenido para citación en answer engines (schema markup, FAQ, etc.) — fuera del alcance de `01_content_researcher` genérico.
- Integración con el repo de cada blog (Hugo) para publicar el artículo final.

## Regla de arquitectura (no negociable)

Ningún insight del research compartido pasa a un artículo publicado sin pasar primero por el `content
strategist` de este repo — así se evita contenido genérico o "reciclado" entre CreanovaBlog, LeverestBlog,
los carruseles de Instagram/TikTok y los posts de LinkedIn, aunque todos beban del mismo research.
