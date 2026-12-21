# posts-publish: cola de publicación ES/EN con estados

Comando que orquesta, de extremo a extremo, lo que antes se hacía a mano: `approve` → `images-publish` → bundle del
post → `publish` → PR al blog. Cubre `aileverest` (ES y EN) y `creanovas` (solo ES). Decisión: [D13](decisions.md).

**No es publicación automática.** Un humano aprueba el texto (`approve`) y otro paso explícito abre el PR (`run --pr`).
El comando nunca fusiona PRs ni toca el repo del Lab.

## Dónde vive

| Qué | Ruta |
|---|---|
| Código | `src/seoagent/posts_publish/` (`models`, `store`, `preflight`, `stages`, `worker`, `importer`, `dashboard`, `commands`) |
| Aprobación | `src/seoagent/approve.py` → `runs/<site>/<slug>/approved.json` (ES) y `.../en/approved.json` (EN) |
| Estado de la cola | `runs/<site>/_queue/jobs/<lang>-<slug>.json`, `events.jsonl`, `git.lock` (todo ignorado por git) |
| Dashboard | `runs/dashboard.html` (se regenera con `posts-publish dashboard`) |
| Tests | `tests/test_posts_publish_*.py` |

## Flujo

```powershell
python -m seoagent --site aileverest approve <slug> --by "Cris"              # ES revisado
python -m seoagent --site aileverest posts-publish enqueue <slug>
python -m seoagent --site aileverest posts-publish run                       # preflight + bundles; se detiene en `staged`
python -m seoagent --site aileverest posts-publish run --pr                  # SOLO si el usuario lo pide: abre el PR
python -m seoagent --site aileverest posts-publish sync                      # tras fusionar: published + pull de main
python -m seoagent --site aileverest approve <slug> --lang en --by "Cris"    # y lo mismo para EN, cuando ES esté en main
python -m seoagent --site aileverest posts-publish enqueue <slug> --lang en
```

`status [--json] [--all-sites]`, `retry`, `cancel`, `import-published` (detecta lo que ya está en `main` del blog) y
`dashboard` completan el conjunto. `--all-sites` aplica a todas las marcas (las marcas se descubren con `config/project*.yaml`).

## Estados de un job

`queued → preflight → ready → writing_bundle → verifying → staged → opening_pr → pr_open → published`, más `failed`
(con `error: {kind: retryable|permanent, code, message}`) y `cancelled`. Cada cambio queda en `events.jsonl`.
Un job es `(sitio, slug, idioma)`; un lote es el conjunto de `ready` de un idioma y genera un PR.

## Qué garantiza

- **Preflight sin efectos** (junta todos los problemas): estado `pass` y no mock, aprobación vigente (el hash ignora las
  imágenes pero no el texto), clon del blog presente, en `main` y limpio, el bundle no existe aún, imágenes y alts
  válidos (dry-run de `images-publish`). EN exige además el bundle ES **ya fusionado en `main`**.
- **Concurrencia:** hasta 3 jobs en preparación en paralelo por marca (solo lectura). Escribir bundles y tocar git va de a
  uno por marca (`git.lock`, recuperable si queda huérfano) porque todos comparten un único clon y una sola rama activa.
  Las marcas no se esperan entre sí.
- **Todo o nada:** si un bundle del lote falla, se borran todos los escritos, el culpable queda con su error y el resto
  `failed` reintentable (`batch_rolled_back`).
- **PR:** si falla antes del push se vuelve a `main`, se borra la rama local y los bundles; si falla `gh pr create` con la
  rama ya subida, `retry` reanuda abriendo el PR de esa rama (`pr_create`), sin reescribir nada.
- Slug, idioma y sitio se validan (sin `../` ni caracteres raros); los mensajes guardados enmascaran claves de API.

## Límites conocidos

- El clon de `CreaNovaBlog` debe existir como hermano de este repo; si no, los jobs de `creanovas` fallan en el preflight.
- `creanovas` no tiene `locales.en`: un job EN de ese sitio falla con "idioma no soportado".
- El dashboard es un HTML estático que se refresca solo cada 10 s; no es un servidor.
- Un `pr_open` se pasa a `published` con `sync` (consulta `gh pr view`); no hay detección automática de la fusión.
