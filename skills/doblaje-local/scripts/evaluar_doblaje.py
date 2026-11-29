# -*- coding: utf-8 -*-
"""Escoge la mejor toma de cada bloque del doblaje, como un editor de locución.

    python evaluar_doblaje.py carpeta

Por toma mide: naturalidad (UTMOS, 1 a 5; una persona grabada da 3,5 a 4,3), parecido con la
voz original del hablante (CAM++ contra carpeta\\vocals.wav, 0 a 1) y fracción de palabras que
Whisper entendió igual al guion en español (descarta tomas que se comen o cambian palabras).
Sale: carpeta\\tomas\\_puntajes.txt y carpeta\\elegidas.json.
Necesita el modelo CAM++ de seed-vc (github.com/Plachtaa/seed-vc): SEED_VC_DIR apunta a esa carpeta.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import librosa
import numpy as np
import torch
import torchaudio.compliance.kaldi as kaldi

import os  # noqa: E402
SEED = os.environ.get("SEED_VC_DIR", "seed-vc")
sys.path.insert(0, SEED)
from modules.campplus.DTDNN import CAMPPlus  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

carpeta = Path(sys.argv[1])
guion = json.loads((carpeta / "guion.json").read_text(encoding="utf-8"))

utmos = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
camp = CAMPPlus(feat_dim=80, embedding_size=192)
camp.load_state_dict(torch.load(os.path.join(SEED, "campplus_cn_common.bin"), map_location="cpu"))
camp.eval()
asr = WhisperModel("small", device="cpu", compute_type="int8")


def huella(y16):
    f = kaldi.fbank(torch.tensor(y16).unsqueeze(0), num_mel_bins=80, dither=0, sample_frequency=16000)
    f = f - f.mean(dim=0, keepdim=True)
    with torch.no_grad():
        e = camp(f.unsqueeze(0))[0]
    return (e / e.norm()).numpy()


def normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", " ", t).split()


def acierto(ref, hip):
    r, h = normal(ref), normal(hip)
    d = np.arange(len(h) + 1)
    for i, a in enumerate(r, 1):
        prev, d[0] = d.copy(), i
        for j, b in enumerate(h, 1):
            d[j] = min(prev[j] + 1, d[j - 1] + 1, prev[j - 1] + (a != b))
    return max(0.0, 1 - d[len(h)] / max(1, len(r)))


voz = librosa.load(str(carpeta / "vocals.wav"), sr=16000)[0]
real = huella(voz)
print("original contra sí mismo (piso): natural %.2f" % utmos(torch.tensor(voz).unsqueeze(0), 16000).item())

lineas, elegidas = [], {}
for i, b in enumerate(guion["bloques"], 1):
    mejor = None
    for a in sorted((carpeta / "tomas").glob("b%02d_t*.wav" % i)):
        y16 = librosa.load(str(a), sr=16000)[0]
        nat = float(utmos(torch.tensor(y16).unsqueeze(0), 16000).item())
        par = float(np.dot(huella(y16), real))
        hip = " ".join(s.text for s in asr.transcribe(str(a), language="es")[0]).strip()
        pal = acierto(b["es"], hip)
        puntaje = (nat / 5) * 0.4 + par * 0.6 if pal >= 0.85 else 0.0
        lineas.append("%s natural %.2f | parecido %.3f | palabras %.2f | puntaje %.3f | %s" % (
            a.name, nat, par, pal, puntaje, hip))
        print(lineas[-1], flush=True)
        # gana primero la toma que dice TODAS las palabras: con 0,92 se colaba "ya no se se merece"
        clave = (pal >= 0.999, puntaje)
        if mejor is None or clave > mejor[0]:
            mejor = (clave, a.name)
    elegidas["b%02d" % i] = mejor[1]

(carpeta / "tomas" / "_puntajes.txt").write_text("\n".join(lineas), encoding="utf-8")
(carpeta / "elegidas.json").write_text(json.dumps(elegidas, indent=1), encoding="utf-8")
print(elegidas)
