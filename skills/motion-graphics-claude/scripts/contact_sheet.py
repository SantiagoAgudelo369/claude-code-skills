"""Hoja de contactos: fotografía varios instantes de la escena y los junta en una imagen.

Uso:
  python contact_sheet.py escena.html                      # 12 instantes repartidos
  python contact_sheet.py escena.html --n 16
  python contact_sheet.py escena.html --tiempos 0.5,2.3,7.25,13.3
  python contact_sheet.py escena.html --cuadro 13.3         # un fotograma a tamaño real
  python contact_sheet.py escena.html --bucle               # primeros y últimos fotogramas

Sirve para revisar ANTES del render: textos que se salen, solapes, transiciones rotas,
zonas seguras de Reels. La imagen se mira con la herramienta de leer archivos.
"""
import argparse
import asyncio
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _mg import grab, open_scene, serve  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


async def main_async(a):
    from PIL import Image, ImageDraw, ImageFont
    from playwright.async_api import async_playwright

    html = Path(a.html).resolve()
    with serve(html.parent) as port:
        async with async_playwright() as pw:
            browser, page, cfg = await open_scene(pw, html, port)
            d = cfg["d"]
            if a.cuadro is not None:
                out = Path(a.out) if a.out else html.parent / f"{html.stem}_t{a.cuadro:.2f}.png"
                out.write_bytes(await grab(page, a.cuadro))
                print(f"Fotograma {a.cuadro}s: {out}")
                await browser.close()
                return
            if a.bucle:
                # Primeros y últimos fotogramas lado a lado: si el bucle es limpio, se ven iguales.
                last = (round(d * cfg["fps"]) - 1) / cfg["fps"]
                ts = [0, 1 / cfg["fps"], last - 1 / cfg["fps"], last]
            elif a.tiempos:
                ts = [float(x) for x in a.tiempos.split(",") if x.strip()]
            else:
                ts = [round(d * (k + .5) / a.n, 2) for k in range(a.n)]
            shots = [Image.open(io.BytesIO(await grab(page, t))).convert("RGB") for t in ts]
            await browser.close()

    cols = a.cols or (4 if cfg["w"] >= cfg["h"] else 6)
    tw = a.ancho
    th = round(tw * cfg["h"] / cfg["w"])
    rows = -(-len(shots) // cols)
    pad, lab = 10, 30
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    seguro = cfg["h"] > cfg["w"]  # 9:16: marcar zonas de interfaz de Reels/TikTok
    for k, (t, im) in enumerate(zip(ts, shots)):
        x = pad + (k % cols) * (tw + pad)
        y = pad + (k // cols) * (th + lab + pad)
        sheet.paste(im.resize((tw, th)), (x, y))
        if seguro:
            top, bot = round(220 * th / cfg["h"]), round(380 * th / cfg["h"])
            draw.rectangle([x, y, x + tw - 1, y + top], outline=(255, 70, 70))
            draw.rectangle([x, y + th - bot, x + tw - 1, y + th - 1], outline=(255, 70, 70))
        draw.text((x, y + th + 6), f"t = {t:.2f}s  ·  f{round(t * cfg['fps'])}", fill=(230, 230, 235), font=font)
    out = Path(a.out) if a.out else html.parent / f"{html.stem}_contactos.png"
    sheet.save(out)
    print(f"Hoja de contactos ({len(ts)} instantes): {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html")
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--tiempos")
    ap.add_argument("--cuadro", type=float)
    ap.add_argument("--bucle", action="store_true", help="primeros 2 y últimos 2 fotogramas para revisar el bucle")
    ap.add_argument("--cols", type=int)
    ap.add_argument("--ancho", type=int, default=420, help="ancho de cada miniatura en px")
    ap.add_argument("--out")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
