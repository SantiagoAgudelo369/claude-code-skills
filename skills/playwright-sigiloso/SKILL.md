---
name: playwright-sigiloso
description: "Usar al automatizar navegadores con Playwright frente a sitios con protección anti-bots: parches de sigilo, control por CDP, interceptar y cambiar peticiones, service workers en SPAs, sesiones guardadas y qué cosas el sigilo no resuelve (IP, huella TLS)."
---

# Skill · Playwright Stealth + Anti-Bot

## When to invoke

- Bypass Cloudflare/DataDome/Kasada
- Capture session storage_state.json
- CDP low-level browser control
- Intercept network requests · modify headers
- Service Worker bypass (Vue/React SPA · Mock Service Worker)
- TLS fingerprinting (JA3) issues
- Residential proxy decisions

## Knowledge source

`references/playwright-stealth-spa-bearer.md`
## Key directives

1. **`playwright-stealth` package** (Python) · `Stealth().use_async()`
2. **`service_workers='block'`** en `new_context()` crítico para SPAs Vue/React
3. **CDP attach:** `page.context.new_cdp_session(page)` · `client.send("Network.enable")`
4. **page.route("**/*", callback)** intercept pre-network
5. **Modificar headers en vuelo:** `route.continue_(headers=headers)`
6. **stealth ONLY resuelve fingerprint JavaScript/DOM** · NO IP reputation · NO TLS JA3 · NO Cloudflare crypto challenges
7. **Escape login bucle:** delegar inicial a `nodriver` Python · extract cookies · cargar via `browser.new_context(storage_state="session.json")`
8. **Bloqueo recursos** (imágenes/fuentes) via CDP para acelerar tests Vue Flow canvas
9. **Glob patterns** en `route()` deben matchear URL completa (incluir schema)
10. **Regex preferred** para paths dinámicos como `api/folders/1234/items`

