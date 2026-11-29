# Recetas, vocabulario y revisión

Contenido tomado de la guía "Motion graphics con Claude" de Alex M (@alexmrz.ai) y adaptado a las
funciones de la plantilla.

## Plantilla de brief

```
Crea una animación de motion graphics para [producto / marca / idea].
Formato: [16:9 | 9:16 | 1:1 | 4:5]. Duración: [10 | 15 | 20 | 30] s.
Estilo: [limpio estilo Apple | agresivo al beat | editorial | showreel | ecommerce].
Objetivo: [presentación | Reels | hero de la web | ficha de producto].
Textos en [idioma]. Nombre en pantalla: [nombre]. Precio: [sí / no].
Archivos: [fotos, video, logo].
Hazla muy detallada y dame una tabla de actos con timestamps.
```
La frase que más ahorra iteraciones en un pedido es "pregúntame lo que necesites": la respuesta son
como mucho tres preguntas, justo las que cambian el guion de tiempos.

## Cuatro recetas de estilo

**Apple, limpio y premium**
- Fondo oscuro o blanco roto con degradado de luz y grano suave.
- Texto que entra con desenfoque de unos 20 px a 0 en medio segundo (`reveal` con `E.outExpo`).
- Tracking negativo en titulares, una idea por pantalla, un cambio cada 1 a 1.5 s.
- Maquetas de dispositivo que suben y se asientan (`phone` con `E.outExpo`).

**Energía, al beat**
- Arranque limpio y explosión con flash, onda y fragmentos.
- Cortes de 1/3 s (unos 180 BPM) o de 0.5 s (120 BPM): `Math.floor((t - inicio) * 3)` da el número de corte.
- Palabra gigante condensada detrás del producto, alternando relleno y contorno (Anton).
- Golpes de escala al inicio de cada corte, semitono, cintas diagonales de texto.

**Showreel, demostración de oficio**
- Escenas de 1.5 a 2.5 s, cada una enseña una técnica.
- Cada escena termina tapando la pantalla con el color de la siguiente (`wipe`).
- Código de tiempo real en una esquina (`timecode`).

**Ecommerce, estilo Shopify**
- Producto recortado flotando con sombra de contacto.
- Detalles en tarjeta con zoom lento (`drawCover` con `zoom` animado) y anillo que se dibuja.
- Prueba social en formato Stories y botón "Añadir al carrito" que se pulsa.

## Estructura base de 15 segundos

| tiempo | acto | qué debe pasar |
|---|---|---|
| 0 a 2.5 s | gancho | un solo elemento con un revelado limpio; nada compite por la atención |
| 2.5 a 7 s | explicación | el producto o la idea: detalles, anotaciones, demo de uso |
| 7 a 11.5 s | pico | máxima energía o prueba social: cortes al beat, variantes, modelo |
| 11.5 a 14 s | conversión | titular final, ficha de producto, llamada a la acción |
| 14 a 15 s | cierre en bucle | termina igual que empieza para que el Reel se repita sin salto |

Para 10 s los mismos actos caben así: gancho 0 a 2, explicación 2 a 5, pico 5 a 7.5, conversión 7.5
a 9.5, cierre 9.5 a 10. Para 20 s: 0 a 3, 3 a 9.5, 9.5 a 15, 15 a 19, 19 a 20. Para 30 s: 0 a 3, 3 a
14, 14 a 23, 23 a 28.5, 28.5 a 30.

## Vocabulario para pedir movimiento

