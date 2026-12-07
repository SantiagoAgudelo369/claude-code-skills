# Skills para Claude Code

Trece skills que uso a diario con Claude Code en un PC con Windows y un servidor Linux. Cada una salió de un trabajo
real: trae el método, los comandos que funcionaron y los errores que ya costaron tiempo, para que el agente no los
repita.

*English: thirteen Claude Code skills (in Spanish) for local dubbing and narration, motion graphics and video
post-production in code, browser tools for agents, systemd, MCP servers, Playwright and WhatsApp templates.*

## Qué hay

| skill | para qué sirve |
|---|---|
| [doblaje-local](skills/doblaje-local) | doblar un video al español con la voz clonada de quien habla, o narrar un guion con una voz natural; todo local con OmniVoice, Whisper y UTMOS, con 7 scripts |
| [motion-graphics-claude](skills/motion-graphics-claude) | animaciones por código: un HTML con canvas, hoja de contactos para revisar y render a MP4 a 60 fps con Playwright y ffmpeg |
| [apagar-al-terminar](skills/apagar-al-terminar) | apagar o suspender el PC cuando todas las sesiones de Claude Code terminan, con un respaldo que sobrevive si la sesión muere |
| [investigacion-a-fondo](skills/investigacion-a-fondo) | método de investigación por capas y fuentes públicas que funcionan sin sesión (Reddit, X, Instagram, YouTube, PubMed, patentes) |
| [navegador-para-agentes](skills/navegador-para-agentes) | cuál de seis herramientas de navegador o escritorio usar en cada caso: playwright-cli, browser-use, agent-browser, playwright-mcp, skyvern, windows-mcp |
| [playwright-sigiloso](skills/playwright-sigiloso) | Playwright frente a sitios con protección anti-bots: sigilo, CDP, interceptar peticiones, sesiones guardadas |
| [whatsapp-plantillas-utility-vs-marketing](skills/whatsapp-plantillas-utility-vs-marketing) | cómo lograr que Meta apruebe una plantilla de WhatsApp como UTILITY, el tope de marketing por usuario y cuándo se puede mandar audio |
| [postproduccion-remotion](skills/postproduccion-remotion) | postproducción de video por código con Remotion: silencios, subtítulos palabra por palabra, audio a -14 LUFS, tapar datos, zoom automático |
| [mcp-a-fondo](skills/mcp-a-fondo) | diseñar y poner en producción servidores MCP en Python con FastMCP |
| [systemd-defensivo](skills/systemd-defensivo) | servicios y timers de systemd que no se caen en silencio |
| [depurar-produccion-linux](skills/depurar-produccion-linux) | diagnosticar un servicio caído en producción sin reiniciar a ciegas |
| [permisos-docker-uid-gid](skills/permisos-docker-uid-gid) | permisos entre el host y un contenedor: uid, gid, volúmenes y secretos |
| [comillas-bash-ssh-docker](skills/comillas-bash-ssh-docker) | comandos que pasan por varias capas de shell: ssh, `python -c`, `docker exec sh -c`, heredocs |

Las de Linux, MCP y Playwright traen en `references/` una síntesis larga hecha a partir de unas 90 fuentes públicas
(videos técnicos y documentación oficial).

## Cómo instalarlas

Copiar la carpeta de la skill a `~/.claude/skills/` (en Windows, `%USERPROFILE%\.claude\skills\`):

```bash
git clone https://github.com/SantiagoAgudelo369/claude-code-skills
cp -r claude-code-skills/skills/doblaje-local ~/.claude/skills/
```

## Uso

Basta con pedirle la tarea a Claude Code ("dobla este video al español", "este timer de systemd no corre"): la reconoce
por la `description` de su `SKILL.md` y la carga sola. Las que traen scripts dicen dentro de su `SKILL.md` qué hay que
instalar; motion-graphics-claude, por ejemplo, pide Playwright, Pillow y ffmpeg.

## Créditos

- El método de motion graphics sale de la guía gratuita "Motion graphics con Claude" de Alex M (@alexmrz.ai) y se
  parece al repositorio [Vincentwei1021/mg-styles-15](https://github.com/Vincentwei1021/mg-styles-15).
- La referencia de voz femenina usa el corpus OpenSLR SLR72 (CC BY-SA 4.0).

## Licencia

MIT (archivo LICENSE).
