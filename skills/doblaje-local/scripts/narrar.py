# -*- coding: utf-8 -*-
"""Narra un guion con OmniVoice clonando la voz de una referencia. Carga el modelo una sola vez y retoma si se corta.

    python narrar.py <guion.json> <referencia.wav> <referencia.txt> <carpeta_salida> [tomas]

guion.json es una lista de párrafos: [{"id": "p01", "texto": "..."}, ...]
Sale: <salida>/<id>_t1.wav, <id>_t2.wav ... (24 kHz), lo que espera elegir_tomas.py.
Un párrafo de 2 a 4 frases suena más natural que frases sueltas: el modelo pone solo las pausas y la entonación.
"""
import json
import os
import sys
import time
from pathlib import Path

import soundfile as sf
import torch
from omnivoice import OmniVoice

guion = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ref_wav, ref_txt = sys.argv[2], Path(sys.argv[3]).read_text(encoding="utf-8")
sal = Path(sys.argv[4])
tomas = int(sys.argv[5]) if len(sys.argv) > 5 else 2
sal.mkdir(parents=True, exist_ok=True)

tipo = torch.float16 if os.environ.get("DTYPE") == "fp16" else torch.float32
t0 = time.time()
m = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=os.environ.get("DEVICE", "cuda:0"), dtype=tipo)
print("modelo cargado en %.1f s" % (time.time() - t0), flush=True)
for i, p in enumerate(guion, 1):
    for t in range(1, tomas + 1):
        f = sal / ("%s_t%d.wav" % (p["id"], t))
        if f.exists():
            continue
        torch.manual_seed(7000 + 10 * i + t)
        t1 = time.time()
        audio = m.generate(text=p["texto"], ref_audio=ref_wav, ref_text=ref_txt)
        sf.write(str(f), audio[0], 24000)
        print("%s toma %d | %.1f s de audio en %.1f s" % (p["id"], t, len(audio[0]) / 24000, time.time() - t1), flush=True)
print("NARRACION_LISTA en %.1f s" % (time.time() - t0), flush=True)
