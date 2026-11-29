"""Render por fotogramas de una escena de motion graphics a MP4.

Uso:
  python render.py escena.html [--out escena.mp4] [--desde 0] [--hasta 15]
                   [--audio musica.mp3] [--crf 16] [--hilos 6] [--jpg] [--rehacer]

- Guarda cada fotograma en <escena>_frames/ y SALTA los que ya existen: si el render se
  corta, se vuelve a lanzar el mismo comando y sigue desde donde quedó.
- --hilos: pestañas que dibujan en paralelo (cada fotograma depende solo de t).
- --desde/--hasta (segundos) renderizan solo un tramo. El MP4 se arma cuando estén todos.
- --rehacer borra los fotogramas guardados (después de cambiar la escena).
- --audio monta una pista de música y corta al largo del video.
- --limpiar borra los fotogramas al terminar (pesan 1 a 2 GB por cada 10 s en PNG).
"""
import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _mg import grab, new_scene_page, open_scene, serve  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


async def render(args):
    from playwright.async_api import async_playwright

    html = Path(args.html).resolve()
    frames = html.parent / f"{html.stem}_frames"
    if args.rehacer and frames.exists():
        shutil.rmtree(frames)
    frames.mkdir(exist_ok=True)
    ext = "jpg" if args.jpg else "png"

    with serve(html.parent) as port:
        async with async_playwright() as pw:
            browser, page, cfg = await open_scene(pw, html, port)
            fps, total = cfg["fps"], round(cfg["d"] * cfg["fps"])
            a = max(0, round((args.desde or 0) * fps))
            b = min(total, round(args.hasta * fps) if args.hasta is not None else total)
            todo = [i for i in range(a, b) if not (frames / f"f{i:05d}.{ext}").exists()]
            n = max(1, min(args.hilos, len(todo) or 1))
            print(f"{cfg['w']}x{cfg['h']} | {fps} fps | {cfg['d']} s = {total} fotogramas. "
                  f"Tramo {a}-{b}, faltan {len(todo)}, {n} pestañas.", flush=True)
            url = f"http://127.0.0.1:{port}/{html.name}#render"
            pages = [page] + [await new_scene_page(browser, url, cfg) for _ in range(n - 1)]
            queue = asyncio.Queue()
            for i in todo:
                queue.put_nowait(i)
            done = 0
            t0 = time.time()

            async def worker(pg):
                nonlocal done
                while not queue.empty():
                    i = queue.get_nowait()
                    (frames / f"f{i:05d}.{ext}").write_bytes(await grab(pg, i / fps, ext))
                    done += 1
                    if done % 60 == 0 or done == len(todo):
                        el = time.time() - t0
                        print(f"  {done}/{len(todo)} | {el:.0f}s | quedan ~{el / done * (len(todo) - done):.0f}s", flush=True)

            await asyncio.gather(*(worker(pg) for pg in pages))
            await browser.close()

    faltan = [i for i in range(total) if not (frames / f"f{i:05d}.{ext}").exists()]
    if faltan:
        print(f"Faltan {len(faltan)} fotogramas (primero {faltan[0]}). El MP4 se arma cuando estén todos.")
        return 2

    out = Path(args.out).resolve() if args.out else html.with_suffix(".mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-start_number", "0",
           "-i", str(frames / f"f%05d.{ext}")]
    if args.audio:
        cmd += ["-i", str(Path(args.audio).resolve())]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(args.crf), "-preset", "medium",
            "-movflags", "+faststart"]
    if args.audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd.append(str(out))
    subprocess.run(cmd, check=True)
    print(f"Listo: {out} ({out.stat().st_size / 1e6:.1f} MB)")
    if args.limpiar:
        shutil.rmtree(frames)
        print(f"Fotogramas borrados: {frames}")
    else:
        gb = sum(f.stat().st_size for f in frames.iterdir()) / 1e9
        print(f"Los fotogramas ocupan {gb:.1f} GB en {frames}. Con --limpiar se borran al terminar.")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html")
    ap.add_argument("--out")
    ap.add_argument("--desde", type=float)
    ap.add_argument("--hasta", type=float)
    ap.add_argument("--audio")
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--hilos", type=int, default=max(2, min(8, (os.cpu_count() or 4) // 2)))
    ap.add_argument("--jpg", action="store_true", help="fotogramas JPG: más rápido, algo menos nítido")
    ap.add_argument("--rehacer", action="store_true")
    ap.add_argument("--limpiar", action="store_true", help="borra los fotogramas cuando el MP4 queda listo")
    sys.exit(asyncio.run(render(ap.parse_args())))


if __name__ == "__main__":
    main()
