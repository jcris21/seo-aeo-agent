# Operación y solución de problemas

## Instalación

```powershell
git clone https://github.com/jcris21/seo-aeo-agent
git clone https://github.com/jcris21/CreaNovaBlog        # clon HERMANO: queda en ..\CreaNovaBlog
cd seo-aeo-agent
pip install -r requirements.txt
$env:PYTHONPATH="src"; $env:PYTHONIOENCODING="utf-8"
python -m seoagent doctor
pytest -q
```

Requiere Python ≥ 3.10 (dependencias: `requests`, `pyyaml`, `python-dotenv` y `pillow`, esta última para `images-process`), `git` y `gh` (autenticado) para `publish --pr`, y Hugo 0.168.0 *extended* solo si quieres compilar el blog localmente.

## Configuración

Todo está en `config/project.yaml`; las claves van en `.env` (copia de `.env.example`, **nunca** se versiona).

| Variable | Para qué |
|---|---|
| `LLM_PROVIDER` | `mock` (por defecto) · `openai_compat` · `gemini` · `anthropic` · `cli` |
| `LLM_MODEL`, `LLM_BASE_URL` | Modelo y endpoint (por ejemplo `gemini-2.5-flash`, o Ollama en `http://localhost:11434/v1`) |
| `LLM_API_KEY` | Clave del proveedor `openai_compat` / `gemini` (`GEMINI_API_KEY` también sirve para Gemini) |
| `ANTHROPIC_API_KEY` | Proveedor `anthropic` |
| `LLM_CLI_CMD` | Proveedor `cli` (por ejemplo `claude -p`); sin clave de API |
| `TAVILY_API_KEY` | Investigación SERP; sin ella se usan fixtures `data/serp/<slug>.json` (locales) |
| `PERPLEXITY_API_KEY` | `aeo-probe` (citas reales con web) |

Para separar roles (el juez debe ser otro modelo que el redactor) define `llm.stages.judge` en `project.yaml`.

## Rutina de un post

```powershell
python -m seoagent research
python -m seoagent run <slug>              # revisa runs/<slug>/final.md y eval.vN.json
python -m seoagent images <slug>           # prompts → generar a mano → images-process
python -m seoagent publish <slug>          # escribe el post en el clon del blog
# añade las imágenes a content/posts/<slug>/, cover_alt y images en el front matter
python -m seoagent publish <slug> --pr     # solo si decides abrir el PR
```

## Medir

`measure --gsc data/gsc/queries.csv` (export de Search Console de `blog.creanovas.cc`) y `aeo-probe` (preguntas de `data/aeo_queries.csv`). Anota lo aprendido en `memory/learnings.md` con el formato `YYYY-MM-DD | slug | qué pasó | regla para la próxima vez`.

## Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `doctor` dice `mock` aunque configuraste un LLM | `.env` ausente o `LLM_PROVIDER` sin definir | Revisa `.env`; recuerda que los tests fuerzan `mock` a propósito |
| Corrida `needs_human` | El lint o el judge siguen fallando tras 2 revisiones | Lee `eval.vN.json`, corrige el borrador a mano o ajusta el prompt |
| `publish` se niega | El post es `mock` o no pasó los evals | Corre con un LLM real; `--force` solo para demos |
| Error 429 en modelos de imagen | El plan gratuito de Google no incluye imágenes | Genera las imágenes a mano con los prompts de `images.md` |
| `claude -p` falla con prompts largos (Windows) | Límite del proveedor `cli` | Usa un proveedor de API |
| El borrador llega envuelto en ```` ```markdown ```` | El modelo cercó la respuesta | `strip_fence` lo limpia; si cambia el formato, ajústalo ahí |
| `images-process` dice "no cabe en max_kb" | La imagen es demasiado compleja para el tope | Recorta más cerca (`--zoom`) o simplifica la imagen; no subas el tope |
| El listado no muestra la miniatura | El post no tiene `cover.*` en su carpeta | Añade `cover.webp` (ver `images.md`) |
| La miniatura se ve al lado o con medidas viejas | Caché del navegador | Recarga sin caché (Ctrl+F5) |

## CI

`.github/workflows/ci.yml` corre `pytest -q` en cada PR (Python 3.11). Los tests son offline. La plantilla de PR (`.github/pull_request_template.md`) es la lista de verificación humana para contenido.
