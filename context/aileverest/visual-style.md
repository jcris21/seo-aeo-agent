# Estilo visual de AI Leverest para el blog (fuente: `static/css/style.css` del propio repo
# `jcris21/LeverestBlog`, leído directamente el 2026-12-18 — a diferencia de lo que dice
# `brands/aileverest/brand_voice_guide.md` ["Source gap total... sin paleta documentada"], el blog
# SÍ tiene tokens de diseño reales ya, solo que no estaban todavía reflejados en ese scaffold.)

## Paleta (hex reales, tomados de `:root` en el CSS del blog)
El CSS del blog describe su propia paleta como "puente entre las dos propiedades hermanas":
- Banda oscura (header/footer/hero) — de www.aileverest.online: `#08090A`, `#0B0D0F`, `#14181C`, `#1C2228`; borde `#293038`; texto `#F7F9FA` sobre gris `#A7B0B8`.
- Cuerpo cálido tipo papel — de lab.aileverest.online: fondo `#FFF6E6`, `#F7EBD0`; tarjeta `#FEF7E5`; línea `#E6D9BC`; tinta `#1A1A1A`, `#4A4845`; texto apagado `#6B675F`.
- Acentos compartidos (idénticos en ambas propiedades): verde lima `#CDF13B` / `#B8FF3D` (tinta sobre lima `#2B3300`), y un azul de foco (visto también en el inline-styling de `lab.aileverest.online`: `#5B8CFF`).
- Evitar: paletas nuevas que no deriven de estos tokens; esta marca YA tiene un sistema, a diferencia de CreaNovas donde el estilo de ilustración era una propuesta nueva.

## Tipografía (de `lab.aileverest.online`, confirmada en el código fuente de `src/dc/Main.tsx`)
- Títulos: 'Fraunces' (serif con peso variable). Texto: 'JetBrains Mono' para detalles/microcopy, 'Newsreader'/Georgia para cuerpo largo.
- No se ha confirmado la fuente exacta que usa el BLOG en sí (`static/css/style.css` no se inspeccionó a nivel de `font-family`); no asumir que es idéntica sin verificar.

## Límites
- Ancho de contenido del blog: contenedor a `--max-w: 720px`; las imágenes del cuerpo son `max-width:100%` dentro de ese contenedor (sin convención de `cover.*`/page-bundle ni clase `.portrait` todavía — ver `docs/publishing-aileverest.md`).
- Sin texto, logotipos ni personas reales en imágenes generadas (regla común a todo el engine).
- No reproducir el logo/wordmark "aileverest" (punto lima entre "labs"/"aileverest" visto en el Lab) dentro de ilustraciones generadas.
