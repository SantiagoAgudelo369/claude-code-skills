# -*- coding: utf-8 -*-
"""Dobla al español cada bloque del guion con la voz clonada del hablante original (OmniVoice, GPU).

    python doblar.py carpeta [tomas]

Lee carpeta\\guion.json y carpeta\\vocals.wav (la voz sola, sin música). Recorta la referencia
del hablante, y por cada bloque genera varias tomas con la duración EXACTA del hueco que dejó la
frase en inglés (isocronía: el español cabe donde estaba el inglés sin acelerar después).
Sale: carpeta\\tomas\\b01_t1.wav ... a 24 kHz.
Variables: DEVICE (cuda:0 o cpu), PASOS (12 por defecto) y DTYPE=fp16 para GPUs de 4 GB.
"""
import json
import os
import sys
import time
from pathlib import Path

import soundfile as sf
import torch
from omnivoice import OmniVoice

carpeta = Path(sys.argv[1])
tomas = int(sys.argv[2]) if len(sys.argv) > 2 else 3
guion = json.loads((carpeta / "guion.json").read_text(encoding="utf-8"))
salida = carpeta / "tomas"
salida.mkdir(exist_ok=True)

voz, sr = sf.read(str(carpeta / "vocals.wav"))
if voz.ndim > 1:
    voz = voz.mean(axis=1)
ref = guion["referencia"]
ref_wav = carpeta / "referencia.wav"
sf.write(str(ref_wav), voz[int(ref["inicio"] * sr):int(ref["fin"] * sr)], sr)

dispositivo = os.environ.get("DEVICE", "cuda:0")
# 12 pasos rinde igual que 32 y es 2,3 veces más rápido; a 8 sube el error (badrabbitt/omnivoice-fastpath)
pasos = int(os.environ.get("PASOS", "12"))
# fp32 ocupa ~4,7 GB y en la GTX 1650 de 4 GB se desborda a la RAM (5 min por toma); fp16 cabe
tipo = torch.float16 if os.environ.get("DTYPE") == "fp16" else torch.float32
t0 = time.time()
modelo = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=dispositivo, dtype=tipo)
prompt = modelo.create_voice_clone_prompt(ref_audio=str(ref_wav), ref_text=ref["texto"])
print("modelo en %s cargado en %.1f s" % (dispositivo, time.time() - t0), flush=True)
if dispositivo.startswith("cuda"):
    print("VRAM ocupada %.2f GB" % (torch.cuda.memory_allocated() / 1e9), flush=True)

for i, b in enumerate(guion["bloques"], 1):
    hueco = b["fin"] - b["inicio"]
    for t in range(1, tomas + 1):
        destino = salida / ("b%02d_t%d.wav" % (i, t))
        if destino.exists():  # resumible: no repite tomas ya hechas
            continue
        torch.manual_seed(1000 * i + t)
        t1 = time.time()
        audio = modelo.generate(text=b["es"], language="es", voice_clone_prompt=prompt, duration=hueco,
                                num_step=pasos)[0]
        if dispositivo.startswith("cuda"):
            torch.cuda.empty_cache()
        sf.write(str(destino), audio, 24000)
        print("b%02d t%d | hueco %.2f s | salió %.2f s | %.1f s" % (
            i, t, hueco, len(audio) / 24000, time.time() - t1), flush=True)
