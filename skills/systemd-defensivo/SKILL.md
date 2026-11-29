---
name: systemd-defensivo
description: "Usar al crear o cambiar servicios y timers de systemd: OnCalendar, Persistent, RandomizedDelaySec, systemd frente a cron, vigilantes que reviven el proceso, OnFailure, dependencias y límites de recursos con cgroups v2. Trae los tropiezos que tumbaron servicios en producción."
---

# systemd defensivo

## Cuándo usarla

- Crear un `.service` o un `.timer`.
- Pasar un cron a timer.
- Un servicio que se cae en bucle.
- Limitar memoria o CPU por servicio.
- Montar un vigilante que reviva el proceso si se cuelga.

Referencia completa: `references/systemd-defensive-design.md`.

## Reglas

1. Lo propio va en `/etc/systemd/system/`, nunca en `/lib/systemd/system/`.
2. `Restart=on-failure` con `RestartSec=5s` como mínimo en producción.
3. `StartLimitBurst=5` y `StartLimitIntervalSec=60s` para que una caída en bucle no sea infinita.
4. `WatchdogSec=30s` con `sd_notify` para que systemd reviva un proceso colgado.
5. `OnFailure=alerta@%i.service` para avisar cuando algo falla.
6. Timer antes que cron: con `Persistent=true` corre lo que se perdió mientras la máquina estaba apagada.
7. `RandomizedDelaySec=30s` para que muchos timers no arranquen en el mismo segundo.
8. Límites: `MemoryMax=512M`, `CPUQuota=80%`, `TasksMax=100`.
9. `After=network-online.target` con `Wants=network-online.target` para servicios que hablan por red.
10. `Type=notify` con `NotifyAccess=main` cuando el proceso avisa que ya arrancó.

## Tropiezos que tumbaron servicios

1. **`%` en `ExecStart` es un especificador de systemd.** Un `python -c "print('%d subs' % len(r))"` en línea hace que
   systemd expanda `%d` (el directorio de credenciales) y el comando llega roto: `TypeError: not all arguments
   converted during string formatting`. El servicio murió así en cada corrida. Escapar con `%%` o, mejor, sacar el
   código a un archivo. Regla: cero `%` en comandos en línea de una unit.
2. **Un servicio escrito no es un servicio corriendo.** Un timer estuvo dos semanas `inactive` sin que nadie lo
   notara. Todo despliegue cierra con tres pruebas: `systemctl is-enabled <unit>`, que aparezca en
   `systemctl list-timers` con próxima ejecución, y una corrida real (`start` y `journalctl -n5`) con la salida
   esperada.
3. **Un servicio apagado puede estar apagado a propósito.** Antes de `enable` a algo `disabled`, buscar por qué
   (notas, historial, quien lo apagó). Encender uno que se había apagado por orden explícita fue una violación de
   esa orden, aunque se revirtió en minutos.
4. **Validar el `.py` antes de escribirlo** (`ast.parse` o `py_compile`). Un parche con sangría mala dejó un proceso
   roto en producción con el timer ya armado.
5. **Que un guardia salte en silencio no es detectar el fallo.** Un guardia que hace "salto limpio" cuando falta un
   token (correcto para no dañar datos) deja el servicio mudo por semanas. Todo guardia así avisa después de N fallos
   seguidos.
6. **Un script que termina en `|| true` esconde sus errores.** Los fallos solo se ven en
   `journalctl -u <unit>.service`.
