---
name: mcp-a-fondo
description: "Usar al diseñar, escribir o poner en producción un servidor MCP (Model Context Protocol) en Python con FastMCP: diseño de herramientas, stdio o Streamable HTTP, estado de sesión, compatibilidad hacia atrás, reintentos y observabilidad."
---

# Skill · MCP Deep + Server Design

## When to invoke

- Diseñar nuevo MCP server
- Tool design · type hints · structured output
- Resource lifecycle management
- Session state handling
- Backward compatibility de tools (versioning)
- Observability + logging MCP
- Streamable HTTP vs stdio decision

## Knowledge source

`references/mcp-deep.md`, `references/mcp-server-design-observability.md`
## Key directives

1. **Single Responsibility Principle** per MCP server
2. **FastMCP Python** + tipo hints → Structured Output automático
3. **Tools = side-effects** · Resources = read-only data exposure
4. **Streamable HTTP** para multi-client · stdio para mono-process
5. **Session state** via context manager · NO global mutable
6. **Tool versioning:** suffix `_v2` o deprecated tag para backward compat
7. **Error retry:** exponential backoff · respect rate-limit headers
8. **Observability:** structured logs per tool call · correlation_id
9. **Browser pool pattern** para MCP que use Playwright · evita launch overhead 60s+

## Cross-skills

- `playwright-sigiloso`
- `depurar-produccion-linux`
