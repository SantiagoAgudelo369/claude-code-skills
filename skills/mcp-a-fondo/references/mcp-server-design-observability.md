---
name: knowledge-mcp-server-design-y-observability-y-tool-versioning
description: Knowledge profundo MCP server best practices · tool design patterns · resource lifecycle · testing · error handling retry · session state · backward compatibility · observability logging · MCP Streamable HTTP · production deployment · FastMCP Python · sintetizado notebook 9f6c7c00
  type: reference
  ingested: 2026-05-19
  tags: ['mcp', 'design', 'production', 'observability', 'knowledge']
---

# MCP server design + observability + tool versioning

> Síntesis escrita con Claude a partir de unas 90 fuentes públicas (videos técnicos y documentación) cargadas en un cuaderno de NotebookLM.

---
## Arquitectura y Patrones de Diseño de Herramientas (Tool Design Patterns)

En el ecosistema del Model Context Protocol (MCP), las herramientas (Tools) 
representan la capacidad de los modelos de lenguaje (LLMs) para ejecutar 
acciones con efectos secundarios (side-effects) en sistemas externos, a 
diferencia de los Recursos (Resources) que son exclusivamente para exponer datos
[1]. Un principio arquitectónico fundamental en el diseño de servidores MCP es 
el Principio de Responsabilidad Única (Single Responsibility Principle): cada 
servidor MCP debe tener un propósito claro y bien definido para maximizar su 
mantenibilidad y escalabilidad [2].

Bajo el framework FastMCP en Python, el diseño de herramientas se beneficia 
enormemente del tipado estático y del "Structured Output". Por defecto, si las 
anotaciones de tipo de una función son compatibles, la herramienta devolverá 
resultados estructurados que el LLM puede procesar determinísticamente [3]. Para
patrones de diseño avanzados, se recomienda devolver explícitamente el objeto 
`CallToolResult` cuando se requiere control total sobre la respuesta, incluyendo
el campo `_meta` para pasar datos a las aplicaciones cliente sin exponerlos 
directamente al modelo [4].

**Ejemplo de Patrón de Herramienta con FastMCP y CallToolResult:**

```python
from mcp.server.fastmcp import FastMCP, Context
from mcp.types import CallToolResult, TextContent

mcp = FastMCP("ProductionToolServer")

@mcp.tool()
async def procesar_transaccion(transaction_id: str, ctx: Context) -> 
CallToolResult:
    """Procesa una transacción financiera en el sistema core."""
    await ctx.info(f"Iniciando procesamiento de {transaction_id}")
    
    # Lógica de negocio simulada
    status = "success"
    
    # El campo _meta es invisible para el LLM pero útil para el cliente MCP
    return CallToolResult(
        content=[TextContent(type="text", text=f"Transacción {transaction_id} 
procesada.")],
        _meta={"internal_audit_id": "AUD-99281", "latency_ms": 42}
    )
```

## Ciclo de Vida de Recursos (Resource Lifecycle)

Los Recursos (Resources) en MCP son controlados por la aplicación cliente (no 
por el modelo) y sirven para inyectar datos de contexto en los prompts de manera
determinista [5, 6]. La gestión eficiente del ciclo de vida de los recursos es 
vital en producción, especialmente cuando se conectan a bases de datos o APIs 
externas.

FastMCP expone una API de `lifespan` que permite inicializar recursos pesados 
(como pools de conexiones a bases de datos o servicios compartidos) durante el 
arranque del servidor y destruirlos limpiamente durante el apagado [7, 8]. Estos
recursos inicializados se acceden en tiempo de ejecución a través de 
`ctx.request_context.lifespan_context` [7].

Además, el ciclo de vida de un recurso puede ser dinámico. Los servidores MCP 
pueden implementar notificaciones proactivas para informar a los clientes cuando
un recurso ha cambiado, utilizando el método `await 
ctx.session.send_resource_updated(uri)` o indicando que la lista completa de 
recursos ha mutado con `await ctx.session.send_resource_list_changed()` [9]. 
Esto permite arquitecturas reactivas donde la aplicación cliente actualiza su 
estado interno o notifica al usuario sin necesidad de realizar un "polling" 
constante [10].

## Testing y Validación de Servidores MCP (MCP Server Testing)

Una estrategia de pruebas de múltiples capas (Multi-Layer Testing Approach) es 
un requerimiento crítico en producción, debiendo cubrir tanto pruebas unitarias 
de las funciones subyacentes como pruebas de integración a nivel del protocolo 
MCP [11].

