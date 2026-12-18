# Portar el motor a otra marca u otro blog

Un **perfil** es lo que cambia entre ofertas; el motor (`src/`, `agents/`, `tests/`) no se toca.

## Qué reemplazar

| Archivo | Qué poner |
|---|---|
| `config/project.yaml` | `site.*` (marca, dominio, idioma, CTA, autor), `publish.*` (destino, ruta del clon, UTM), umbrales de `eval`, `research.*` (competidores, autoridades), `images.real_cases` |
| `context/offer.md`, `icp.md`, `entity-facts.md`, `brand-voice.md` | La oferta, el público, los hechos canónicos y la voz. Marca `TODO` lo que no esté verificado: el contenido no lo mencionará |
| `context/proof-points.yaml` | **Únicas** afirmaciones y cifras que pueden presentarse como hechos, y casos aprobados |
| `context/visual-style.md` | Paleta, estilo y reglas visuales de la marca |
| `data/backlog.csv`, `data/aeo_queries.csv` | Temas (`slug, keyword, intent, icp_fit, business_value, status`) y preguntas a sondear |
| `.env` | Claves del LLM y herramientas (nunca versionado) |

## Pasos

1. Duplica el perfil actual en una rama y reemplaza los archivos anteriores. No dejes datos de otra marca.
2. `python -m seoagent doctor` debe listar todos los archivos de contexto como `ok`.
3. `pytest -q` en verde (los tests usan `mock`).
4. Corre un tema con `mock` para validar el flujo y luego con un LLM real.
5. Publica el primer post por PR y revisa el contrato de [`publishing.md`](publishing.md) en el blog nuevo.

## Límites actuales

- El lint y los prompts están calibrados para **español neutro de Latinoamérica** (frases prohibidas, encabezados de FAQ, tono). Un blog bilingüe (por ejemplo el de AI Leverest, ES/EN) necesita variantes de lint y de prompts por idioma: aún no existen.
- El destino soportado es **Hugo** con la plantilla de `CreaNovaBlog` (`publish.target: hugo`); existe un modo `markdown` genérico sin plantilla.
- `brands/aileverest` está incompleto a propósito (voz y psicografía en `TODO`): no se debe generar texto real para esa marca hasta validarlo.

## Si es un perfil de otro cliente

Este repo es público. Mantén ese perfil en un repo privado o en una rama que no se publique; no lo subas aquí.
