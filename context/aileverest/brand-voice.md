# Voz de marca (blog AI Leverest) — PARCIALMENTE PENDIENTE

> Fuente: `brands/aileverest/brand_voice_guide.md` marca esta sección como no definida todavía
> ("A diferencia de CreaNovas... esta sección debe completarse con Cris"). Lo de abajo son los
> límites de seguridad/contenido que SÍ aplican ya (comunes a todo el engine), no una voz inventada.

## Lo que sí está decidido (aplica ya)
- Español neutro LATAM por ahora (ver `config/project.aileverest.yaml` — la versión EN no está wired todavía).
- Prohibido inventar testimonios, cifras, estudios o casos de cliente. Solo lo de `proof-points.yaml` / `offer.md` — y hoy ese archivo está casi vacío a propósito.
- Las tarjetas de ejemplo [BANCA]/[SALUD]/[FINTECH] del Lab NUNCA se citan como casos reales.
- Precios: nunca mencionar una cifra — el sitio los muestra como placeholder sin confirmar.
- Prohibido: "revolucionario", "increíble oportunidad", "garantizado", "método secreto", "sin esfuerzo".
- Sin CTA inline obligatorio (el blog ya muestra botones fijos al Lab y a la Academia en cada post).

## Lo que NO está decidido todavía — no inventar
- Personalidad, estilo de escritura, palabras tabú propias, frases ancla, hook patterns: **TODO**.
- Próximo paso sugerido (del propio scaffold): correr `brand-voice:discover-brand` o
  `brand-voice:generate-guidelines` sobre el material ya existente (landing, Lab, el único post
  publicado) para derivar esta sección con evidencia, en vez de inventarla aquí.

**Mientras esto siga en TODO: no usar este perfil para `draft`/`judge` con un proveedor real** — solo
con `mock`, para validar que el pipeline en sí funciona (`doctor`, `pytest`, `research`). Generar copy
real de marca sin voz validada es exactamente el riesgo que este archivo existe para evitar.
