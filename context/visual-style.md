# Estilo visual de CreaNovas para el blog (APROBADO por el fundador el 2026-12-16; ajustar tras ver las primeras imágenes generadas)

Fuente: paleta, tipografía y logo extraídos del repo de la landing (`jcris21/CreanovasLP`, `CreaNova Landing.dc.html` y `favicon.svg`).
Lo que NO viene de la landing y es una propuesta mía: el estilo de ilustración (sección "Ilustración").

## Paleta (hex reales de la landing)
- Fondo noche: #150F2E (principal), #211A42, #2B2153
- Violeta de marca: #3C3168, #8579B0, #B4A9DE (lavanda), #F5F1FF (fondo claro)
- Acento cálido: #FFC857 (amarillo) — úsalo en 1 elemento focal por imagen
- Acento frío: #5EEAD4 (turquesa), #0F766E (turquesa oscuro)
- Evitar: rojos saturados, negro puro, degradados arcoíris, colores fuera de esta paleta

## Tipografía y logo
- Títulos de la landing: Baloo 2 (redondeada). Texto: Inter. Detalles manuscritos: Caveat.
- Logo: arco en "C" amarillo sobre fondo noche con una chispa turquesa. No reproducir el logo dentro de ilustraciones generadas.

## Ilustración (propuesta)
- Ilustración vectorial plana, formas redondeadas, bordes suaves, sombras mínimas, textura de papel opcional muy sutil.
- Personas: estilizadas y sin rasgos faciales detallados (caras simples o de espaldas/perfil). Nunca fotorrealistas.
- Composición limpia: un elemento focal, mucho espacio negativo, fondo en la paleta (noche o lavanda claro).
- Tono: curioso, cálido, familiar. Ni "corporativo frío" ni infantil caricaturesco: los destinatarios son madres y padres de adolescentes de 10 a 17 años.
- Diversidad natural de tonos de piel y edades; sin estereotipos de género en profesiones.

## Reglas duras
- Sin texto, números ni logotipos dentro de la imagen (los modelos fallan con el español; el texto va en HTML).
- Sin menores reales identificables: ni fotos, ni "recreaciones" de personas concretas, ni nombres.
- Nunca generar con IA una imagen que "represente" un caso real (por ejemplo TechSparks): para casos reales solo material real, aprobado por la familia.
- Sin marcas de terceros ni pantallas con interfaces reconocibles.
- Sin armas, alcohol, dinero en efectivo como foco, ni situaciones de riesgo.

## Especificaciones técnicas
- Medidas estándar (fuente: `images.presets` en config/project.yaml; se aplican con `python -m seoagent images-process`):
  - portada: 1200x630 (1.91:1), mostrada a 640 px máx., hasta 150 KB. Es también el og:image.
  - interior: 780x520 (3:2), mostrada a 520 px máx., hasta 80 KB.
  - vertical: 600x800 (3:4), mostrada a 300 px máx., hasta 80 KB. Solo para fotos reales.
- Al generar en Nano Banana pide el ratio del preset (o 16:9 y se recorta con `--zoom/--focus`). WebP, sin metadatos, con width/height en el HTML.
- Nombre de archivo: minúsculas, guiones, `<slug>-<tema>.webp`.
- Texto alternativo: español, descriptivo, máximo 125 caracteres, sin relleno de palabras clave.
