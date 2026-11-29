"""Convierte un logo de fondo liso (por ejemplo negro sobre blanco) en PNG con transparencia.

Uso:
  python preparar_logo.py logo.png assets/logo.png                 # negro sobre blanco
  python preparar_logo.py logo.png assets/logo.png --invertir      # blanco sobre negro
  python preparar_logo.py logo.png assets/logo-ambar.png --color "#F59E0B"

La opacidad de cada píxel sale de qué tan lejos está del fondo, así los bordes suaves no
quedan con halo blanco. Sin --color conserva el color oscuro original. Dentro de la escena
también se puede teñir con tint(MG.img.logo, '#fff').
"""
import argparse
from pathlib import Path

from PIL import Image, ImageOps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada")
    ap.add_argument("salida")
    ap.add_argument("--invertir", action="store_true", help="el logo es claro sobre fondo oscuro")
    ap.add_argument("--color", help="color final, por ejemplo #FFFFFF")
    ap.add_argument("--recortar", action="store_true", help="quita el margen vacío alrededor")
    a = ap.parse_args()

    im = Image.open(a.entrada).convert("RGB")
    gray = ImageOps.grayscale(im)
    alpha = gray if a.invertir else ImageOps.invert(gray)
    alpha = alpha.point(lambda v: 0 if v < 12 else min(255, int((v - 12) * 255 / 243)))
    if a.color:
        c = a.color.lstrip("#")
        base = Image.new("RGB", im.size, tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)))
    else:
        base = im
    out = base.copy()
    out.putalpha(alpha)
    if a.recortar:
        box = alpha.getbbox()
        if box:
            out = out.crop(box)
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    out.save(a.salida)
    print(f"Logo con transparencia: {Path(a.salida).resolve()} ({out.width}x{out.height})")


if __name__ == "__main__":
    main()
