## Arquitectura MCP: Hosts, Clients y Servers

MCP usa un modelo cliente-servidor donde la separación de roles es **lógica, no física** · cualquier componente puede asumir ambos roles simultáneamente.

```
[ Host (App + LLM) ] → contiene → [ MCP Client ] ↔ JSON-RPC ↔ [ MCP Server ]
                                      1:1                         expone Tools/Resources/Prompts
                                                                  solicita Sampling
```

- **Host**: aplicación principal con el LLM (Claude Desktop, VS Code, Cursor)
- **Client**: conector dedicado dentro del Host · mantiene conexión 1:1 con cada server
- **Server**: programa ligero que expone capacidades hacia el client

### Las 4 primitivas y quién las controla

| Primitiva | Control | Función |
|-----------|---------|---------|
| **Tools** | Modelo decide cuándo invocar | Acciones ejecutables con efectos secundarios |
| **Resources** | Aplicación cliente decide cuándo leer | Datos de solo lectura (como GET endpoints) |
| **Prompts** | Usuario invoca explícitamente | Plantillas reutilizables para flujos estandarizados |
| **Sampling** | Server solicita al Host | Delegación de razonamiento LLM inversa |

Sampling ahora acepta definiciones de herramientas · permite que el server orqueste bucles agénticos usando el LLM del Host sin alojar su propio modelo.

---

## Server mínimo funcional en Python (FastMCP)

```python
# Instalar: pip install mcp

from mcp.server.fastmcp import FastMCP
import sys

mcp = FastMCP("MiServidorMCP")

@mcp.tool()
def sumar(a: int, b: int) -> int:
    """Suma dos números. Utiliza esta herramienta cuando necesites hacer cálculos de suma."""
    return a + b

@mcp.resource("info://estado-sistema")
def obtener_estado() -> str:
    """Devuelve el estado de salud actual del sistema."""
    return "Estado del sistema: ONLINE. Todos los servicios funcionan correctamente."

@mcp.prompt()
def prompt_resumen(texto_a_resumir: str) -> str:
    """Genera un prompt estructurado para pedirle al modelo que resuma un texto."""
    return f"Por favor, lee detenidamente el siguiente texto y crea un resumen en viñetas destacando los 3 puntos más importantes:\n\n{texto_a_resumir}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
```

FastMCP genera el JSON Schema automáticamente desde type hints y docstrings · no escribís diccionarios manuales.

**Regla crítica**: nunca uses `print()` con transporte stdio · corrompe JSON-RPC y desconecta el server. Todo log va a `stderr`:
```python
print("debug info", file=sys.stderr)
```

---

## Transportes: stdio vs HTTP/SSE vs Streamable HTTP

### stdio (local)
- Client spawna el server como proceso hijo en la misma máquina
- Comunicación vía stdin/stdout del SO
- Latencia ultrabaja · sin exposición de red
- Ideal para tools que acceden a filesystem local, DBs locales, terminal

```python
mcp.run(transport='stdio')
```

Configuración en Claude Desktop:
```json
{
  "mcpServers": {
    "mi-server": {
      "command": "uv",
      "args": ["run", "/ruta/absoluta/al/servidor.py"],
      "env": { "API_KEY": "secreto" }
    }
  }
}
```

### Streamable HTTP (remoto · recomendado)
- Reemplaza SSE tradicional · arquitectura **stateless real**
- Funciona detrás de load balancers y proxies sin romper sesiones
- Ideal para SaaS, multiusuario, escalabilidad horizontal

```python
mcp.run(transport='streamable-http')
```

Integración con FastAPI existente:
```python
from fastapi import FastAPI
from mcp.server.fastmcp import FastMCP

app = FastAPI()
mcp = FastMCP("MiServidorIntegrado")

app.mount("/mcp", mcp.streamable_http_app())
```

**Deprecación de SSE**: las arquitecturas iniciales con Server-Sent Events causaban problemas de conexiones caídas detrás de proxies · migrar a Streamable HTTP.

---

## JSON Schema para Tools

El `inputSchema` siempre es un objeto con properties y required:

### Esquema básico con validación enum
```json
{
  "type": "object",
  "properties": {
    "ciudad": {
      "type": "string",
      "description": "El nombre de la ciudad para buscar el clima."
    },
    "unidad": {
      "type": "string",
      "description": "La unidad de temperatura. Default: celsius.",
      "enum": ["celsius", "fahrenheit"]
    }
  },
  "required": ["ciudad"]
}
```

