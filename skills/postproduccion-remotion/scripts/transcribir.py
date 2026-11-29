"""
Transcribe con faster-whisper y deja los subtitulos listos para Remotion.

Saca marcas por PALABRA, que es lo que necesitan los subtitulos tipo karaoke
donde se resalta la palabra que se esta diciendo. Sin `word_timestamps` solo
hay marcas por frase y el resaltado va a destiempo.

Escribe dos archivos junto al de entrada:
  <nombre>.captions.json  formato de @remotion/captions
  <nombre>.srt            por si hay que subirlo a una plataforma

Uso: python postpro/transcribir.py public/voz.wav [--modelo small] [--idioma es]
"""
import json
import sys
from pathlib import Path

from faster_whisper import WhisperModel


def a_srt(ms: float) -> str:
    ms = int(ms)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def transcribir(ruta: str, modelo: str = "small", idioma: str = "es"):
    m = WhisperModel(modelo, device="cpu", compute_type="int8")
    segmentos, info = m.transcribe(
        ruta, language=idioma, word_timestamps=True, vad_filter=True
    )

    captions = []
    frases = []
    for seg in segmentos:
        frases.append((seg.start, seg.end, seg.text.strip()))
        for w in seg.words or []:
            captions.append(
                {
                    "text": w.word,
                    "startMs": round(w.start * 1000, 2),
                    "endMs": round(w.end * 1000, 2),
                    "timestampMs": round(((w.start + w.end) / 2) * 1000, 2),
                    "confidence": round(w.probability, 4),
                }
            )
    return captions, frases, info


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("uso: python postpro/transcribir.py <archivo> [--modelo small] [--idioma es]")
        sys.exit(1)

    ruta = args[0]
    modelo = sys.argv[sys.argv.index("--modelo") + 1] if "--modelo" in sys.argv else "small"
    idioma = sys.argv[sys.argv.index("--idioma") + 1] if "--idioma" in sys.argv else "es"

    captions, frases, info = transcribir(ruta, modelo, idioma)
    base = Path(ruta).with_suffix("")

    Path(f"{base}.captions.json").write_text(
        json.dumps(captions, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    srt = []
    for i, (ini, fin, txt) in enumerate(frases, 1):
        srt.append(f"{i}\n{a_srt(ini*1000)} --> {a_srt(fin*1000)}\n{txt}\n")
    Path(f"{base}.srt").write_text("\n".join(srt), encoding="utf-8")

    print(f"modelo     {modelo} | idioma detectado {info.language} ({info.language_probability:.2f})")
    print(f"palabras   {len(captions)}")
    print(f"frases     {len(frases)}")
    for ini, fin, txt in frases[:4]:
        print(f"   [{ini:6.2f}s -> {fin:6.2f}s] {txt[:76]}")
    print(f"salida     {base}.captions.json  y  {base}.srt")
