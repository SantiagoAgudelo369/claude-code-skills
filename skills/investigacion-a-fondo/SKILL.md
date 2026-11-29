---
name: investigacion-a-fondo
description: "Usar cuando haya que investigar algo de verdad: cómo lo hacen otros, qué dice la comunidad, si algo se puede o no, comparar herramientas. Método por capas (lo propio, documentación oficial y tableros de ideas, Reddit y foros, YouTube en cualquier idioma con transcripción, GitHub, prueba empírica) y un inventario de fuentes y APIs públicas que funcionan sin sesión."
---

# Investigación a fondo

Una investigación no se queda en el buscador. Se hace como la haría una persona que necesita la respuesta: lee lo que
ya sabe, la documentación, lo que dice la gente que lo usa en cualquier idioma, el código que otros ya escribieron, y
cuando se puede medir, lo prueba.

## El método, en este orden

1. **Lo propio primero.** Notas, memorias, sesiones anteriores. Si ya está medido, no se vuelve a investigar.
2. **Documentación oficial y tableros de ideas** con `WebSearch` y `WebFetch`. Una solicitud abierta en el tablero de
   ideas de un producto es evidencia de que algo no existe de forma nativa.
3. **Comunidad:** Reddit, foros, Skool, grupos y páginas públicas de Facebook, X.
4. **YouTube en cualquier idioma**, con la transcripción completa (ver abajo).
5. **GitHub:** herramientas que la comunidad ya hizo. Si una sirve, se instala y se anota.
6. **Prueba empírica:** cuando la respuesta se puede medir (un endpoint, un formato, un comportamiento), se prueba
   antes de afirmarla.

Mínimo dos ángulos: cómo se hace y qué se rompe. De 2 a 4 buscadores por ángulo. Verificación escéptica solo de las
afirmaciones que deciden algo. Siempre se entregan las fuentes con enlace.

## Fuentes que funcionan sin sesión

| qué | cómo |
|---|---|
| Reddit | el RSS público (`/r/<sub>/search.rss?q=...&restrict_sr=1&sort=top`, `/comments/<id>.rss`) a una petición cada 8 a 10 s; Arctic Shift (`arctic-shift.photon-reddit.com`) para votos e historial por autor |
| X, perfil | `https://api.fxtwitter.com/<usuario>` (seguidores, bio, fecha de alta) |
| X, un post | `https://api.fxtwitter.com/<usuario>/status/<id>` (texto, fecha, vistas, fotos) |
| X, línea de tiempo | `https://api.fxtwitter.com/2/profile/<usuario>/statuses?with_replies=true`, paginando con `&cursor=` |
| X, fecha de un post | sale del id: `(id >> 22) + 1288834974657` en milisegundos |
| Instagram, texto de un post | `curl -A "facebookexternalhit/1.1" https://www.instagram.com/p/<código>/` y leer `og:description` (texto, fecha, likes, comentarios) |
| GitHub | la API pública de búsqueda, sin token, unas 10 consultas por minuto |
| Estudios científicos | PubMed E-utilities (`esearch` y `efetch` con filtros como `meta-analysis[pt]`), Europe PMC, OpenAlex, Crossref, ClinicalTrials.gov v2 |
| Patentes de EE. UU. | el PDF oficial: `https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/<número>` (Google Patents bloquea la IP tras unas decenas de fichas) |
| Documentos desclasificados | `archive.org/details/cia-readingroom-document-<id>`, The Black Vault, National Security Archive; los escaneos sin texto se leen con OCR |
| Datos abiertos de Colombia | `https://www.datos.gov.co/resource/<id>.json` (Socrata) |
| Esports | `liquipedia.net/<juego>/api.php` con un User-Agent propio |
| Cripto | nodo público de Solana, DexScreener, `POST api.hyperliquid.xyz/info`, `mempool.space/api/address/<dirección>`, el código de DefiLlama (`github.com/DefiLlama/dimension-adapters`) para saber qué billeteras cobran las comisiones de una app |

## YouTube con transcripción

1. Buscar con `yt-dlp "ytsearch8:consulta" --flat-playlist -J`.
2. Subtítulos con `youtube-transcript-api` (también los automáticos, en cualquier idioma).
3. Si no hay subtítulos: bajar el audio con `yt-dlp` y transcribir con faster-whisper en la GPU.
4. Si YouTube marca la IP (`IpBlocked`, 403 al bajar): probar los clientes `tv`, `web_safari`, `android_vr` y `mweb`
   con `--extractor-args "youtube:player_client=..."`.
5. Si pide "confirma que no eres un robot": exportar las cookies de un navegador con sesión de Google a un archivo
   Netscape, correr `yt-dlp --cookies archivo --skip-download --write-auto-subs --sub-format json3` y borrar el
   archivo de cookies al terminar.

En Windows, faster-whisper en GPU necesita las DLL de cuBLAS y cuDNN: se cargan desde las ruedas `nvidia-*` de pip con
`os.add_dll_directory` antes de importar el modelo.

## Cuando hay varios agentes investigando

- El cupo de búsquedas web es compartido. Con cinco frentes en paralelo se agotó a mitad de camino: repartirlas y pedir
  que lean fuentes primarias con `WebFetch` o con las APIs de arriba.
- Cada agente escribe en su propia subcarpeta. Dos agentes en la misma carpeta se pisaron los archivos intermedios.
- OpenAlex agota su cupo diario con varios agentes a la vez; Crossref y Europe PMC lo cubren.

## Lo que no se hace

- Responder "no se puede" con una sola fuente o sin haber mirado el tablero de ideas y la comunidad.
- Pasar verificaciones anti-bots (Cloudflare, "Verify you are human", la de nitter): se busca la API oficial del sitio
  o se lee con el navegador de una persona con sesión.
- Procesar datos que la fuente prohíbe usar con IA: se deja el enlace para que lo lea la persona.
- Dejarle las preguntas de tarea a la persona para quien se investiga. Cada pregunta se responde para todos los casos
  posibles y solo se le deja lo que nadie más sabe, con lo que cambia según su respuesta.
- Leer muchas páginas seguidas de tiendas con verificación de cuenta (Mercado Libre la pidió después de unas 45
  páginas): leer pocas y preferir las tiendas con web propia.
