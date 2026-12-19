# ICP AI Leverest — DOS audiencias (el blog sirve a ambas; ver offer.md)

> **Source of truth (hoy):** `brands/aileverest/icp_avatar_matrix.md` (actualizado por Cris, 2026-12-19)
> y `brand_icp.json`. Igual que esos archivos: distinguir confirmado / síntesis editorial / hipótesis;
> no convertir una hipótesis en "la audiencia piensa/siente X".

## Audiencia 1 — Lab (B2B): quien contrataría ingeniería de IA para su empresa
**Confirmado:** modelo B2B, organizaciones SMB y corporativos; el sitio habla a fundadores/líderes de
producto o ingeniería con un piloto de IA atascado, o que necesitan decidir qué construir primero.
**No confirmado (no inventar):** tamaño de empresa objetivo, industria predominante, si comprador y
usuario final son la misma persona, buyer committee, criterios de compra, canal de descubrimiento real
(hipótesis: SEO/AEO del blog + referidos).
**Dolores que el propio sitio nombra:** "funciona en la demo y se rompe en la operación diaria"; "la
visión está aprobada y nada está en producción"; "lo simple ya está automatizado, los flujos valiosos
entre áreas siguen dependiendo de excepciones".
**EN ≠ ES para el Lab (confirmado por Cris, 2026-12-19):** el contenido EN del Lab tiene una capa
adicional — nearshoring de ingeniería de IA a empresas de EE.UU. (equipo LatAm en contexto de negocio
del cliente). Solo aplica a EN, nunca a ES. Hoy no aplica a lo que se genera (blog solo publica ES);
queda documentado para cuando se active EN. No inventar tarifas/tamaño de equipo/modalidad.

## Audiencia 2 — Academia (B2C): quien querría aplicar IA a su trabajo o negocio por su cuenta
**Confirmado:** hispanohablante, foco LatAm, profesionales y dueños de negocio. Programa: The AI
Leverage Method™ (FIND/AUGMENT/CONNECT/AUTOMATE/DELEGATE), 15h grabadas (THINK 1h + BUILD-Claude 14h)
+ 3–5h retos = 18–20h totales, desde cero en Claude.
**Psicografía (síntesis editorial del posicionamiento — NO investigación de clientes, usar con cautela):**
- *Deseos:* menos trabajo manual, más tiempo para lo de mayor impacto, mejores decisiones con IA, un
  método para priorizar (no solo acumular herramientas).
- *Dolores:* tiene acceso a IA pero sigue haciendo trabajo manual; usa herramientas aisladas sin
  convertirlas en sistema; no sabe qué tarea mejorar primero.
- *Objeciones hipotéticas (sin validar con leads reales):* "ya uso ChatGPT, ¿qué aprenderé distinto?";
  "no sé si aplica a mi negocio"; "no sé programar"; "no tengo tiempo"; "¿solo se enseña Claude?".
- *Vocabulario gatillo:* trabajo manual, flujos de trabajo, conectar herramientas, delegar con
  criterio, sistema, IA aplicada, Claude.
**Buyer/usuario:** se asume misma persona en B2C, sin validar con datos.
**Qué sigue sin validar:** perfil demográfico/profesional exacto, cargos/sectores, nivel previo real
de IA, canal de descubrimiento, trigger de compra, tiempo de decisión — ver `icp_avatar_matrix.md`
sección "Preguntas prioritarias" para el checklist completo pendiente con Cris.

## Clasificación editorial (nuevo, ver brand-voice.md)
Cada keyword/post se clasifica en `notes` del brief como `dual-purpose` (sirve a ambas audiencias,
preferido cuando la intersección es real) / `B2C-primary` (CTA conceptual hacia Academia) /
`B2B-primary` (CTA conceptual hacia Lab). Esto NO cambia el CTA real del artículo — el blog ya
muestra ambos botones fijos en cada post (ver `config` `site.cta_url: ""` y D11/D12 en
`docs/decisions.md`) — es solo para que el `briefer` elija el ángulo correcto del h2_outline.

## Cómo esto afecta brief/draft
Un KEYWORD puede apuntar más a una audiencia que a la otra (p.ej. "qué es un AI Product Manager" ya
publicado apela a ambas: quien evalúa contratar el rol — Lab — y quien quiere formarse en el rol —
Academia). El `briefer` debe declarar en `notes` la clasificación (dual-purpose/B2C-primary/
B2B-primary) y a cuál audiencia apela más, sin que eso cambie el CTA.
