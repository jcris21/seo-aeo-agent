# Registro de decisiones

Formato corto: contexto → decisión → consecuencias. Las entradas **no se reescriben**: si algo cambia, se añade una nueva que reemplaza a la anterior.

## D1 · Workflow determinista con puntos de juicio, no agente autónomo (2026-12)
**Contexto.** La tarea (investigar, redactar, evaluar, publicar) tiene pasos conocidos de antemano. **Decisión.** El LLM interviene solo en `brief`, `draft`, `judge` e `images`; el resto son reglas. **Consecuencias.** Más barato, reproducible y auditable; un agente solo se justificaría si aparecieran pasos desconocidos o recuperación autónoma de errores.

## D2 · La publicación es un PR revisado por una persona (2026-12)
**Contexto.** Riesgo de contenido masivo de bajo valor (política de spam de Google) y de contenido sobre menores. **Decisión.** `publish` escribe archivos; `--pr` es explícito; nada se fusiona solo. **Consecuencias.** El cuello de botella es la revisión humana, a propósito; la cadencia se limita por cuota.

## D3 · El juez debe ser un modelo distinto del redactor (2026-12)
**Contexto.** Un modelo que se califica a sí mismo se sesga. **Decisión.** Política: `llm.stages.judge` ≠ `llm.stages.draft`. **Estado.** **Incumplida hoy:** todas las etapas usan el mismo modelo. Pendiente en el roadmap.

## D4 · Marca y público canónicos (2026-12-16)
**Decisión del fundador.** La grafía es **CreaNovas** y la edad es **10–17**. Un artículo anterior decía "8–9 años" y se corrigió. Consecuencia: la consistencia de entidad ayuda a la citabilidad AEO; "CreaNova" solo queda en material heredado de la landing.

## D5 · Imágenes: plan determinista, generación manual (2026-12-16)
**Decisión.** `images` calcula el cupo y las ranuras con reglas y valida con lint; el LLM solo escribe prompts y alt. La generación es manual (los modelos de imagen de Google dan 429 en el plan gratuito). Sin texto, logos ni personas reales; los casos reales solo con material real aprobado. **Consecuencias.** Se evitó que el director generara una imagen del caso TechSparks: ahora el lint lo rechaza.

## D6 · Medidas de imagen estándar, iguales en todos los posts (2026-12-17)
**Contexto.** Las imágenes se mostraban demasiado grandes (a todo el ancho del texto). **Decisión.** Tres presets (`cover`, `inline`, `portrait`) con tamaño almacenado, ancho mostrado y tope de peso; `images-process` los aplica. **Consecuencias.** `display_max_px` queda acoplado al CSS del blog (se sincroniza a mano; ver roadmap).

## D7 · Repos separados; este repo es público (2026-12-18)
**Decisión.** El blog (contenido y plantillas, se despliega a Pages) y el agente (código, prompts, evals) viven en repos distintos y se hablan por el contrato de [`publishing.md`](publishing.md). **Consecuencias.** Al ser público, no se versionan secretos, `runs/`, exports de Search Console ni perfiles internos de otros clientes; el perfil B2B de ejemplo que existía en el proyecto local se dejó fuera.

## D8 · Dos capas de marca: `brands/` (compartida) y `context/` (blog) (2026-12-18)
**Contexto.** El repo ya traía `brands/` y `skills/` compartidos con `Content-agentic-system` y LinkedinOS; el pipeline del blog tiene su propio `context/` curado con presupuesto por etapa. **Decisión.** Conviven. `brands/` es la fuente transversal de voz e ICP; `context/` es la versión curada para texto de blog. **Divergencias conocidas (sin resolver):** `brand_icp.json` veta "Programación", "Certificado" y "Autónomo", mientras `context/brand-voice.md` veta otras frases y la oferta sí menciona el certificado de finalización; `brand_icp.json` lista Instagram y TikTok como canales y el blog no. **Siguiente paso:** decidir cuál manda y derivar la otra, en un PR aparte.

## D9 · El caso TechSparks (2026-12-16)
**Decisión del fundador.** Se puede citar el equipo TechSparks (Technovation Girls 2025, Perú) sin nombres de menores, con consentimiento confirmado de las familias. **Consecuencias.** No hay imagen generada del caso; falta material real aprobado. El alt no afirma que ninguna persona concreta de una foto pertenezca al equipo.

