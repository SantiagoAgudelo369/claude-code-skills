---
name: doblaje-local
description: "Doblar al español un video con la voz clonada de quien habla, o narrar un guion con una voz natural en español, todo en el PC, gratis y sin API. Usar cuando pidan 'dóblame este video', 'que se escuche su voz en español', 'pásalo a español', o una locución para un video que no suene robótica. Trae el pipeline completo (separar voz y música, transcribir, guion con isocronía, OmniVoice, elegir tomas por medición, mezclar) con tiempos medidos en una GPU de 4 GB."
---

# Doblaje y narración local en español

Dos usos con las mismas piezas:

1. **Doblar** un video (Instagram, TikTok, YouTube o un archivo) con la voz clonada del que habla.
2. **Narrar** un guion propio con una voz humana y natural, para tutoriales, anuncios o videos explicativos.

Todo corre local con modelos abiertos. Nada de servicios de pago por minuto.

## Doblaje: el oficio

Se llama doblaje de voz encima con **isocronía**: cada frase en español dura lo mismo que la original y arranca en
el mismo segundo, así el video se ve natural sin acelerar la voz después. OmniVoice resuelve eso de raíz porque
acepta `duration`: genera la frase con el largo exacto del hueco. La sincronía de labios solo hace falta cuando el
plano muestra la boca de cerca.

| paso | comando | qué hace |
|---|---|---|
| 1 bajar | `yt-dlp -o "original.%(ext)s" --write-info-json <url>` | un reel público de Instagram baja sin cookies |
| 2 separar | `audio-separator` con `model_bs_roformer_ep_317_sdr_12.9755.ckpt` | `vocals.wav` y `instrumental.wav`; 24 s tardan 1,5 min en GPU |
| 3 transcribir | `python scripts/transcribir.py <carpeta> en` | `transcripcion.json` con marca de tiempo por palabra (faster-whisper large-v3) |
| 4 guion | lo escribe Claude en `<carpeta>/guion.json` | bloques de 3,5 a 5 s con inicio, fin, original y español, más un tramo de referencia de 8 s con su texto exacto |
| 5 generar | `DTYPE=fp16 python scripts/doblar.py <carpeta> 3` | 3 tomas por bloque con la duración del hueco; retoma si se corta |
| 6 elegir | `python scripts/evaluar_doblaje.py <carpeta>` | mide cada toma y escribe `elegidas.json` |
| 7 mezclar | `python scripts/mezclar.py <carpeta>` | pone cada toma donde arrancaba la frase, iguala volumen por tramo, suma la música y pega al video sin recodificar la imagen: `doblado_es.mp4` |

Separación en una línea:

```
python -c "from audio_separator.separator import Separator; s=Separator(output_dir='.', output_format='WAV'); s.load_model('model_bs_roformer_ep_317_sdr_12.9755.ckpt'); s.separate('original.mp4', {'Vocals':'vocals','Instrumental':'instrumental'})"
```

`guion.json`:

```json
{
  "referencia": {"inicio": 3.2, "fin": 11.2, "texto": "texto exacto de esos 8 segundos"},
  "bloques": [
    {"inicio": 0.0, "fin": 4.1, "en": "original", "es": "traducción que cabe en 4,1 s"}
  ]
}
```

### Cómo se escribe el guion (lo que más pesa en que suene bien)

1. Agrupar las frases en bloques de 3,5 a 5 s, cortando donde termina una idea. Con bloques largos el modelo pone
   pausas y entonación naturales; frases sueltas de 1 s suenan a máquina.
2. Contar sílabas. Un orador rápido en inglés va a 5 o 6,5 sílabas por segundo y el español natural aguanta hasta
   unas 6,5. Si el bloque en español pasa de eso, se acorta la frase conservando el sentido y las figuras.
3. Registro latino neutro, tuteo.
4. La referencia del hablante: 8 s seguidos de su voz sola (de `vocals.wav`) con su texto exacto. Si la referencia
   tiene música, el clon copia la música.

### Cómo se elige la toma

`evaluar_doblaje.py` mide tres cosas por toma:

- **Naturalidad** con UTMOS (1 a 5; una persona grabada da 3,5 a 4,3).
- **Parecido** con la voz original con CAM++ (0 a 1; la misma persona grabada dos veces suele dar más de 0,7).
- **Palabras bien dichas**: Whisper transcribe la toma y se compara con el guion.

