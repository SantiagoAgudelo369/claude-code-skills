# Plantillas de WhatsApp: reglas de categoría de Meta

## Por qué importa

- El tope de MARKETING es de 2 plantillas por usuario cada 24 horas, y son 2 en total entre todas las empresas que le
  escriben: el límite se cuenta por usuario. Si la persona ya recibió 2 de otros, la tuya falla con `131049`.
- UTILITY y AUTHENTICATION no cuentan para ese tope.
- Un mensaje transaccional (el primer mensaje después de un formulario, una confirmación) puesto como MARKETING entra
  en esa lotería: a escala se pierden contactos que ya se pagaron con publicidad.

## Reglas oficiales

- **UTILITY:** actualización factual y neutral ligada a algo que la persona ya inició (pedido, pago, cita,
  suscripción, trámite, alerta de seguridad). Sin lenguaje promocional y sin llamado de venta.
- **MARKETING:** promociona productos o servicios, recordación de marca, nutrición, reactivación, captación, ofertas,
  invitaciones a agendar algo nuevo.
- **AUTHENTICATION:** códigos de un solo uso.
- **Abril de 2025:** Meta recategoriza sola. Si se manda como UTILITY algo que es MARKETING, lo aprueba como
  MARKETING y lo cobra como tal. Desde el 16 de abril, sin aviso de 24 horas para quien reincide.
- **Julio de 2025:** las encuestas genéricas son marketing (salvo que estén ligadas a una transacción concreta); los
  avisos de seguridad son utility.

## Mapa por tipo de mensaje

| mensaje | categoría | por qué |
|---|---|---|
| confirmación de una cita ya agendada | UTILITY | confirma una transacción |
| recordatorio 24 h antes de una cita agendada | UTILITY | la cita existe |
| cita duplicada resuelta, cancelación, reagendamiento | UTILITY | gestión de una cita de la persona |
| notas de la cita, avance de un trámite | UTILITY | actualización factual |
| primer mensaje después del formulario | MARKETING si invita a agendar con tono de venta; UTILITY si es factual | Meta tiende a leerlo como captación |
| "aún no agendaste" | MARKETING | empuja a agendar |
| caso de éxito | MARKETING | promocional |
| último aviso, reactivación | MARKETING | reactivación |

## La fórmula que pasó como UTILITY

Agendar es un ancla transaccional válida. El problema siempre fue el texto.

**Cualquiera de estas cosas la vuelve MARKETING (una sola contamina toda la plantilla):**

- Palabras de promoción: gratis, oferta, descuento, exclusivo, limitado, especial, promo, ahorra.
- Llamados persuasivos: "compra ya", "empieza ya", "descúbrelo", "conoce más", "aprovecha".
- Tono cálido, emojis, signos de exclamación, urgencia ("no dejes pasar").
- Contenido mezclado: una gota de promoción en una transaccional la vuelve marketing.
- Reenganche ("te extrañamos") y beneficios de venta ("en esa sesión te dice...").

**Lo que pide UTILITY:**

1. Un ancla transaccional que responda a una acción de la persona: inscripción, compra, pago, cita, suscripción,
   "tu solicitud".
2. Personalización concreta, más allá del nombre: fecha, número, monto, hora.
3. Tono neutro y funcional, y un botón que describe la acción ("Agendar sesión").

Ejemplo que Meta aceptó como UTILITY:

- Encabezado: `Recibimos tu solicitud, {{1}}`
- Cuerpo: `Hola {{1}}, registramos tu solicitud de revisión y la asignamos al equipo. Para continuar, selecciona el
  horario de tu sesión de 30 minutos. Si tienes alguna consulta, responde a este mensaje.`
- Pie: el nombre de quien envía.
- Botón de URL: `Agendar sesión`.

Antes, como MARKETING: "El último paso es agendar 30 min GRATIS... en esa sesión te dice si calificas 👇".
Después, como UTILITY: "Registramos tu solicitud... selecciona el horario de tu sesión de 30 minutos."

## Crear y apelar

- Una plantilla aprobada no se puede recategorizar: se crea una nueva con `category=UTILITY`, con
  `parameterFormat=POSITIONAL`, sus componentes (HEADER, BODY, FOOTER y BUTTONS) y los ejemplos. Meta la revisa en
  24 a 48 horas.
- Si Meta la pasa a MARKETING: apelar en los 45 días siguientes desde WhatsApp Manager, "Review category updates" en
  Business Support Home, seleccionar la plantilla y Request Review. Si era utility de verdad, la revierte.
- Al cambiar los envíos a la plantilla nueva, la nueva debe tener los mismos parámetros posicionales en el mismo
  orden que la vieja.

## Fuentes

- [Template categorization, Meta for Developers](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-categorization)
- [New template guidelines, Meta](https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines/)
- [Per-user marketing template limits, Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/marketing-templates/per-user-limits/)
- [WhatsApp messaging limits, Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits)
- [Cómo reclasificar de Marketing a Utility, turn.io](https://learn.turn.io/l/en/article/hih36ejoqy-how-to-get-your-whats-app-template-reclassified-from-marketing-to-utility)