## D10 · Sin pruebas visuales automatizadas de proporciones (2026-12-17)
**Decisión.** En lugar de tests de navegador para comprobar proporciones, se fijan medidas replicables por preset y se verifica por el HTML generado (dimensiones, `og:image`) y por cálculo del recorte. **Consecuencias.** Más simple y estable; no detecta defectos puramente visuales, así que una revisión humana en pantalla sigue siendo la última barrera.

## D11 · Multi-sitio (`--site`): un repo alimenta CreaNovas Y AI Leverest (2026-12-18)
**Contexto.** El fundador pidió explícitamente que este repo "también incluya promover aileverest.online y lab.aileverest.online, no solo creanovas" — y la memoria de proyecto confirma que el engine siempre se pensó para alimentar ambos blogs, no para un fork por cliente. `docs/porting.md` describe un flujo de rama/fork, pero ese flujo es para clientes **externos**; no aplica a las dos propiedades propias del fundador que deben convivir en el mismo repo y rama al mismo tiempo. **Decisión.** Se añadió una bandera global `--site` (default `creanovas`, 100% compatible hacia atrás: ningún archivo del perfil CreaNovas cambia de ruta). Un sitio no-default usa subcarpetas namespaced — `context/<site>/`, `agents/<site>/`, `data/<site>/`, `runs/<site>/<slug>/` — y un archivo de config sufijado `config/project.<site>.yaml` (no subcarpeta, para que `config/connectors.yaml` siga siendo inequívocamente compartido). **Perfil `aileverest` creado** con esta bandera: Español únicamente por ahora (ver roadmap — el blog es bilingüe pero el lint/prompts hoy son solo-español, igual que ya advertía `docs/porting.md` antes de este cambio); `images.real_cases: []` porque no hay ningún caso de cliente real aprobado todavía (las tarjetas [BANCA]/[SALUD]/[FINTECH] del Lab son placeholders explícitos del propio sitio).

## D12 · CTA vacío para AI Leverest: la plantilla del blog ya lo resuelve (2026-12-18)
**Contexto.** El plan inicial para dar soporte a dos propiedades (Lab + Academia) desde un mismo post iba a ser una rediseño de `lint.py`/`publish_hugo.py` para aceptar una lista de `cta_url` + UTMs por post. Al clonar e inspeccionar las plantillas reales de `jcris21/LeverestBlog` (`layouts/_default/single.html`) se descubrió que **cada post ya renderiza automáticamente** un bloque fijo con dos botones — "Visitar el Lab" y "Visitar la Academia" (`site.Params.labUrl`/`academyUrl`) — sin que el contenido del post tenga que elegir uno. **Decisión.** Se simplificó el diseño: `site.cta_url` ahora puede ser `""`, y `evals/lint.py`/`publish_hugo.py` saltan los chequeos de CTA inline/UTM cuando está vacío. El perfil `aileverest` usa `cta_url: ""`. **Consecuencias.** Menos código, y el writer puede mencionar ambas propiedades de forma narrativa sin que el lint lo exija.

## D13 · `posts-publish`: cola local con estados, concurrencia solo donde es segura (2026-12-20)
**Contexto.** Publicar un post exigía encadenar a mano `images-publish`, `publish` y `open_pr` (más `localize` para EN), con errores que dejaban el clon del blog sucio o ramas a medias. **Decisión.** Un orquestador (`src/seoagent/posts_publish/`) con cola en archivos (`runs/<site>/_queue/`), estados validados y un dashboard HTML estático. Hasta 3 jobs se *preparan* en paralelo por marca (solo lectura); escribir bundles y tocar git va de a uno por marca (lock), porque todos los jobs de una marca comparten un único clon y una sola rama activa. La revisión humana se registra con `approve` (hash del texto, ignora imágenes) y es obligatoria; el PR solo se abre con `run --pr`. Los bundles se escriben todo-o-nada por lote y los fallos tras el push se reanudan sin reescribir. `pipeline.publish` no se usa (marcaba el backlog antes de tiempo): el backlog pasa a `published` en `sync`, al fusionarse el PR. **Consecuencias.** No hay servidor ni proceso residente: "async" es una cola persistente más un worker que se lanza cuando hace falta. No junta ES y EN en un mismo PR (EN exige el ES ya en `main`). `creanovas` queda bloqueado en el preflight hasta que exista el clon de `CreaNovaBlog`.
