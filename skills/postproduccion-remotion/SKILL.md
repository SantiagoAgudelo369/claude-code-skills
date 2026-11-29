---
name: postproduccion-remotion
description: "Postproducción de video por código con Remotion: quitar silencios, transcribir y poner subtítulos palabra por palabra, mejorar el audio a -14 LUFS, tapar datos sensibles, zoom automático sobre grabaciones de pantalla al estilo Screen Studio, flechas y círculos a mano, y letras animadas. Dice qué componentes de la comunidad funcionan en render headless y cuáles no."
---

# Postproducción en Remotion

Ocho capacidades probadas en un proyecto de Remotion. Los scripts de `scripts/` van en la carpeta `postpro/` del
proyecto y los componentes de `components/` en `src/postpro/`.

## La regla que ahorra medio día

**Un componente de registro (shadcn) que mide el DOM no sirve en render headless.**

Durante el render, Remotion tiene el árbol desplazado a `y = -999999` y un `AbsoluteFill` con ref mide `0x0`. Todo lo
que llame `getBoundingClientRect` recibe coordenadas negativas gigantes o `NaN`, y el componente sale vacío o corrido,
aunque en el Studio se vea bien.

| componente | qué le pasa |
|---|---|
| `remocn/pixelate-region` | aplica el mosaico con shader a los 9 ms, antes de que el HTML se pinte: el dato sale legible |
| `snapcn/word-captions` | mide su línea base: fotograma vacío incluso con sus valores por defecto |
| `snapcn/karaoke-captions` | igual |

Antes de confiar en un componente de registro: `grep -c "getBoundingClientRect" <archivo>`. Si da más de cero,
renderizar un fotograma suelto y mirarlo antes de seguir. Los que sí funcionan animan por fotograma sin medir:
transiciones, tipografía, filtros de cámara, tinta y garabatos.

## 1. Quitar silencios

```bash
node postpro/silencios.mjs public/video.mp4
```

Umbral adaptativo en dos pasos: `loudnorm` en modo json da el `input_thresh` real del archivo y ese valor entra como
`noise` de `silencedetect`. Un umbral fijo falla apenas cambia el micrófono o la sala. Devuelve los silencios y los
tramos con voz; el corte se aplica sin recodificar con `trimBefore` y `trimAfter` del `<Video>` de `@remotion/media`.
Para cortar por lo que se dice, la herramienta de la comunidad es `auto-editor`.

## 2. Transcribir y subtitular

```bash
python postpro/transcribir.py public/voz.wav --modelo small --idioma es
```

faster-whisper con marcas por palabra, que es lo que necesita el resaltado: sin eso el subtítulo va a destiempo.
Escribe `<nombre>.captions.json` (formato de `@remotion/captions`) y `<nombre>.srt`.

El componente es `components/SubtitulosPalabra.tsx`, propio y determinista. Margen inferior de 340 px en 9:16, que es
lo que tapa la interfaz de Instagram. `components/Subtitulos.tsx` es el ejemplo de uso con `captions.json`.

## 3. Mejorar el audio

```bash
node postpro/audio.mjs entrada.mp4 salida.mp4 --denoise
```

Dos pasadas de `loudnorm` (EBU R128): la primera mide y la segunda corrige. Objetivo -14 LUFS, el nivel al que
normalizan YouTube, Instagram y TikTok; subir más no suena más fuerte allá, solo se come el margen. Medido: un archivo
a -22,5 LUFS quedó en -13,9.

## 4. Tapar datos sensibles

```tsx
import { Censurado, Censura } from "./postpro/Censura";

<Censurado>dato</Censurado>                    // el dato lo pinta React
<Censura regions={[{x, y, width, height}]}>    // el dato viene en un video
```

`<Censurado>` dibuja el bloque sobre el propio texto, en el mismo flujo, sin medir: no puede quedar corrido ni llegar
tarde. **Para datos personales va `solido`.** El desenfoque y el mosaico se revierten con deconvolución; sirven para
estética y no protegen. Documentos de identidad, montos y teléfonos: bloque sólido siempre.

## 5. Zoom automático sobre una grabación de pantalla

```tsx
import { AutoZoom } from "./postpro/AutoZoom";
<AutoZoom clicks={[{ timeInSeconds: 1.0, x: 0.3, y: 0.45 }]}>{grabacion}</AutoZoom>
```

Es el algoritmo de Screen Studio, portado. Las constantes las midió `pavelbely/auto-pan-zoom-algorithm` analizando
fotogramas y las confirmó contra la herramienta original: zoom de 1,5x, entrada de 1,333 s, pausa de 2,0 s, salida de
0,667 s y enfriamiento de 3,2 s.

- **Cadencia:** como máximo un zoom cada 7,2 s. Sin eso la cámara bombea. En la prueba, 30 clics dieron 5 zooms, igual
  que la medición original.
- **Recorte contra el borde:** el centro de cámara se limita a `[w/2, 1-w/2]`, así el clic nunca queda fuera aunque
  caiga en una esquina.
- La cámara no persigue el mouse durante la pausa: eso es lo que hace que no maree.

## 6. Señalar y anotar

De remocn, funcionando en render: `ink-arrow` (flecha a mano con grano de pincel), `scribble-circle` (círculo
garabateado), `ink-underline`, `marker-highlight`, `inline-highlight`. Las coordenadas van en px del lienzo.

## 7. Letras

remocn trae 56 componentes de tipografía. Probados: `typewriter`, `kinetic-center-build`, `staggered-fade-up`,
`rolling-number`, `tracking-in`, `mask-reveal-up`. Para instalar otro: `npx shadcn@latest add @remocn/<nombre> --yes`.

## 8. Calidad visual

`camera-lens` es el que más rinde: una grabación de pantalla deja de verse plana. También están `vhs-filter`,
`halftone-print` y `crt-screen`. Para escalar resolución de verdad hace falta Real-ESRGAN o Anime4K sobre el archivo
final, fuera de Remotion.

## Tropiezos de montaje

Los componentes de registro importan con el alias `@/`. El bundler de Remotion no lo conoce: hay que declararlo en
`remotion.config.ts` además de en `tsconfig.json`, o el render falla con `Module not found`:

```ts
Config.overrideBundlerConfig((config) => {
  const conTailwind = enableTailwind(config);
  return { ...conTailwind, resolve: { ...conTailwind.resolve,
    alias: { ...(conTailwind.resolve?.alias ?? {}), "@": path.join(process.cwd(), "src") } } };
});
```

El ffmpeg que trae Remotion viene reducido y no tiene `lavfi`: para generar material de prueba se usa el ffmpeg del
sistema.