Para el testing manual, visual y de integración, el estándar de la industria es 
el **MCP Inspector** (`npx @modelcontextprotocol/inspector`) [12, 13]. Esta 
herramienta actúa como un puente de protocolo y cliente web, permitiendo probar 
servidores sobre flujos `stdio`, `SSE` o `Streamable HTTP` [12]. El inspector 
provee dos modos operativos:
1. **UI Mode**: Una interfaz gráfica en el puerto 6274 ideal para pruebas 
interactivas, exploración de recursos y depuración de prompts con visualización 
de JSON en tiempo real [14, 15].
2. **CLI Mode**: Un modo de línea de comandos para iteraciones rápidas y 
scripting automatizado, perfecto para pipelines de CI/CD (Integración y Entrega 
Continua) [15, 16].

A nivel de resiliencia, es una mejor práctica aplicar Ingeniería del Caos (Chaos
Engineering) para evaluar la recuperación del servidor ante condiciones de falla
inducida [11].

## Manejo de Errores y Estrategias de Retry (Error handling retry)

El diseño "Fail-Safe" exige que los servidores MCP se degraden elegantemente 
ante condiciones de error [17]. A nivel del protocolo HTTP, si un servidor no 
puede procesar un input JSON-RPC válido, debe retornar un código HTTP de error 
(ej. `400 Bad Request`) acompañado opcionalmente por un objeto de error JSON-RPC
sin el campo `id` [18]. Si el procesamiento es aceptado asíncronamente 
(particularmente en notificaciones o respuestas), el servidor debe retornar `202
Accepted` sin cuerpo de respuesta [18].

Las estrategias de "Retry" deben lidiar con la inestabilidad inherente de las 
redes. En el transporte MCP, una desconexión de red no debe interpretarse jamás 
como que el cliente ha cancelado su petición [18]. Para cancelar explícitamente,
el cliente debe emitir un `CancelledNotification` estándar [18]. 

Para prevenir la pérdida de mensajes y soportar retrys consistentes, los 
servidores pueden hacer que sus flujos sean reanudables (resumables) adjuntando 
un campo `id` a los eventos (siguiendo el estándar Server-Sent Events). Si la 
conexión se rompe, el cliente realiza un HTTP GET con la cabecera 
`Last-Event-ID`, permitiendo al servidor retransmitir exclusivamente los 
mensajes posteriores a ese cursor dentro del stream afectado [19].

## Gestión de Sesiones (Session management)

La gestión de sesiones en MCP establece interacciones lógicamente relacionadas 
entre un cliente y un servidor, partiendo desde la fase de inicialización [20]. 

En transportes como Streamable HTTP, el servidor puede asignar un identificador 
de sesión único y criptográficamente seguro (como un UUID o JWT de caracteres 
ASCII visibles) a través de la cabecera HTTP `Mcp-Session-Id` en la respuesta de
inicialización [20]. Todo request subsecuente emitido por el cliente debe 
incluir imperativamente esta cabecera `Mcp-Session-Id` [20]. Si un request 
carece de ella, el servidor responderá con `400 Bad Request` [20].

El ciclo de vida de la sesión puede ser terminado por el servidor en cualquier 
momento; a partir de entonces, devolverá `404 Not Found` para cualquier petición
con ese ID expirado, forzando al cliente a iniciar un nuevo `InitializeRequest` 
sin sesión [20]. Inversamente, los clientes pueden enviar un `HTTP DELETE` al 
endpoint del servidor con el `Mcp-Session-Id` para finalizar la sesión cuando el
usuario abandona la aplicación [20].

Dentro de Python, la sesión subyacente es accesible mediante `ctx.session`, lo 
que permite un control granular de la comunicación, como invocar `await 
ctx.session.send_progress_notification(token, progress, total, message)` para 
emitir telemetría de procesos de larga duración [9].

## Compatibilidad Hacia Atrás y Versionado (Backward compatibility versioning)

El versionado en MCP es fundamental para mantener a flote ecosistemas de 
clientes y servidores que se actualizan a diferentes ritmos. El protocolo MCP 
adopta un versionado basado en fechas (formato `YYYY-MM-DD`) [21, 22]. 

En el transporte HTTP, los clientes deben inyectar la cabecera 
`MCP-Protocol-Version` (por ejemplo, `MCP-Protocol-Version: 2025-06-18`) en 
todas las peticiones posteriores a la inicialización [22]. Si el servidor recibe
una versión no soportada o inválida, debe fallar con `400 Bad Request` [22]. 
Para mantener la compatibilidad hacia atrás si se omite esta cabecera, el 
servidor debería asumir la versión base `2025-03-26` [22].

