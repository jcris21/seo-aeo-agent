# Paso de imágenes

Decide **cuántas imágenes merece un post, dónde van y cómo se piden**, y deja cada imagen en una medida estándar. Es un workflow: el plan y las reglas son deterministas; el LLM solo elige entre las ranuras permitidas y redacta prompts y textos alternativos.

## Flujo

1. **Plan:** `python -m seoagent images <slug> [--file ruta.md]` (por defecto analiza `runs/<slug>/final.md`; `--file` sirve para un post ya publicado). Escribe `runs/<slug>/images.json` y `images.md` (lista de verificación con los prompts).
2. **Generación (humano):** pega cada prompt en Nano Banana. Pide **16:9** para la portada y **3:2** para las interiores (Nano Banana no ofrece 1.91:1; el recorte lo hace el paso 3).
3. **Procesado:** `python -m seoagent images-process ORIGEN DESTINO.webp --preset cover|inline|portrait [--zoom Z --focus X Y]`. Recorta al ratio, redimensiona, **elimina metadatos** y exporta WebP bajando la calidad hasta cumplir el tope de peso; falla con un error claro si no cabe.
4. **Colocación:** deja los `.webp` junto al post (`content/posts/<slug>/`), y en el front matter pon `images: [/posts/<slug>/cover.webp]` y `cover_alt: "..."`. Las interiores van en el cuerpo como `![alt](archivo.webp)`.
5. **Verificación:** compila el blog con Hugo y revisa el HTML (dimensiones, `og:image`). No se hacen pruebas visuales automatizadas de proporciones: las medidas son fijas (D10).

## Medidas estándar (`images.presets` en `config/project.yaml`)

| Preset | Ratio | Almacenado | Mostrado (máx.) | Tope | Uso |
|---|---|---|---|---|---|
| `cover` | 1.91:1 | 1200×630 | 640 px | 150 KB | Portada, `og:image`, miniatura del listado |
| `inline` | 3:2 | 780×520 | 520 px | 80 KB | Ilustración o captura dentro del texto |
| `portrait` | 3:4 | 600×800 | 300 px | 80 KB | Foto vertical (material real) |

Lo almacenado es ≈ 1.5–2× lo mostrado, para pantallas de alta densidad. **`display_max_px` debe coincidir con los anchos del CSS del blog** (ver [`publishing.md`](publishing.md)). En el listado, la miniatura es un recorte centrado 2.2:1 de la portada: la figura debe ir centrada.

## Cuántas y dónde (`plan()` + `lint_plan()`)

- Tope: **1 imagen por cada 500 palabras**, máximo 5; la portada cuenta. Siempre exactamente una portada.
- Una sección de menos de 150 palabras no se ilustra. Se saltan `Preguntas frecuentes`, `FAQ`, `Cuándo NO`, `Primeros pasos`, `Fuentes` y `Conclusión`. Los H3 suman sus palabras a su H2.
- Las secciones que mencionan un **caso real** (`images.real_cases`) se marcan `real_case`: solo admiten material real aprobado, nunca una imagen generada.
- El lint rechaza: sin portada, exceso de imágenes, encabezado desconocido o repetido, ratio fuera de los presets, alt vacío o de más de 125 caracteres, nombre de archivo inválido, prompt vacío, términos prohibidos en el prompt (`photorealistic`, `text that says`, `techsparks`, …) y una imagen generada en una sección de caso real.

## Reglas de contenido

- Estilo aprobado en [`context/visual-style.md`](../context/visual-style.md): ilustración vectorial plana, paleta de la landing (fondo `#150F2E`, acento amarillo `#FFC857` como único foco, turquesa `#5EEAD4`), personajes estilizados con rostros simples.
- **Sin texto, logos ni personas reales** en imágenes generadas. Nada de fotorrealismo.
- El **alt** describe lo que se ve, en español, sin afirmar identidades que no estén verificadas (por ejemplo, no decir que una niña es del equipo TechSparks si no se ha confirmado).
- Una foto real de menores solo se publica con consentimiento documentado de la familia.
- Los prompts van en inglés; los alt, en español.

## Limitaciones

- `publish` **no** copia imágenes ni escribe `cover_alt`; los pasos 3–4 son manuales (ver [`roadmap.md`](roadmap.md)).
- Los modelos de imagen de Google no están disponibles en el plan gratuito (429), por eso la generación es manual.