### Esquema complejo con arrays y objetos anidados
```json
{
  "type": "object",
  "properties": {
    "usuario_id": {
      "type": "integer",
      "minimum": 1
    },
    "etiquetas": {
      "type": "array",
      "maxItems": 5,
      "items": {
        "type": "string",
        "pattern": "^[a-z0-9_]+$"
      }
    },
    "configuracion_avanzada": {
      "type": "object",
      "properties": {
        "habilitar_notificaciones": { "type": "boolean" },
        "metadatos": {
          "type": "object",
          "additionalProperties": { "type": "string" }
        }
      },
      "required": ["habilitar_notificaciones"]
    }
  },
  "required": ["usuario_id", "etiquetas", "configuracion_avanzada"]
}
```

Con FastMCP no escribís esto manualmente · usás type hints de Python o modelos Pydantic.

---

## Autenticación y secretos

### Servidores locales (stdio)
- Credenciales vía **variables de entorno** en la config del client
- Para extensiones de escritorio: marcar campos como `"sensitive": true` en `manifest.json` → Claude Desktop usa Keychain/Credential Manager del OS

### Servidores remotos: OAuth 2.1 obligatorio
- Tokens como Bearer en header `Authorization` · prohibido en query params
- **PKCE obligatorio** (clientes públicos no guardan secretos)
- Verificador PKCE solo en memoria · nunca en localStorage

### Patrones recomendados

1. **Inyección runtime**: obtener secretos de AWS Secrets Manager/Vault al iniciar · no en Dockerfiles ni .env
2. **Scopes granulares**: `mcp:tool:{nombre}:{operación}` no `admin:*`
3. **Resource Indicators (RFC 8707)**: vincular tokens a URI específica del server
4. **Dynamic Client Registration (RFC 7591)**: cada agente obtiene client_id único
5. **Refresh tokens de un solo uso**: revocar toda la familia si se reutiliza

### Antipatrones críticos

- **Token Passthrough**: aceptar token y pasarlo a API upstream sin validar → elude auditorías, rompe trust boundaries
- **Implicit Grant**: devuelve tokens en URL → fugas en logs
- **Almacenar code_verifier**: debe eliminarse tras el intercambio
- **Omitir validación de state**: CSRF protection falsa
- **Hardcodear secretos**: ataque a supply chain si el server se expone

---

## Manejo de errores estructurados

### Retornar isError: true (no lanzar excepciones crudas)

```python
import sys
import asyncio
from mcp.server.fastmcp import FastMCP, Context
import mcp.types as types

mcp = FastMCP("ServidorResiliente")

@mcp.tool()
async def buscar_datos(query: str, ctx: Context) -> types.CallToolResult | str:
    """Busca datos externos. Si falla, el modelo debe usar otra estrategia."""
    
    await ctx.info(f"Iniciando búsqueda para: {query}")
    
    try:
        resultado = await asyncio.wait_for(simular_consulta(query), timeout=5.0)
        return f"Resultados: {resultado}"
        
    except asyncio.TimeoutError:
        print(f"[Timeout] Query '{query}' tardó más de 5s", file=sys.stderr)
        await ctx.error("Timeout excedido al contactar DB externa.")
        
        return types.CallToolResult(
            isError=True,
            content=[
                types.TextContent(
                    type="text",
                    text="Error: Búsqueda tardó demasiado. Reformulá la pregunta."
                )
            ]
        )
        
    except Exception as e:
        print(f"[Exception] Error inesperado: {str(e)}", file=sys.stderr)
        return types.CallToolResult(
            isError=True,
            content=[
                types.TextContent(type="text", text=f"Fallo interno: {str(e)}")
            ]
        )
```

El LLM lee estos errores y puede corregir su estrategia · no expongas stack traces ni credenciales.

### Logging seguro con Context

```python
await ctx.debug("mensaje debug")
await ctx.info("mensaje info")
await ctx.warning("mensaje warning")
await ctx.error("mensaje error")
```

Estos van estructurados al client · no contaminan stdio.

---

## Testing local: MCP Inspector

### Comandos concretos

```bash
# Universal vía NPX
npx @modelcontextprotocol/inspector npx tsx main.ts    # TypeScript
npx @modelcontextprotocol/inspector python main.py     # Python

# Python con UV
uv run mcp dev tu_servidor.py
```

Levanta interfaz web en puerto 6274 · conectás, ves Tools/Resources/Prompts, probás invocaciones con inputs custom y validás JSON output sin depender del razonamiento del LLM.

### Script de cliente programático

```python
# Para pruebas E2E automatizadas
await session.initialize()
await session.list_tools()
await session.call_tool("nombre_herramienta", arguments={"param": "valor"})
```

---

## Configuración en clientes

