---
name: navegador-para-agentes
description: "Usar cuando un agente tenga que operar, leer o auditar algo en un navegador o en el escritorio de Windows: un panel web sin API, descubrir los endpoints internos de una pantalla, llamar una API con la sesión del navegador, leer dentro de un iframe, auditar una página (pixel, vitals, red), llenar formularios o manejar apps de escritorio. Dice cuál de seis herramientas usar en cada caso, con los comandos y los tropiezos ya pagados."
---

# Navegador y escritorio: cuál herramienta para cada caso

Las seis herramientas tienen propósitos distintos. Medirlas con la misma vara costó una sesión entera: se elige por
el caso.

## Instalación

| herramienta | cómo se instala | cómo se llama |
|---|---|---|
| playwright-cli | `npm i -g @playwright/cli` | `playwright-cli ...` |
| agent-browser | el `.exe` de la release de GitHub (ver tropiezos) | `agent-browser ...` |
| browser-use | `uv venv` y `uv pip install browser-use` | `browser-use` (desde bash, `browser-use.cmd`) |
| playwright-mcp | `npm i -g @playwright/mcp`, registrado como MCP | tools `mcp__playwright__*` |
| windows-mcp | github.com/CursorTouch/Windows-MCP, registrado como MCP | tools `mcp__windows__*` |
| skyvern | `pip install skyvern` en su venv | `python -m skyvern ...` |

## Tabla de decisión

| lo que hay que hacer | herramienta |
|---|---|
| ver y operar una pantalla de un panel web sin API pública | **playwright-cli** |
| descubrir qué endpoints internos dispara una pantalla | **playwright-cli** o **playwright-mcp** |
| llamada a la API autenticada con la sesión del navegador | **browser-use** (CDP) |
| leer dentro de un iframe de otro dominio | **browser-use** (`iframe_target`) |
| auditar una página: pixel, vitals, red, React, comparar capturas | **agent-browser** |
| llenar un formulario complejo con reintentos | **skyvern** (limitado, ver abajo) |
| WhatsApp Desktop y cualquier app que no sea web | **windows-mcp** |

## playwright-cli: pantallas de un panel web

Escribe la foto de la página (el árbol de accesibilidad) a disco y devuelve la ruta, así que cuesta pocos tokens: una
pantalla completa de configuración salió en 2.837 tokens, y de una sola vista salieron 86 endpoints internos.

```bash
playwright-cli -s=panel open about:blank
playwright-cli -s=panel state-load "sesion/storage_state.json"
playwright-cli -s=panel goto "https://app.ejemplo.com/ajustes"
playwright-cli -s=panel snapshot
playwright-cli -s=panel find "Agregar"
playwright-cli -s=panel click e229
playwright-cli -s=panel requests
playwright-cli -s=panel response-body 309
playwright-cli -s=panel close-all
```

Cada acción devuelve el código Playwright equivalente: eso es lo que se congela después como script.

## browser-use: CDP desde Python

La única de las seis que hace llamadas autenticadas desde la sesión del navegador y que entra a un iframe de otro
dominio. No usa modelo de lenguaje ni API key.

Paso 1, un navegador con puerto de depuración y perfil propio:

```bash
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="perfil-agente" --window-position=-32000,-32000 --no-first-run about:blank &
```

Paso 2, hablarle con Python. El script va en un archivo `.py` y se pasa por la entrada estándar:

```
browser-use < mi_script.py
```

Lo que hace falta saber:

- `cdp("Network.setCookies", cookies=[...])` mete la sesión desde un `storage_state.json`.
- `new_tab(url)` y `goto_url(url)` navegan; `page_info()` dice dónde quedó.
- `cdp("Network.enable")` con `drain_events()` captura los encabezados de las peticiones de la propia app (por
  ejemplo el token que manda en cada llamada): buscarlos en `e["params"]["request"]["headers"]`.
- `http_get(url, headers={...})` hace la llamada autenticada.
- `iframe_target("dominio")` devuelve el destino del iframe y `js(expr, target_id=t)` ejecuta adentro.
- También: `click_at_xy`, `fill_input`, `capture_screenshot`, `list_tabs`, `switch_tab`, `press_key`, `scroll`,
  `close_tab`. Trabaja en pestañas de fondo sin robar la pantalla.

## agent-browser: auditar y depurar páginas

```bash
agent-browser open "https://ejemplo.com"
agent-browser vitals
agent-browser network requests --filter facebook
agent-browser eval "<js>"
agent-browser snapshot -i
agent-browser close --all
```

Trae además `diff snapshot`, `diff screenshot --baseline`, `react tree`, grabación de video y
`cookies set --curl <archivo>`.

## skyvern: formularios, con su limitación

Corre gratis con Ollama local, sin Docker ni Postgres (SQLite en `~/.skyvern/data.db`).

```bash
ollama serve
python -m skyvern run server
```

La credencial de su API sale de la tabla `organization_auth_tokens` de esa SQLite (la del `.env` no sirve). Pide su
propio Chromium, que se instala con `python -m playwright install chromium` desde su venv.

**Limitación medida:** con los modelos que caben en una GPU de 4 GB (`qwen2.5:3b`, sin visión) falla hasta la tarea de
leer el título de `example.com`. Antes de usarlo para algo real, correr esa prueba: si falla, el modelo no alcanza.

## windows-mcp: lo que no es web

Conviene registrarlo sin las herramientas `PowerShell`, `Registry`, `FileSystem`, `Process` ni `Scrape`: el agente ya
tiene las suyas para eso y así no tiene dos caminos para lo mismo.

- `mode: switch` no encuentra una app que está en la bandeja (WhatsApp corre como `WhatsApp.Root.exe` con el título de
  ventana vacío). Usar `mode: launch`.
- Tiene un error de serialización cuando alguna ventana lleva emojis en el título: `surrogates not allowed`.

## Tropiezos ya pagados

- **agent-browser se actualiza bajando el `.exe` de la release.** npm entregaba una versión vieja que se cuelga sin
  escribir nada cuando el shell captura su salida. Si aparece "Daemon version mismatch": `close --all`, borrar
  `~/.agent-browser` y correr su `install`.
- **Nunca apuntar dos navegadores al mismo `user-data-dir`.** Sale "Browser is already in use" y tumba al que ya lo
  estaba usando.
- **Muchos paneles detectan el modo headless** y dejan de entregar el token. En esos casos va con ventana, fuera de la
  pantalla con `--window-position=-32000,-32000`.
- **Una SPA puede responder 404 en su página base y aun así cargar.** Ese 404 no es error.
- **Paneles lentos:** esperar de 12 a 16 segundos después de abrir una pantalla antes de leerla.
- **Navegar directo a un formulario incrustado sobrescribe su historial de atribución** con una visita directa sin
  parámetros. Para medir el recorrido real hay que llegar con clics.
- **La cookie `_fbc` del pixel de Meta sobrevive a `localStorage.clear()`** y contamina la corrida siguiente.
- **`uv venv --python 3.11` se rompe con el Python de la Microsoft Store.** Usar `python3.11.exe -m venv`.
- **Un MCP lanzado con `npx -y` da timeout al conectar.** Instalarlo global y apuntar la configuración al `.cmd`.
- **Un heredoc con Python adentro de otro heredoc se rompe.** El script va a un archivo.
- **Cerrar siempre al terminar** y comprobar que no quedan procesos.
- No exportar claves de API de modelos para estas herramientas: ninguna de las que se usan aquí las necesita.
- `browser_run_code_unsafe` de playwright-mcp tiene reportes abiertos de ejecución remota de código: no se usa.