La transición del antiguo transporte `HTTP+SSE` (versión 2024-11-05) al moderno 
`Streamable HTTP` se maneja mediante una negociación de endpoints. Para soportar
clientes legados, el servidor debe continuar alojando los antiguos endpoints 
POST y SSE junto al nuevo endpoint unificado de MCP [23]. Del lado del cliente, 
se debe intentar emitir un `InitializeRequest` vía POST; si esto arroja un `404 
Not Found` o `405 Method Not Allowed`, el cliente aplica "fallback", emitiendo 
un GET para abrir el antiguo flujo SSE [24].

A nivel de paquete, los servidores (implementados en Python o NPM) utilizan 
versionamiento semántico tradicional, y se proyecta que el MCP Registry 
consolide un servicio de metadatos centralizado para descubrir y versionar de 
forma segura estas integraciones (similar a Artifactory) [25-27].

## Observabilidad: Logging y Métricas (Observability logging metrics)

La observabilidad profunda es no-negociable al migrar pruebas de concepto a 
infraestructuras MCP de grado de producción [17]. 

**Logging**: FastMCP simplifica el registro de auditoría exponiendo rutinas 
asincrónicas en el objeto `Context`. Los desarrolladores pueden instrumentar su 
código invocando `await ctx.debug()`, `await ctx.info()`, `await ctx.warning()`,
o `await ctx.error()` [28]. Para escenarios que requieren envío estructurado 
directo al cliente, se puede usar la API de bajo nivel `await 
ctx.session.send_log_message(level, data, logger)` [9]. Es una mejor práctica 
que el servidor gestione su propia lógica de reintentos (retry) en lugar del 
cliente, instrumentando cada intento fallido en estos logs [29].

**Métricas y KPIs**: El benchmark de rendimiento para operaciones en producción 
dicta que un servidor MCP debe aspirar a las siguientes métricas clave (KPIs):
*   **Throughput (Rendimiento)**: Mayor a 1000 requests/segundo por instancia 
[11].
*   **Latencia (Latency)**: Percentil 95 (P95) menor a 100ms para operaciones 
simples, y Percentil 99 (P99) inferior a 500ms en flujos complejos [11].
*   **Tasa de Error (Error Rate)**: Inferior al 0.1% en condiciones nominales de
carga [11].
*   **Disponibilidad (Availability)**: Mayor al 99.9% de uptime [11].

## Implementación de MCP Streamable HTTP (MCP Streamable HTTP implementation)

El transporte `Streamable HTTP` reemplaza al protocolo `HTTP+SSE` y está 
diseñado como la arquitectura preferida para despliegues en producción gracias a
su alta escalabilidad [30, 31]. Bajo este paradigma, el servidor expone un único
endpoint (por ejemplo, `https://api.empresa.com/mcp`) que debe soportar 
mandatoriamente tanto peticiones `POST` (para que el cliente envíe mensajes 
JSON-RPC) como `GET` (para abrir un flujo de eventos enviado por el servidor) 
[18, 30].

En el ecosistema Python, FastMCP facilita el montaje de estos servidores sobre 
aplicaciones ASGI existentes (como Starlette o FastAPI) mediante el método 
`streamable_http_app` [32]. 

**Ejemplo de Implementación Streamable HTTP con FastMCP:**

```python
from fastapi import FastAPI
from mcp.server.fastmcp import FastMCP

# Configuración óptima para producción con HTTP stateless
mcp = FastMCP("CloudService", stateless_http=True, json_response=True)

@mcp.tool()
def verificar_salud() -> str:
    return "Sistemas nominales"

app = FastAPI(title="Servidor MCP en Producción")

# Montaje del servidor MCP sobre la ruta /mcp
app.mount("/mcp", mcp.streamable_http_app())

# Uvicorn o Gunicorn pueden servir esta aplicación ASGI
```

Esta implementación soporta modos "stateless" (sin estado), lo que habilita 
balanceo de carga sin persistencia de sesión ("sticky sessions") y permite 
escalar los nodos en infraestructuras de Kubernetes sin cuellos de botella [31].

## Despliegue en Producción (Production deployment)

Desplegar servidores MCP en producción demanda un modelo de seguridad estricto 
conocido como "Defensa en Profundidad" (Defense in Depth) [33]. Esto abarca 
capas de seguridad de red, autenticación fuerte (identidad), controles 
granulares de autorización y sanitización de inputs (schemas) [33].

Un vector de ataque altamente peligroso es el "DNS Rebinding". Para mitigarlo, 
es un requisito absoluto que el servidor MCP valide exhaustivamente la cabecera 
`Origin` en todas las conexiones entrantes [34]. Asimismo, si se ejecuta 
localmente, el servidor debe enlazarse (bind) estrictamente a la interfaz 