### Claude Desktop
- **macOS/Linux**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "mi-server": {
      "command": "uv",
      "args": ["run", "/ruta/absoluta/al/servidor.py"],
      "env": { "API_KEY": "secreto" }
    }
  }
}
```

**Reinicio obligatorio**: Cmd+Q en Mac · cerrar ventana no aplica cambios.

### VS Code
- **Proyecto**: `.vscode/mcp.json`
- **Global**: Cmd+Shift+P → "MCP: Open User Configuration"

```json
{
  "mcpServers": {
    "server-remoto": { "url": "https://mi-servidor.com/sse" }
  }
}
```

VS Code recarga automáticamente sin reiniciar.

### Claude Code (CLI)
- `.mcp.json` en raíz del proyecto
- O vía CLI: `claude mcp add <nombre> -- <comando>`

### Troubleshooting común

| Problema | Solución |
|----------|----------|
| Client se cuelga con npx | Agregar flag `-y`: `npx -y paquete-mcp` |
| Command not found | Usar ruta absoluta al ejecutable |
| Errores silenciosos | Verificar sintaxis JSON (sin trailing commas) |
| Tools no aparecen | Revisar `~/Library/Logs/Claude/mcp.log` y `mcp-server-NOMBRE.log` |
| Rutas relativas fallan | Siempre rutas absolutas |

---

## Distribución de servers

### Empaquetado local
- **npm/PyPI**: publicar y ejecutar con `npx -y paquete` o `uvx paquete`
- **MCP Bundles (.mcpb)**: formato portátil con `manifest.json` · compilar con `mcpb pack` · instalación one-click en Claude Desktop

### Servidores remotos: MCP Server Cards
Exponer metadatos en URL `.well-known` para que crawlers y registros descubran capacidades sin conexión viva.

### MCP Registry oficial
"npm para agentes" · clientes modernos instalan servers con un click. Directorios comunitarios: Smithery, Glama, PulseMCP, mcp.run.

---

## Patrones de producción documentados

### Bases de datos
Exponer herramientas de exploración de esquema + consultas protegidas (bloquear DROP, DELETE). Integraciones: PostgreSQL, MySQL, MongoDB, DynamoDB, Redshift, SQLite.

### APIs externas / SaaS
Orquestación multi-API: leer ticket → buscar código en GitHub → notificar Slack. Servers para GitHub, Slack, Salesforce, Google Drive.

### File systems
Navegación iterativa en lugar de cargar todo al contexto. OneDrive, SharePoint, Google Drive.

### Automatización de browsers
Playwright/Puppeteer MCP servers. `microsoft/playwright-mcp` usa **accessibility snapshots** en lugar de screenshots · le pasa al modelo representación semántica del DOM.

Consideraciones Playwright:
- **Lifecycle**: inicializar Browser en lifespan del server · no abrir/cerrar por tool
- **Timeouts**: límites estrictos en `page.goto()`, `wait_for_selector()` · capturar TimeoutError y retornar error estructurado
- **Sandboxing**: containerizar, limitar recursos, prevenir SSRF bloqueando URLs internas

### Patrón Gateway
Proxy centralizado que enruta tráfico MCP, centraliza auth (SSO), RBAC, audit logs, rate limits. Soluciones: Apigene, Webrix MCP Gateway.

---

## Lecciones aprendidas en producción

### Context Bloat
Volcar 43 herramientas satura el contexto antes de razonar. **Divulgación progresiva**: exponer 4-6 tools básicas · el agente descubre más bajo demanda.

### Raw JSON masivo
No tratar el server como wrapper de API. Filtrar, resumir, devolver solo lo necesario. O dejar que el agente escriba código que procese datos localmente antes de devolver resultado consolidado (reduce tokens hasta 98.7%).

### Autenticación faltante
41% de servers en producción sin auth. OAuth 2.1 + PKCE + Resource Indicators es el baseline.

### Stateful SSE
Conexiones rotas detrás de proxies. Migrar a Streamable HTTP stateless.

---

## Pitfalls y antipatrones

### Performance
- **Context Bloat**: demasiadas tools · usar progressive disclosure
- **Raw JSON**: devolver JSONs gigantes · filtrar server-side
- **Schemas complejos**: el LLM alucina parámetros · mantener simple

### Seguridad
- **Zero-Auth remoto**: 41% de servers expuestos
- **Token Passthrough**: no validar audience
- **Scope Bloat**: permisos comodín
- **SSRF**: no validar URLs que el browser navega

### Infra
- **print() en stdio**: corrompe JSON-RPC
- **Stateful SSE**: problemas de escalabilidad

---

## Long-running tasks

### Soporte async/await nativo

```python
@mcp.tool()
async def operacion_larga(datos: str, ctx: Context):
    await ctx.report_progress(progress=0, total=100, message="Iniciando...")
    # ... proceso ...
    await ctx.report_progress(progress=50, total=100, message="Mitad...")
