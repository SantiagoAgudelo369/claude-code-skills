"""Crea una escena nueva a partir de la plantilla (o de un ejemplo) con formato y duración.

Uso:
  python nueva_escena.py D:/motion-graphics/marca/spot.html --formato 9:16 --duracion 15
  python nueva_escena.py spot.html --desde ejemplos/beat-producto-9x16.html

Formatos: 16:9 (1920x1080), 9:16 (1080x1920), 1:1 (1080x1080), 4:5 (1080x1350).
Después se edita solo el bloque entre "ESCENA INICIO" y "ESCENA FIN" y la configuración MG.
"""
import argparse
import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FORMATOS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("destino")
    ap.add_argument("--formato", choices=FORMATOS)
    ap.add_argument("--duracion", type=float)
    ap.add_argument("--fps", type=int)
    ap.add_argument("--desde", help="ruta relativa a assets/ o absoluta; por defecto template.html")
    a = ap.parse_args()

    src = Path(a.desde) if a.desde else ASSETS / "template.html"
    if not src.is_absolute() and not src.exists():
        src = ASSETS / src
    html = src.read_text(encoding="utf-8")
    if a.formato:
        w, h = FORMATOS[a.formato]
        html = re.sub(r"width:\s*\d+,\s*height:\s*\d+", f"width: {w}, height: {h}", html, count=1)
    if a.duracion:
        html = re.sub(r"duration:\s*[\d.]+", f"duration: {a.duracion:g}", html, count=1)
    if a.fps:
        html = re.sub(r"fps:\s*\d+", f"fps: {a.fps}", html, count=1)
    dst = Path(a.destino)
    html = re.sub(r"<title>.*?</title>", f"<title>{dst.stem}</title>", html, count=1)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        raise SystemExit(f"Ya existe {dst}. Elige otro nombre o bórralo a mano.")
    dst.write_text(html, encoding="utf-8")
    print(f"Escena creada: {dst.resolve()}  (desde {src.name})")


if __name__ == "__main__":
    main()
