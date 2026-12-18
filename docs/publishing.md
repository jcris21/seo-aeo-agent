# Publicación en el blog Hugo (contrato con `CreaNovaBlog`)

El agente **no** vive en el repo del blog, y el blog no sabe nada del agente: se hablan por un contrato de archivos. Este documento es ese contrato. Verificado contra `jcris21/CreaNovaBlog` el 2026-12-18 (Hugo 0.168.0 extended).

## Qué hace `publish`

`python -m seoagent publish <slug>` toma `runs/<slug>/final.md` y escribe `content/posts/<slug>/index.md` en el clon del blog (ruta en `publish.blog_repo_path`, por defecto `../CreaNovaBlog`; el clon se detecta por la presencia de `hugo.toml`). Sin clon, escribe en `site/hugo/` como área de pruebas. Con `--pr` crea la rama `seo/<slug>`, hace commit de `content/posts/<slug>` (incluidas las imágenes que ya estén en esa carpeta), empuja y abre el PR con `gh`. **Solo se ejecuta si el usuario lo pide.** Un post `mock` o con evals fallidos no se publica sin `--force`.

Transformaciones sobre el borrador, porque la plantilla ya hace esas tareas:

- Mueve el FAQ del cuerpo al front matter (`faq:`); la plantilla lo muestra y genera el JSON-LD `FAQPage`.
- Quita el H1 del cuerpo (la plantilla pinta el título).
- Añade UTM a cada enlace Markdown que apunte exactamente a `site.cta_url`: `?utm_source=blog&utm_medium=seo&utm_campaign=<slug>` (otros enlaces a `creanovas.cc` no se tocan).
- Fija `date` y `lastmod` a hoy y `images` a `publish.default_image`.

## Front matter

| Campo | Lo escribe | Uso en el blog |
|---|---|---|
| `title`, `description`, `summary` | `publish` | `<title>`, meta, tarjeta del listado |
| `date`, `lastmod` | `publish` | Schema `Article`, orden del listado |
| `tags`, `categories` | `publish` | Taxonomías |
| `faq` (`question`, `answer`) | `publish` | Sección FAQ + JSON-LD `FAQPage` |
| `images` | `publish` (por defecto) → **tú** (portada real) | `og:image`, `twitter:image`, `Article.image` (la primera, con `absURL`) |
| `cover_alt` | **tú** | `alt` de la portada |

Las imágenes del cuerpo se referencian con Markdown estándar `![alt](archivo.webp)`; un título opcional (`"texto"`) se convierte en pie de foto.

## Estructura de un post (page bundle)

```
content/posts/<slug>/
├─ index.md
├─ cover.webp          # preset cover   (1200×630)
├─ <nombre>.webp       # preset inline  (780×520) o portrait (600×800)
```

El nombre `cover.*` es obligatorio: lo buscan la plantilla del post y la del listado.

## Lo que el blog debe tener

| Pieza en `CreaNovaBlog` | Función |
|---|---|
| `hugo.toml` | Detecta el clon y define `baseURL`, taxonomías y paginación |
| `layouts/_default/single.html` | Renderiza `faq`, JSON-LD `Article` + `FAQPage`, y el bloque de portada (`.Resources.GetMatch "cover.*"`, `cover_alt`, `fetchpriority=high`) |
| `layouts/_default/_markup/render-image.html` | Imágenes del cuerpo con `width`/`height` reales, `loading=lazy` y clase `portrait` si es vertical |
| `layouts/_default/list.html` | Miniatura del listado: genera 1200 px WebP desde `cover.*`; sin portada usa `/images/og-default.png` |
| `layouts/partials/seo-head.html` | `og:image` y `twitter:image` desde `images[0]` |
| `static/css/style.css` | Anchos de imagen (**deben coincidir con `display_max_px`**): portada 640, interior 520, vertical 300; miniatura a ancho completo con proporción 2.2:1 |
| `static/llms.txt`, `layouts/robots.txt`, sitemap, RSS | AEO: bots de IA permitidos y mapa del sitio |
| `.github/workflows/hugo.yml` | Compila con Hugo 0.168.0 extended y despliega a Pages al empujar a `main` |

## Lista de verificación antes de fusionar un PR de contenido

- [ ] `runs/<slug>/eval.vN.json` adjunto o resumido; lint y judge en verde.
- [ ] Afirmaciones y cifras verificadas contra `context/proof-points.yaml`.
- [ ] Datos de la marca coinciden con `context/entity-facts.md`.
- [ ] Enlaces internos y CTA funcionan; el JSON-LD valida.
- [ ] Portada y `cover_alt` presentes; imágenes en el bundle, en WebP y dentro del tope.
- [ ] `hugo --gc --minify` compila sin errores ni avisos y el HTML trae `og:image` absoluto.
- [ ] Ninguna foto o nombre de un menor sin consentimiento documentado.

Después del despliegue: comprobar en vivo que cada imagen responde 200 como `image/webp` y pedir la reindexación en Search Console (tarea humana).

## Probar localmente sin navegador

```powershell
hugo --gc --minify --baseURL "https://blog.creanovas.cc/" -d $env:TEMP\hugo-out
```

Revisa en `index.html` del post: `<img>` de portada con `width`/`height`, `og:image` y `Article.image` absolutos, y en el listado la miniatura con su `width`/`height`.
