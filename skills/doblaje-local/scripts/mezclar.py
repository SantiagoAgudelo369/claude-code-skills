# -*- coding: utf-8 -*-
"""Arma el audio doblado y lo pega al video.

    python mezclar.py carpeta

Pone cada toma elegida (carpeta\\elegidas.json) en el segundo exacto donde arrancaba la frase en
inglés, le iguala el volumen al de la voz original en ese mismo tramo, la suma a la música sola
(carpeta\\instrumental.wav) y la une al video original sin recodificar la imagen.
Sale: carpeta\\doblado.wav y carpeta\\doblado_es.mp4.
"""
import json
import subprocess
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

carpeta = Path(sys.argv[1])
guion = json.loads((carpeta / "guion.json").read_text(encoding="utf-8"))
elegidas = json.loads((carpeta / "elegidas.json").read_text(encoding="utf-8"))

musica, sr = sf.read(str(carpeta / "instrumental.wav"), always_2d=True)
voz_orig = sf.read(str(carpeta / "vocals.wav"), always_2d=True)[0].mean(axis=1)
pista = np.zeros(len(musica))


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-9)


def arranque(x):
    """Primer instante con voz (el modelo deja ~0,1 s de silencio al inicio de cada toma)."""
    env = np.convolve(np.abs(x), np.ones(int(0.01 * sr)) / int(0.01 * sr), mode="same")
    sobre = np.nonzero(env > 0.05 * env.max())[0]
    return int(sobre[0]) if len(sobre) else 0


for i, b in enumerate(guion["bloques"], 1):
    toma = librosa.load(str(carpeta / "tomas" / elegidas["b%02d" % i]), sr=sr)[0]
    toma = toma[max(0, arranque(toma) - int(0.03 * sr)):]  # la voz arranca donde arrancaba la frase en inglés
    a = int(b["inicio"] * sr)
    tramo = voz_orig[a:a + len(toma)]
    toma = toma * (rms(tramo) / rms(toma))
    fin = min(len(pista), a + len(toma))
    pista[a:fin] += toma[:fin - a]

mezcla = musica + pista[:, None]
pico = np.abs(mezcla).max()
if pico > 0.98:
    mezcla *= 0.98 / pico
sf.write(str(carpeta / "doblado.wav"), mezcla, sr)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(carpeta / "original.mp4"), "-i", str(carpeta / "doblado.wav"),
                "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                str(carpeta / "doblado_es.mp4")], check=True)
print("listo:", carpeta / "doblado_es.mp4")
