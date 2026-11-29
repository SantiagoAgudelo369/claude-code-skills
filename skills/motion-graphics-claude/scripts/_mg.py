"""Piezas comunes: servidor local para la escena y navegador headless listo para dibujar.

La escena se sirve por http://127.0.0.1 y no por file:// porque Chromium marca como
"tainted" un canvas que dibuja imágenes de file:// y entonces no deja exportar fotogramas.
"""
import contextlib
import functools
import http.server
import socketserver
import threading
from pathlib import Path


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@contextlib.contextmanager
def serve(directory: Path):
    handler = functools.partial(_Quiet, directory=str(directory))
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler) as httpd:
        httpd.daemon_threads = True
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            yield httpd.server_address[1]
        finally:
            httpd.shutdown()


async def open_scene(pw, html: Path, port: int):
    """Abre la escena en modo render y devuelve (browser, page, cfg)."""
    args = ["--force-color-profile=srgb", "--hide-scrollbars"]
    try:
        browser = await pw.chromium.launch(args=args)
    except Exception:
        # Sin el headless shell de Playwright, se usa el Chromium completo.
        browser = await pw.chromium.launch(channel="chromium", args=args)
    probe = await browser.new_page(viewport={"width": 800, "height": 600})
    url = f"http://127.0.0.1:{port}/{html.name}#render"
    await probe.goto(url)
    await probe.wait_for_function("window.MG_READY === true", timeout=90000)
    cfg = await probe.evaluate(
        "({w: MG.width, h: MG.height, fps: MG.fps, d: MG.duration, missing: MG.missingFonts || []})"
    )
    await probe.close()
    if cfg["missing"]:
        await browser.close()
        raise RuntimeError(
            "No cargaron estas fuentes: " + ", ".join(cfg["missing"]) +
            ". Revisa la conexión o el nombre en MG.fonts / MG.fontFaces. "
            "Las fuentes del sistema (Arial, Segoe UI) no van en fontFaces."
        )
    page = await new_scene_page(browser, url, cfg)
    return browser, page, cfg


async def new_scene_page(browser, url, cfg):
    """Pestaña propia (contexto propio, proceso propio) con la escena lista para dibujar."""
    context = await browser.new_context(viewport={"width": cfg["w"], "height": cfg["h"]}, device_scale_factor=1)
    page = await context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    await page.goto(url)
    await page.wait_for_function("window.MG_READY === true", timeout=90000)
    if errors:
        raise RuntimeError("La escena tiene errores de JavaScript: " + " | ".join(errors[:3]))
    return page


async def grab(page, t: float, fmt: str = "png") -> bytes:
    """Dibuja el instante t y devuelve la imagen del canvas."""
    import base64
    mime = "image/png" if fmt == "png" else "image/jpeg"
    data = await page.evaluate(
        "([t, mime]) => { renderTime(t); return MG.canvas.toDataURL(mime, 0.95); }", [t, mime]
    )
    return base64.b64decode(data.split(",", 1)[1])