| término | qué es | cómo lo pide la gente | en la plantilla |
|---|---|---|---|
| easing | curva de aceleración | "más premium", "más suave", "con rebote" | `E.*` |
| spring | se pasa del sitio y vuelve | "que rebote como un muelle" | `E.spring`, `E.outBack` |
| squash & stretch | aplasta al aterrizar, estira al moverse rápido | "que se aplaste al caer" | `withT` con `sx`, `sy` distintos |
| anticipación | gesto contrario antes del movimiento | "que encoja antes de explotar" | escala 0.9 y vibración 0.3 s antes |
| stagger | mismo movimiento con retraso escalonado | "que las letras entren una a una" | `staggerText`, `i * 0.25` |
| máscara / reveal | el texto aparece por un recorte | "que el titular suba desde una máscara" | `maskUp` |
| blur-in | de desenfocado a nítido | "entradas con desenfoque estilo keynote" | `reveal` |
| wipe | una forma barre y deja la escena siguiente | "transición con una losa diagonal" | `wipe` |
| Ken Burns | zoom y desplazamiento lento sobre foto | "zoom lento hacia el bordado" | `drawCover` con `zoom` |
| exploded view | las capas del objeto se separan | "vista explotada con anotaciones" | capas con `withT` y `callout` |
| callout | punto, línea y etiqueta | "señala tres características" | `callout` |
| hard cut al beat | cambio seco con el tempo | "12 cortes a 180 BPM" | número de corte con `Math.floor` |
| loop limpio | el final coincide con el principio | "que haga bucle sin salto" | fundido al fondo inicial |

Curvas en una línea: `outExpo` rápida al principio y se posa con elegancia (entradas premium);
`inOutExpo` dramática (transiciones y wipes); `outBack` y `spring` con rebote (iconos, botones,
etiquetas).

## Formatos y zonas seguras

| formato | píxeles | para qué |
|---|---|---|
| 16:9 | 1920 x 1080 | YouTube, presentaciones, hero de la web |
| 9:16 | 1080 x 1920 | Reels, TikTok, Stories, Shorts |
| 1:1 | 1080 x 1080 | ficha de producto, feed |
| 4:5 | 1080 x 1350 | feed de Instagram con más presencia |

En 9:16 deja libres unos 220 px arriba y 380 px abajo: ahí va la interfaz de la red social. Todo sale a
60 fps. Para redes, 15 s es el punto dulce; para presentaciones o hero de web, 20 s; un loop de 10 s
sirve de fondo en vivo. La animación sale sin audio: la música se monta con `render.py --audio` o en
un editor, usando la tabla de actos para clavar los cortes.

## Frases para iterar

| pedido | por qué funciona |
|---|---|
| "En el 7.5 el flash es demasiado fuerte, bájalo a la mitad." | tiempo exacto y cuánto |
| "Del 4.6 al 5.2 la vista explotada que vaya más lenta." | toca un solo tramo |
| "Enséñame la hoja de contactos antes de renderizar." | se valida sin esperar el render |
| "Enséñame el fotograma del 13.3 a tamaño real." | textos pequeños e interfaz |
| "Cambia los textos al español y el nombre a X." | cambio global sin tocar el movimiento |
| "Pásala a 9:16 manteniendo los timestamps." | reutiliza el guion en otro formato |
| "Haz los cortes del 7.5 al 11.5 a 120 BPM." | la sincroniza con la música |

## Revisión antes de publicar

- Ningún texto se sale del encuadre ni queda debajo de la interfaz de la red.
- Cada transición tiene un motivo visual: lo que sale se convierte en lo que entra.
- Hay textura: grano suave y degradados.
- Si es para Reels, el último fotograma coincide con el primero.
- La tabla de actos coincide con lo que se ve en el reproductor.
- La música está montada con los cortes en los tiempos de la tabla.

## Trucos que se notan

- Anticipación antes de cada golpe: el objeto encoge o vibra 0.3 s antes de una explosión.
- Física en el remate: una caída con aplastamiento y polvo vende peso y calidad.
- Una palabra gigante detrás del producto da escala y energía sin tapar nada.
- Contadores reales ("Detalle 1 de 3", "04 / 12") ayudan a seguir la secuencia.
- Terminar en bucle: un Reel que se repite sin salto retiene más.

## Límites

- El 3D es simulado (perspectiva, capas y sombras). Para 3D real con modelos se combina con otras
  herramientas.
- Con muchas fotos incrustadas el HTML pesa varios MB. El MP4 final de 15 s ronda 3 a 35 MB según el
  detalle.