Gana primero la que dice todas las palabras y después el mejor puntaje. Con un umbral de 0,85 se colaba una toma
que repetía una sílaba.

## Narración con voz natural

Las voces de texto a voz gratuitas (edge-tts, por ejemplo) puntúan alto en naturalidad pero tienen el tono plano, y
eso es lo que la gente oye como robótico. Lo que funcionó: clonar con OmniVoice a una hablante real de un corpus
abierto.

| voz | naturalidad (UTMOS) | variación de tono | palabras bien dichas |
|---|---|---|---|
| edge-tts es-CO-SalomeNeural | 3,78 / 3,84 | 1,9 / 1,4 | 100 % |
| Chatterbox con referencia humana | 2,90 a 3,79 | | 81 a 100 % |
| **OmniVoice con referencia humana** | 3,76 / 3,72 | **2,5 / 5,1** | 100 / 94 % |

1. `python scripts/escoger_referencia.py <corpus> <salida>`: entre las hablantes de OpenSLR SLR72 (mujeres
   colombianas, CC BY-SA 4.0) escoge la más natural y arma una referencia de unos 11 s con su texto.
2. `python scripts/narrar.py guion.json referencia.wav referencia.txt tomas/ 2`: dos tomas por párrafo.
3. `python scripts/elegir_tomas.py guion.json tomas/ listo/`: la toma con más palabras bien dichas y, si empatan, la
   más natural; recorta bordes, normaliza a -16 LUFS y deja el tiempo de cada palabra para subtítulos.

Clonar una voz de edge-tts no sirve: sale casi igual de plana.

## Medido en una GTX 1650 de 4 GB

- OmniVoice en fp32 ocupa unos 4,7 GB: en 4 GB se desborda a la RAM y cada toma tarda 5 minutos.
- En el procesador (i5-11400H), fp32 y 32 pasos: 163 s por toma de 4,7 s.
- En la GPU con **fp16 y 12 pasos: 2,04 GB de VRAM y 26 a 30 s por toma**, sin silencios ni NaN.
- 12 pasos rinden igual que 32 (la diferencia de error no es significativa, p=0,33); con 8 empeora (p=0,009).
  Fuente: github.com/badrabbitt/omnivoice-fastpath.
- La salida trae 0,1 s de silencio a cada lado; `mezclar.py` lo recorta midiendo dónde arranca la voz.
- Un reel de 24 s quedó con parecido de 0,78 a 0,90, naturalidad de 3,0 a 3,3 (el audio original separado dio
  2,93), Whisper detectó español con 98,9 % y volumen de -14,2 LUFS contra -14,1 del original. Unos 25 minutos en
  total, la mayor parte instalando el separador la primera vez.

## Dependencias

- `omnivoice` (k2-fsa/OmniVoice), `faster-whisper`, `audio-separator`, `librosa`, `soundfile`, `torch`,
  `torchaudio`, `yt-dlp` y ffmpeg en el PATH.
- Para CAM++: clonar github.com/Plachtaa/seed-vc y apuntar `SEED_VC_DIR` a esa carpeta.
- En Windows, faster-whisper en GPU necesita las DLL de cuBLAS y cuDNN: `transcribir.py` las busca en las ruedas
  `nvidia-*` instaladas por pip.

## Tropiezos ya pagados

- Matar procesos filtrando solo por línea de comandos (`*doblar.py*`) se lleva también la consola que los lanzó.
  Filtrar por nombre de proceso (`python.exe`) y después por línea de comandos.
- Los venv creados con uv no traen pip: listar paquetes con `uv pip list --python <venv>/Scripts/python.exe`.

## Siguiente nivel

- Plano cerrado con la boca visible: sincronía de labios con LatentSync o MuseTalk (piden más de 4 GB) o Wav2Lip
  (cabe, pero la boca sale borrosa).
- Texto en pantalla en otro idioma: taparlo y reescribirlo con Remotion.
- Varios hablantes: separar por hablante con pyannote y una referencia por persona.
- Pipelines completos de la comunidad que hacen lo mismo: pyVideoTrans, OmniVoice Studio, dub-studio, SmartSub,
  YouDub. El problema que todos reconocen es el largo de la traducción; `duration` lo resuelve.