```

### Cancellation
Client envía `CancelledNotification` · el server captura y hace cleanup. Desconexión temporal **no** cancela automáticamente.

### Streaming
Con Streamable HTTP el server puede emitir múltiples notificaciones y resultados parciales en tiempo real.

### Primitiva Tasks
Para operaciones muy largas: call-now, fetch-later. Patrón non-blocking para workflows background.

---

## Composición: server que consume otros servers

MCP permite que un server actúe también como client · encadenamiento de interacciones.

```
[Agente Investigación] (server) → actúa como client → [Server Filesystem]
                                                   → [Server Búsqueda Web]
```

FastMCP 2.0/3.0 incluye composición nativa para montar o hacer proxy de múltiples servers.

**Patrón Gateway Enterprise**: proxy centralizado que enruta, autentica, audita todo el tráfico MCP de la org.

---

## Observabilidad en producción

### Logs estructurados JSON
- Capturar: intentos auth, decisiones authz, tool invocada, agente, argumentos, resultado
- Enviar a SIEM para correlación

### Métricas y alertas

| Métrica | Indica |
|---------|--------|
| Tools no autorizadas (DENIED) | Prompt injection activo |
| Burst de invocaciones | Loop infinito o inyección |
| Sesiones anormalmente largas | Agente secuestrado |
| Picos de auth failures | Ataque de fuerza bruta |

### Herramientas
- **Prometheus**: Python MCP Production Server Kit
- **Gateways**: Apigene, Webrix, Portkey para dashboards centralizados
- **MCP Inspector**: debugging individual de traces

---

## Seguridad específica MCP

### Sandboxing
- Containers con límites de recursos
- Usuario non-root, filesystem read-only
- VS Code: `"sandboxEnabled": true` para servers locales

### Tool Poisoning
Atacante inyecta instrucciones en descripción de tools. Validar integridad de metadatos · monitorear cambios post-deploy.

### Sanitización
- Sanitizar inputs del client
- Sanitizar outputs antes de inyectar al contexto del modelo
- Datamarking para separar instrucciones de sistema vs contenido externo

### Human-in-the-Loop
Para tools destructivas: filtros de patrones + modelos de anomalías + confirmación humana obligatoria.

---

## Versionado del protocolo

Versionado por fecha: `2024-11-05`, `2025-03-26`, `2025-06-18`, `2025-11-25`.

Durante handshake se negocia versión. En HTTP incluir header:
```
MCP-Protocol-Version: 2025-06-18
```

### Roadmap 2026

1. **Transporte**: Streamable HTTP completamente stateless · MCP Server Cards para discovery
2. **Agent Communication**: Tasks con semánticas de retry y expiración
3. **Gobernanza**: modelo de delegación formal bajo Linux Foundation
4. **Enterprise**: SSO/SAML/OIDC, portabilidad de configs, audit trails estandarizados

En el horizonte: Triggers/Eventos (webhooks proactivos), streaming de resultados masivos.

### Future-proofing

1. Migrar a Streamable HTTP + OAuth 2.1
2. Diseñar stateless (estado en Redis/Postgres, no en memoria)
3. Usar SDKs alto nivel (FastMCP) que aíslan de cambios del protocolo
4. Preparar Server Cards para discovery
5. Explorar MCP Apps para interfaces interactivas (`ui://`)

---

## Roadmap de construcción: idea → deploy

### Fase 1: Setup
```bash
uv init .
uv add fastmcp
```

### Fase 2: Desarrollo
- Tools con `@mcp.tool()` y docstrings detallados
- Resources con `@mcp.resource()`
- Prompts con `@mcp.prompt()`
- Logging seguro a stderr o Context

### Fase 3: Seguridad (remotos)
- OAuth 2.1 + PKCE
- Scopes granulares
- Resource Indicators
- Dynamic Client Registration

### Fase 4: Testing
- MCP Inspector: `uv run mcp dev servidor.py`
- Integración local en Claude Desktop
- Rutas absolutas, reinicio completo

### Fase 5: Deploy
- Streamable HTTP para remotos
- Docker con user non-root, read-only filesystem
- Secrets de vault en runtime
- Railway/Render/Cloud Run/K8s

### Fase 6: Release
- MCP Server Cards
- Publicar en MCP Registry
- Directorios: Smithery, Glama, mcp.run

---

## Vacíos críticos identificados

1. **Implementación concreta de Resource Indicators**: el cuaderno menciona RFC 8707 pero no hay código de ejemplo para validar audience en el server
2. **Dynamic Client Registration**: mencionado como patrón pero sin flujo de código
3. **MCP Server Cards**: formato exacto del `.well-known` no especificado
4. **Tasks primitive**: API concreta para call-now/fetch-later no documentada
5. **MCP Apps**: estructura de `ui://` resources y sandboxing de iframe no detallada
