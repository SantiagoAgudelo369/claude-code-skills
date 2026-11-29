# -*- coding: utf-8 -*-
"""Escoge, entre las hablantes de un corpus de OpenSLR, la que suena más limpia y natural, y arma un clip de
referencia de unos 11 s con su texto exacto para clonar la voz con OmniVoice.

    python escoger_referencia.py <carpeta_corpus> <carpeta_salida>

Probado con SLR72 (mujeres colombianas, licencia CC BY-SA 4.0): https://www.openslr.org/72/
La carpeta del corpus trae los .wav y line_index.tsv (id <tab> texto). El id lleva la hablante en su segundo campo
(cof_02484_00123 -> 02484).
Sale: <salida>/referencia.wav (24 kHz) y <salida>/referencia.txt.
"""
import collections
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
import torch

BASE, DEST = Path(sys.argv[1]), Path(sys.argv[2])
DEST.mkdir(parents=True, exist_ok=True)
utmos = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)

lineas = {}
for linea in (BASE / "line_index.tsv").read_text(encoding="utf-8").splitlines():
    p = linea.split("\t")
    if len(p) >= 2:
        lineas[p[0].strip()] = p[-1].strip()
por = collections.defaultdict(list)
for k in lineas:
    por[k.split("_")[1]].append(k)

# Naturalidad promedio (UTMOS, 1 a 5) de las 6 primeras grabaciones de cada hablante
res = []
for spk, ks in por.items():
    notas = []
    for k in sorted(ks)[:6]:
        y, _ = librosa.load(str(BASE / (k + ".wav")), sr=16000)
        y, _ = librosa.effects.trim(y, top_db=35)
        notas.append(float(utmos(torch.tensor(y).unsqueeze(0), 16000).item()))
    res.append((float(np.mean(notas)), spk, len(ks)))
res.sort(reverse=True)
for nota, spk, n in res[:8]:
    print("  %s natural %.2f | %d grabaciones" % (spk, nota, n))

# Se pegan grabaciones de la mejor hablante, con 0,35 s de silencio entre ellas, hasta pasar de 11 s
mejor = res[0][1]
clips, textos, total = [], [], 0.0
for k in sorted(por[mejor]):
    y, sr = librosa.load(str(BASE / (k + ".wav")), sr=24000)
    y, _ = librosa.effects.trim(y, top_db=35)
    if len(y) / sr < 3:
        continue
    clips += [y, np.zeros(int(.35 * sr))]
    textos.append(lineas[k])
    total += len(y) / sr + .35
    if total >= 11:
        break
ref = np.concatenate(clips)
ref = ref / (np.abs(ref).max() + 1e-9) * .9
sf.write(str(DEST / "referencia.wav"), ref, 24000)
(DEST / "referencia.txt").write_text(" ".join(textos), encoding="utf-8")
print("referencia: hablante %s | %.1f s" % (mejor, len(ref) / 24000))
