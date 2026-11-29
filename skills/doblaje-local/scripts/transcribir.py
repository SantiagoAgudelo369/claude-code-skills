# -*- coding: utf-8 -*-
"""Transcribe el audio del video con marcas por palabra (faster-whisper large-v3 en la GPU).

    python transcribir.py carpeta [idioma]
Sale: carpeta\transcripcion.json con segmentos y palabras.
"""
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
for base in sys.path:  # DLL de cublas/cudnn de las ruedas nvidia (igual que whisper_gpu.py)
    nv = os.path.join(base, "nvidia")
    if os.path.isdir(nv):
        for sub in os.listdir(nv):
            b = os.path.join(nv, sub, "bin")
            if os.path.isdir(b):
                os.add_dll_directory(b)
                os.environ["PATH"] = b + os.pathsep + os.environ["PATH"]
from faster_whisper import WhisperModel
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
d = sys.argv[1]
m = WhisperModel("large-v3", device="cuda", compute_type="int8_float16")
segs, info = m.transcribe(os.path.join(d, "vocals.wav") if os.path.exists(os.path.join(d, "vocals.wav")) else os.path.join(d, "audio.wav"),
                          language=(sys.argv[2] if len(sys.argv) > 2 else "en"), word_timestamps=True, vad_filter=True, beam_size=5)
out = []
for s in segs:
    out.append({"start": s.start, "end": s.end, "text": s.text.strip(),
                "words": [{"w": w.word, "s": w.start, "e": w.end} for w in s.words]})
    print("%.2f-%.2f %s" % (s.start, s.end, s.text.strip()))
json.dump(out, open(os.path.join(d, "transcripcion.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