La autenticación para servidores remotos suele apoyarse en `OAuth 2.1`. El SDK 
de Python soporta esta arquitectura donde el servidor MCP actúa como un 
"Resource Server" validando tokens delegados por un "Authorization Server", 
mitigando el acceso abusivo a las herramientas implementando el protocolo 
`TokenVerifier` [36, 37].

Finalmente, los despliegues de producción deben apostar por la arquitectura 
"Zero-Downtime" combinada con "Health Checks" perimetrales que alimenten un 
Service Discovery confiable [11, 17].

## Delegación y Sampling (Sampling delegation)

Una de las capacidades más subutilizadas y avanzadas del protocolo MCP es el 
**Sampling** [38]. Frecuentemente, el servidor MCP realiza transformaciones de 
datos o flujos de trabajo pero carece intrínsecamente de inteligencia (el LLM 
vive en la capa de la aplicación cliente) [38, 39]. Mediante el Sampling, el 
servidor MCP delega peticiones de inferencia hacia el cliente [38, 39].

Esto significa que el servidor invoca al modelo administrado por el cliente 
pidiendo completaciones de texto, pudiendo especificar parámetros como 
`max_tokens`, `system prompt` y preferencias del modelo [39]. La ventaja 
arquitectónica es abismal: el cliente retiene el control de los costos de la API
del LLM, aplica límites de tasa (rate limits) y centraliza la privacidad de los 
datos, mientras que el servidor puede orquestar flujos cognitivos sin pagar por 
su propio LLM [39-41].

**Implementación de Sampling en Python:**
```python
@mcp.tool()
async def generar_reporte_inteligente(datos_crudos: str, ctx: Context) -> str:
    # El servidor MCP no tiene LLM propio. Delega el cómputo al cliente.
    response = await ctx.session.create_message(
        messages=[{"role": "user", "content": f"Resume esto: {datos_crudos}"}],
        max_tokens=500
    )
    return f"Resumen generado por tu LLM: {response.content}"
```

## Gotchas y Consideraciones Críticas

Al construir ecosistemas MCP complejos, existen varias trampas operacionales 
(*gotchas*) documentadas por ingenieros de resiliencia:

1. **La Trampa de los Encabezados CORS (Mcp-Session-Id)**: En despliegues sobre 
`Streamable HTTP` consumidos por clientes basados en navegador web, si no 
configuras explícitamente las políticas CORS (Cross-Origin Resource Sharing) 
para exponer el encabezado `Mcp-Session-Id`, el navegador del cliente lo 
bloqueará. El cliente web será incapaz de leer el ID de la respuesta de 
inicialización, resultando en fallos catastróficos de sesión y denegación de 
servicio de los `tools` [42].
2. **Confusión de Timeouts (Timeouts Mismatch)**: La variable 
`MCP_SERVER_REQUEST_TIMEOUT` en herramientas como Inspector define cuándo el 
cliente corta la solicitud, independientemente de los tiempos de espera del 
servidor [43]. Si desarrollas una herramienta de larga duración (por ejemplo, 
scraping profundo) que demora 10 minutos, pero el cliente tiene un timeout 
configurado en 30 segundos, tu cliente arrojará error aunque el servidor 
complete la tarea [44]. Las herramientas de larga ejecución deben emitir 
reportes de progreso (`ctx.report_progress()`) para mantener la sesión viva y 
transparentar el estado [28, 43].
3. **Omisión de Valores por Defecto (Default Values en Schemas)**: En las 
elicitaciones (solicitudes interactivas donde la herramienta interrumpe la 
ejecución para pedirle más datos al usuario humano), los esquemas JSON de 
FastMCP soportan valores por defecto [45]. Si el diseñador del servidor omite 
declarar los esquemas adecuadamente o ignora estos valores en parámetros 
opcionales, el cliente podría inyectar cadenas vacías o valores nulos, quebrando
la validación de negocio subyacente y estresando inútilmente el pipeline del LLM
al forzar un bucle de corrección de errores por parte del agente [46]. 
4. **Fuga de Excepciones del Servidor a la Aplicación**: Los desarrolladores a 
menudo lanzan excepciones crudas en el servidor. Debido a la serialización 
JSON-RPC, esto puede presentarse como un inmanejable error opaco del lado del 
cliente. Se debe priorizar envolver la ejecución de las herramientas en bloques 
`try/except` que devuelvan al agente del LLM una respuesta textual explicando 
por qué falló la herramienta, de manera que el agente cognitivo ("augmented 
LLM") pueda decidir autónomamente modificar los parámetros y reintentar [17, 29,
47].

---

## Cross-links

- `principios-MOC` · reglas duras
- `knowledge-MOC` · catálogo knowledge
- `feedback-meta-errores-sesion-2026-05-18` · errores que este knowledge previene
