---
name: whatsapp-plantillas-utility-vs-marketing
description: "Usar al crear, editar o auditar plantillas de WhatsApp Business (Meta): cómo decidir entre UTILITY y MARKETING, qué palabras hacen que Meta la recategorice, el tope de plantillas de marketing por usuario, el error 131049, cómo cambiar el texto de una plantilla que ya envía y cuándo se puede mandar audio."
---

# Plantillas de WhatsApp: UTILITY o MARKETING

## Por qué importa

- **Tope de MARKETING: 2 plantillas por usuario cada 24 h, sumando todas las empresas que le escriben.** Si esa
  persona ya recibió 2 de otras marcas, la tuya falla con `131049` aunque esté bien hecha.
- **UTILITY y AUTHENTICATION no cuentan para ese tope.** Llegan siempre.
- Un mensaje transaccional puesto en MARKETING es una lotería: a veces llega y a veces no.

## Reglas de Meta

- **UTILITY:** aviso factual ligado a algo que la persona ya hizo (cita agendada, pago, trámite). Sin promoción y sin
  llamado de venta.
- **MARKETING:** promoción, seguimiento de nutrición, reactivación, captación, invitar a agendar algo nuevo.
- Desde abril de 2025 Meta **recategoriza sola** lo promocional enviado como UTILITY y lo pasa a MARKETING, sin aviso
  para quien reincide.

Regla de bolsillo: si el mensaje habla de algo que la persona **ya hizo o ya agendó**, es UTILITY. Si la **invita a
hacer algo nuevo**, es MARKETING.

| tipo de mensaje | categoría |
|---|---|
| confirmación de cita o reunión | UTILITY |
| recordatorio de una cita agendada | UTILITY |
| cancelación o reagendamiento | UTILITY |
| actualización de un trámite o pedido | UTILITY |
| primer mensaje después de un formulario | Meta tiende a MARKETING; puede pasar como UTILITY si es factual y sin venta |
| "aún no agendaste", caso de éxito, último aviso | MARKETING |

## Cómo se logra la aprobación como UTILITY

Agendar sí es un ancla válida de UTILITY. Lo que la tumba es el texto.

- **Cualquiera de estas cosas la vuelve MARKETING:** gratis, oferta, descuento, exclusivo, limitado; llamados
  persuasivos ("compra ya", "empieza ya", "descúbrelo"); emojis; signos de exclamación; tono cálido; beneficios de
  venta; contenido mezclado.
- **Lo que la deja en UTILITY:** un ancla transaccional ("tu solicitud", la cita, el pago), personalización concreta,
  tono neutro y un botón que describe la acción, como "Agendar sesión".

Ejemplo aprobado como UTILITY:

- Encabezado: `Recibimos tu solicitud, {{1}}`
- Cuerpo: `Hola {{1}}, registramos tu solicitud de revisión y la asignamos al equipo. Para continuar, selecciona el
  horario de tu sesión de 30 minutos. Si tienes alguna consulta, responde a este mensaje.`
- Pie: el nombre de la empresa que envía.
- Botón de URL: `Agendar sesión`.

Una plantilla aprobada **no se puede recategorizar**: se crea una nueva con `category=UTILITY`. Si Meta la pasa a
MARKETING, se apela en los 45 días siguientes (WhatsApp Manager, Business Support Home, Request Review).

Referencia completa con las fuentes oficiales: `references/hsm-utility-vs-marketing-categorization.md`.

## Si no llega y la categoría está bien

El problema está en otra parte: revisar qué hace el flujo cuando el mensaje sale como no entregado (que la persona no
se pierda) y la verificación del negocio en Meta, que define el nivel de envío y la entregabilidad.

## Cambiar el texto de una plantilla que ya envía

Dos límites medidos:

1. Al editarla, los envíos quedan `failed` (#132001) hasta que Meta aprueba la edición.
2. Meta permite **una edición por plantilla cada 24 horas** (error 422, subcódigo 2388124).

Por eso el método es: crear una plantilla nueva con el texto nuevo, esperar a que salga `APPROVED` en la Graph API y
recién entonces cambiar los envíos para que usen la nueva. La vieja sigue enviando mientras tanto.

## Audio por WhatsApp

- El audio solo sale con la **ventana de servicio de 24 h abierta**, y la abre un mensaje **entrante** de la persona.
  Fuera de ella: `131047`.
- Una plantilla no admite encabezado de AUDIO (sí TEXT, IMAGE, VIDEO, GIF, DOCUMENT y LOCATION).
- Mandar una plantilla **no reabre** la ventana.
- Tocar un **botón** de una plantilla sí la abre: el toque cuenta como mensaje de la persona. Justo después de
  "Sí, ahí estaré" cabe un audio.
- Fuera de la ventana, la voz puede viajar como **encabezado de VIDEO**: un MP4 con una imagen fija y la locución
  (H.264 y AAC, hasta 16 MB).
- Para que se vea como nota de voz (burbuja con micrófono): ogg/opus, mono, menos de 512 KB. El audio no admite pie
  de texto. Dentro de la ventana el multimedia es gratis.
