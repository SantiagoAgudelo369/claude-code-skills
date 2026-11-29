---
name: motion-graphics-claude
description: Motion graphics por código. Claude escribe la animación en un HTML con canvas (toda la pieza vive en una función renderAt(t)), la revisa con una hoja de contactos y la renderiza a MP4 a 60 fps con Playwright y ffmpeg, sin After Effects ni plantillas. Usar SIEMPRE que pidan una animación, motion graphics, un reel animado, un spot, una intro o un logo animado, tipografía cinética, un video de lanzamiento de app o de producto, "algo estilo Apple", "al beat", un showreel, un anuncio animado para Instagram, TikTok o YouTube, o convertir fotos de producto en un reel, aunque no digan "motion graphics". Para ads con metraje real, VSL o subtítulos quemados sobre video, usar remotion.
---

# Motion graphics con Claude

El método sale de la guía gratuita "Motion graphics con Claude" de Alex M (@alexmrz.ai), que él publicó en un
Drive público junto a un video, y la idea de `renderAt(t)` coincide con el repositorio público
[Vincentwei1021/mg-styles-15](https://github.com/Vincentwei1021/mg-styles-15). La plantilla, los ejemplos y los
scripts de esta carpeta se escribieron aparte y se probaron en local.

La idea central: Claude no genera un video con una IA de video. Escribe la animación como código y
la fotografía fotograma a fotograma. Toda la pieza es una función `renderAt(t)`: le das un segundo
(por ejemplo 7.25) y dibuja exactamente ese instante. Por eso el resultado es nítido, se puede pedir
"enséñame el 7.25" y corregirlo, y el render sale a 60 fps perfectos sin importar la máquina.

## Herramientas

En los comandos de abajo, `SK` es la carpeta de esta skill (`%USERPROFILE%\.claude\skills\motion-graphics-claude`
en Windows, `~/.claude/skills/motion-graphics-claude` en Mac) y `PY` es el intérprete con Playwright y
Pillow. Para prepararlo:
`pip install playwright pillow`, `playwright install chromium` y ffmpeg en el PATH. Pasa siempre la
pieza con **ruta absoluta**: así el comando funciona desde cualquier carpeta.

| pieza | qué hace |
|---|---|
| `assets/template.html` | plantilla con la configuración, las funciones de apoyo, una escena de ejemplo y un reproductor con barra de tiempo (espacio, flechas fotograma a fotograma, Shift + flechas por segundo) |
| `assets/ejemplos/apple-lanzamiento-16x9.html` | lanzamiento de app estilo Apple, 12 s: ícono, maqueta de teléfono con interfaz, toque y confirmación, titular con máscara, botón final |
| `assets/ejemplos/beat-producto-9x16.html` | spot de producto al beat para Reels, 15 s: barrido de luz, anotaciones, anticipación, 12 cortes a 180 BPM, caída con aplastamiento y polvo, hueco para logo |
| `scripts/nueva_escena.py` | copia la plantilla (o un ejemplo) a la carpeta del proyecto con formato, duración y título |
| `scripts/contact_sheet.py` | fotografía 12 a 16 instantes en una sola imagen para revisar antes del render; `--cuadro 13.3` saca un fotograma a tamaño real; `--bucle` pone lado a lado los primeros y últimos fotogramas |
| `scripts/render.py` | render en paralelo por pestañas a fotogramas PNG y luego MP4 H.264; retoma donde quedó si se corta; `--audio` monta música; `--limpiar` borra los fotogramas al final |
| `scripts/preparar_logo.py` | convierte un logo de fondo liso (negro sobre blanco, o al revés con `--invertir`) en PNG con transparencia, opcionalmente de un color |

Medido en un portátil con i5-11400H: 10 s a 1080p y 60 fps (600 fotogramas) en 83 s de dibujo con
6 pestañas; 15 s en 9:16 en 2 minutos. Con una sola pestaña eran 228 s para 10 s. Los fotogramas PNG
pesan 1,3 a 1,9 GB por cada 10 s; el MP4, de 2,6 a 7 MB.

## El método en 6 pasos

**1. Entender el pedido.** Lo que cambia el guion de tiempos es: formato (16:9, 9:16, 1:1, 4:5),
duración, estilo, objetivo (Reels, presentación, hero de web, ficha de producto), textos e idioma,
nombre en pantalla, si sale precio y qué archivos propios hay (fotos, video, logo). Si falta algo de
eso, pregunta con la herramienta `AskUserQuestion` (opciones con botones), como máximo tres preguntas
y solo las que cambian los tiempos. Si la persona dice "decide tú" o "a tope", o si no tienes esa
herramienta, decide con criterio y di qué decidiste.

(fondo `#0A0E13`, ámbar `#F59E0B`, cian `#06B6D4`, Inter y JetBrains Mono, lema "born to convert.") y
manual de marca: la marca manda sobre la receta de estilo cuando chocan (por ejemplo, una marca "sin
degradados" anula el degradado de la receta Apple; se usan brillos muy suaves o nada).

**2. Escribir el guion de tiempos antes del código.** Una tabla de actos con segundos exactos.
Estructuras base (gancho, explicación, pico, conversión, cierre en bucle):

| duración | gancho | explicación | pico | conversión | cierre |
|---|---|---|---|---|---|
| 10 s | 0 a 2 | 2 a 5 | 5 a 7.5 | 7.5 a 9.5 | 9.5 a 10 |
| 15 s | 0 a 2.5 | 2.5 a 7 | 7 a 11.5 | 11.5 a 14 | 14 a 15 |
| 20 s | 0 a 3 | 3 a 9.5 | 9.5 a 15 | 15 a 19 | 19 a 20 |
| 30 s | 0 a 3 | 3 a 14 | 14 a 23 | 23 a 28.5 | 28.5 a 30 |

Muéstrala al empezar: sirve para pedir cambios precisos y para montar la música.

**3. Construir la escena.**
```
PY SK/scripts/nueva_escena.py D:/motion-graphics/<proyecto>/<pieza>.html --formato 9:16 --duracion 15
PY SK/scripts/nueva_escena.py D:/motion-graphics/<proyecto>/<pieza>.html --desde ejemplos/beat-producto-9x16.html
```
Edita la configuración `MG` y el bloque entre `ESCENA INICIO` y `ESCENA FIN`; el título de la página
ya lo pone el script con el nombre del archivo. Las imágenes propias van en una carpeta `assets/`
junto al HTML, se declaran en `MG.assets` y se usan como `MG.img.nombre` con `drawCover` o `drawImage`.
Un logo negro sobre blanco no sirve tal cual: pásalo por `preparar_logo.py` y, si necesitas varias
versiones de color, usa `tint(MG.img.logo, '#fff')` dentro de la escena. Para meter un clip de video,
saca sus fotogramas con ffmpeg a una carpeta y dibújalos como secuencia de imágenes según `t`.

Fuentes: van en `MG.fonts` (enlace de Google Fonts) y cada variante usada en `MG.fontFaces`. Si una
no carga, el render se detiene con un error para no salir con la letra del sistema. Las fuentes del
sistema (Arial, Segoe UI) se usan directo y no van en `fontFaces`.

**4. Revisar con la hoja de contactos antes de renderizar.**
```
PY SK/scripts/contact_sheet.py <ruta absoluta>.html                    # 12 instantes repartidos
PY SK/scripts/contact_sheet.py <ruta absoluta>.html --tiempos 0.6,2.4,7.3,12.3
PY SK/scripts/contact_sheet.py <ruta absoluta>.html --cuadro 13.3      # tamaño real, para textos pequeños
PY SK/scripts/contact_sheet.py <ruta absoluta>.html --bucle            # primeros y últimos fotogramas
```
Mira la imagen con la herramienta de leer archivos y busca: textos que se salen, solapes, algo que
debía irse y sigue ahí, transiciones rotas, el orden de los actos. La hoja por defecto reparte los
instantes y nunca muestra el primer ni el último fotograma; para el bucle usa `--bucle` (el último
fotograma es `(total - 1) / fps`, un poco antes de `duration`). En 9:16 la hoja marca en rojo las zonas
de la interfaz de Reels y TikTok (220 px arriba, 380 abajo): ahí no va texto. Corrige y repite hasta que
salga limpia. En las pruebas de esta skill, la primera hoja del ejemplo vertical encontró cuatro errores
que el render habría escondido hasta el final, y la prueba con un agente necesitó cuatro vueltas.

**5. Renderizar.**
```
PY SK/scripts/render.py <ruta absoluta>.html                   # MP4 junto al HTML
PY SK/scripts/render.py <ruta absoluta>.html --audio musica.mp3
PY SK/scripts/render.py <ruta absoluta>.html --rehacer         # después de cambiar la escena
PY SK/scripts/render.py <ruta absoluta>.html --limpiar         # borra los fotogramas al terminar
```
Si se corta, el mismo comando sigue desde el último fotograma guardado.

**6. Entregar e iterar por segundos.** Entrega el MP4, el HTML (que es el reproductor para revisar
fotograma a fotograma) y la tabla de actos. Los cambios se piden por tramo: "en el 7.5 el flash es
demasiado fuerte, bájalo a la mitad", "del 4.6 al 5.2 que vaya más lento", "pásala a 9:16 con los
mismos tiempos". Cada cambio toca solo su tramo. Cuando el MP4 quede aprobado, borra la carpeta
`<pieza>_frames`.

## Reglas para escribir `renderAt(t)`

- **El dibujo depende solo de `t`.** Nada de estado entre fotogramas, `Math.random`, `Date` ni
  temporizadores. Así cualquier fotograma se puede dibujar suelto y el render reparte el trabajo entre
  pestañas sin que nada salte.
- **Aleatorio con semilla:** `const r = rng(77)` al inicio del bloque. En sistemas de partículas pide
  todos los aleatorios de cada partícula aunque ya haya muerto; si te saltas uno, la secuencia se corre
  y las demás partículas brincan de lugar.
- **Progreso con `seg(t, a, b)` y curva con `E`:** `E.outExpo(seg(t, .4, 1.2))` es una entrada premium
  entre 0.4 s y 1.2 s. `pulse` sube y baja dentro de un tramo. Si un movimiento rápido se vuelve
  invisible en la hoja (todo el viaje cae en pocos fotogramas), alarga el tramo o usa una curva más
  pareja.
- **Opacidad de grupo:** para apagar un bloque entero, `ctx.save(); ctx.globalAlpha = 1 - E.inCubic(seg(t, 6.8, 7.1));`
  y dibuja adentro. Las funciones de apoyo multiplican esa opacidad. Una función propia también la
  multiplica (`ctx.globalAlpha *= p`): asignarla con `=` borra la del grupo.
- **Lo que escala, escala junto:** un botón que crece con `outBack` se dibuja con su texto dentro del
  mismo `withT`, si no el texto se queda quieto.
- **Cada elemento entra y sale**, también los brillos y fondos animados. Si es para Reels, el último
  fotograma coincide con el primero para que el video se repita sin salto.
- **Textura:** grano suave (`grain(t, .04)`) y degradados, salvo que la marca los prohíba.
- **Marcas ajenas:** no dibujes logotipos oficiales de otras marcas ni personajes con derechos. Deja un
  hueco limpio para el logo y pon el logo real con su archivo.

Funciones de apoyo de la plantilla: `fill`, `bgLinear`, `glow`, `reveal` (desenfoque y subida),
`maskUp` (sale de detrás de una máscara), `staggerText` (letra por letra), `rrect`, `drawCover`
(imagen tipo cover con zoom para Ken Burns), `tint` (tiñe una imagen con transparencia), `callout`
(punto, línea y etiqueta), `wipe` (losa diagonal), `flash`, `withT` (posición, escala x/y para aplastar
y estirar, rotación), `phone` (maqueta de teléfono), `timecode`, `grain`, `rng`, `hash01`, más
`E.outExpo`, `E.inOutExpo`, `E.outBack`, `E.outElastic`, `E.spring` y las cúbicas.

## Dónde guardar

Cada proyecto en su propia carpeta, en un disco con espacio: los fotogramas PNG pesan más de 1 GB por cada 10 s.

## Referencias

- `references/recetas.md`: las cuatro recetas de estilo, vocabulario para pedir movimiento, curvas,
  formatos, la plantilla de brief, frases para iterar y la lista de revisión antes de publicar. Léela
  cuando elijas el estilo o cuando la persona use términos de animación.
- Los dos ejemplos de `assets/ejemplos/` son código completo y probado: cópialos cuando el estilo
  pedido se parezca.
