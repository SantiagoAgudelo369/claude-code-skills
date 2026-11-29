# -*- coding: utf-8 -*-
"""Escoge la mejor toma de cada párrafo narrado y deja el audio listo para el video, con el tiempo de cada palabra
(sirve para subtítulos palabra por palabra).

    python elegir_tomas.py <guion.json> <carpeta_tomas> <carpeta_salida>

Gana la toma con más palabras bien dichas (Whisper contra el guion); entre las que empatan, la más natural (UTMOS).
Recorta los silencios de los bordes y normaliza el volumen a -16 LUFS con ffmpeg (debe estar en el PATH).
Sale por párrafo: <id>.wav (48 kHz estéreo), <id>.mp3 y <id>.json con [inicio, fin, palabra] del guion.
"""
import difflib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
import torch
from faster_whisper import WhisperModel

guion = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
TOMAS, OUT = Path(sys.argv[2]), Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
utmos = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
asr = WhisperModel("medium", device="cpu", compute_type="int8")


def normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", " ", t).split()


def acierto(ref, hip):
    """1 menos la tasa de error por palabra."""
    r, h = normal(ref), normal(hip)
    d = np.arange(len(h) + 1)
    for i, a in enumerate(r, 1):
        prev, d[0] = d.copy(), i
        for j, b in enumerate(h, 1):
            d[j] = min(prev[j] + 1, d[j - 1] + 1, prev[j - 1] + (a != b))
    return max(0.0, 1 - d[len(h)] / max(1, len(r)))


def oir(wav):
    segs, _ = asr.transcribe(wav, language="es", word_timestamps=True, beam_size=5)
    palabras = [(w.start, w.end, w.word.strip()) for s in segs for w in s.words]
    return palabras, " ".join(p[2] for p in palabras)


def tiempos(texto, palabras, recorte):
    """Tiempo de cada palabra del guion, alineando con lo que oyó Whisper; las que no casan se reparten entre vecinas."""
    g = texto.split()
    gn = [" ".join(normal(x)) for x in g]
    wn = [" ".join(normal(p[2])) for p in palabras]
    out = [None] * len(g)
    for a, b, n in difflib.SequenceMatcher(None, gn, wn, autojunk=False).get_matching_blocks():
        for k in range(n):
            out[a + k] = palabras[b + k]
    for i in range(len(g)):
        if out[i] is None:
            prev = next((out[j] for j in range(i - 1, -1, -1) if out[j]), None)
            nxt = next((out[j] for j in range(i + 1, len(g)) if out[j]), None)
            a = prev[1] if prev else 0.0
            b = nxt[0] if nxt else (palabras[-1][1] if palabras else a + .3)
            out[i] = (a, max(a + .05, b), g[i])
    return [(max(0, s - recorte), max(0, e - recorte), w) for (s, e, _), w in zip(out, g)]


for p in guion:
    mejor = None
    for f in sorted(TOMAS.glob("%s_t*.wav" % p["id"])):
        y, _ = librosa.load(str(f), sr=16000)
        nat = float(utmos(torch.tensor(y).unsqueeze(0), 16000).item())
        pal, oido = oir(str(f))
        ac = acierto(p["texto"], oido)
        print("%s %s | palabras %.2f | natural %.2f" % (p["id"], f.name, ac, nat), flush=True)
        if not mejor or (round(ac, 2), nat) > mejor[0]:
            mejor = ((round(ac, 2), nat), f, pal)
    if not mejor:
        print("sin tomas para", p["id"])
        continue
    (ac, nat), f, pal = mejor
    y, sr = sf.read(str(f))
    _, (a, b) = librosa.effects.trim(y, top_db=38)
    a, b = max(0, a - int(.06 * sr)), min(len(y), b + int(.12 * sr))
    y = y[a:b] / (np.max(np.abs(y[a:b])) + 1e-9) * 0.89
    base = str(OUT / p["id"])
    sf.write(base + "_raw.wav", y, sr)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", base + "_raw.wav", "-af", "loudnorm=I=-16:TP=-1.5:LRA=9",
                    "-ar", "48000", "-ac", "2", base + ".wav"], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", base + ".wav", "-b:a", "192k", base + ".mp3"], check=True)
    json.dump(tiempos(p["texto"], pal, a / sr), open(base + ".json", "w", encoding="utf-8"), ensure_ascii=False)
    print("  ELEGIDA %s: %s (palabras %.2f, natural %.2f)" % (p["id"], f.name, ac, nat), flush=True)
print("ELECCION_LISTA")
