---
name: knowledge-systemd-timers-y-services-defensivos
description: Knowledge defensive design systemd · OnCalendar · Persistent · RandomizedDelaySec · vs cron · self-heal watchdog · OnFailure · dependency management · resource limits
  type: reference
  ingested: 2026-05-19
  tags: ['systemd', 'linux', 'ops', 'production', 'knowledge']
---

# Systemd timers + services defensivos · self-healing · production reliability

> Síntesis escrita con Claude a partir de unas 90 fuentes públicas (videos técnicos y documentación) cargadas en un cuaderno de NotebookLM.

---
La arquitectura de systemd transformó el ecosistema Linux al reemplazar el 
modelo secuencial y bloqueante de SysVinit por un gestor de dependencias basado 
en grafos, capaz de paralelizar la inicialización del sistema y encapsular 
procesos dentro de *cgroups v2* [1, 2]. En este ecosistema, cualquier recurso 
(servicios, sockets, temporizadores, puntos de montaje) se abstrae bajo el 
concepto de **Unit** [3]. 

A nivel jerárquico, systemd procesa los unit files basándose en sus rutas de 
carga. El directorio `/lib/systemd/system/` (o `/usr/lib/systemd/system/`) es 
exclusivo para los archivos proveídos por los paquetes del vendor y **jamás** 
debe editarse directamente, ya que las actualizaciones sobreescribirán los 
cambios [4]. En su lugar, toda configuración o personalización en producción 
debe alojarse en `/etc/systemd/system/`, el cual posee la máxima prioridad y 
prevalece ante cualquier otra ruta [4, 5]. Una tercera ruta, 
`/run/systemd/system/`, se reserva para unidades transitorias generadas en 
tiempo de ejecución cuya persistencia desaparece al reiniciar [4].

## Unit File Structure y Dependency Management

Todo unit file se estructura bajo un formato declarativo tipo INI con secciones 
estrictamente sensibles a mayúsculas [6]. El bloque `[Unit]` define la metadata 
y el ruteo del grafo de dependencias, `[Service]` dictamina el ciclo de vida del
proceso y los límites de hardware, mientras que `[Install]` controla el 
comportamiento durante el arranque [7].

La robustez de un servicio en producción recae en cómo se orquestan sus 
dependencias usando las primitivas de systemd:
*   **Requires=**: Establece una dependencia estricta (hard dependency). Si el 
unit listado falla o no puede iniciar, el servicio actual abortará su activación
inmediatamente [8, 9].
*   **Wants=**: Es la alternativa recomendada (soft dependency). systemd 
intentará levantar los servicios listados en paralelo, pero si alguno falla o no
existe, el servicio principal continuará su ejecución sin inmutarse [5, 8, 9].
*   **BindsTo=**: Es el nivel de acoplamiento más agresivo. Funciona igual que 
`Requires=`, pero añade una condición de terminación cruzada: si el servicio 
objetivo se detiene, se cae por un error o es aniquilado por el *OOM Killer*, el
servicio actual será forzado a detenerse [8, 9].
*   **Before= / After=**: A diferencia de los anteriores, estos parámetros 
**no** activan unidades. Únicamente controlan el orden cronológico. Por ejemplo,
`After=network.target` garantiza que el demonio no inicie hasta que el stack de 
red esté inicializado, pero no fuerza a que la red se levante [8, 9].

## Service Reliability: Ciclo de Vida y Tipos de Ejecución

El parámetro `Type=` dentro de la sección `[Service]` le comunica a systemd el 
mecanismo interno por el cual el demonio notificará que está listo para recibir 
tráfico:
*   `Type=simple`: (Default). systemd considera que el servicio está activo 
inmediatamente después de efectuar el `fork()`. Es extremadamente rápido, pero 
peligroso en dependencias críticas porque enmascara fallos: si el binario no 
existe o el usuario no tiene permisos, el comando `systemctl start` reportará 
éxito temporalmente a pesar de que el subsiguiente `execve()` falle internamente
[10, 11].
*   `Type=exec`: Corrige la deficiencia de `simple`. systemd bloquea el inicio 
de los servicios dependientes hasta que la llamada `execve()` concluye con 
éxito. Es el estándar recomendado para demonios de larga duración que no 
soportan notificación nativa [11, 12].
*   `Type=oneshot`: Diseñado para scripts efímeros, migraciones de base de datos
o limpiezas [10]. Es el único tipo que permite declarar múltiples `ExecStart=` 
consecutivos. Si se combina con `RemainAfterExit=yes`, systemd lo registrará 
como "activo" perpetuamente tras su finalización, un patrón útil para cargar 
reglas de firewall [13, 14].
*   `Type=notify`: El grado máximo de confiabilidad. El proceso debe invocar la 
función `sd_notify("READY=1")` hacia el socket nativo de systemd una vez que 
haya completado sus rutinas de inicialización internas (ej. montar caché, abrir 
conexiones DB). Hasta que no llegue ese payload, el servicio figurará en estado 
`activating` y los dependientes quedarán encolados [10, 15, 16]. Requiere 
`NotifyAccess=main` (o `all`) para autorizar el tráfico en el socket [15, 17].

### Execution Flow y Fail-Safe

El ciclo de ejecución soporta etapas de pre-vuelo y post-mortem. Un comando 
`ExecCondition=` ejecuta binarios evaluadores; si retornan códigos entre 1 y 
254, systemd aborta la inicialización **sin** marcar el servicio como fallido, 
actuando como una compuerta lógica [18]. Si pasa, se ejecutan en cascada todos 
los `ExecStartPre=`. La recomendación de arquitectura es no inyectar procesos de
larga duración en `ExecStartPre`, dado que systemd los matará antes de lanzar el
`ExecStart=` principal [19]. 

Para rutinas de limpieza, `ExecStopPost=` es vital: sus comandos se ejecutarán 
indefectiblemente, incluso si el proceso original nunca logró arrancar o explotó
por un `SIGSEGV` a mitad de la inicialización [20, 21]. Si requerimos ignorar 
los errores de cualquier directiva, se debe prefijar el binario con un guion `-`
(ej. `ExecStartPre=-/bin/mkdir /var/run/myapp`) [22, 23]. Si prefijamos un `+`, 
el binario ejecutará con privilegios `root` absolutos evadiendo cualquier 
directiva de sandboxing definida para el resto de la unidad [23].

## Monitoreo y Self-Healing: Watchdog y OnFailure Restart

Un servicio que se reinicia si crashea no soluciona el problema de los bloqueos 
silenciosos (soft-failures): un event-loop bloqueado por un thread, un deadlock 
en la base de datos o un timeout de DNS persistente [24]. El proceso de Linux 
sobrevive, su PID sigue atado a systemd, pero la aplicación está inutilizable 
[24].

Para resolver esto, se utiliza el **Systemd Watchdog**. 
Al configurar `WatchdogSec=20s` y `Type=notify`, el demonio queda obligado a 
enviarle a systemd un ping criptográfico (`sd_notify("WATCHDOG=1")`) antes de 
que el intervalo expire [25, 26]. Esta emisión debe atarse a un chequeo de salud
real dentro del código (ej. resolver un query básico o vaciar una cola) [27]. Si
el ping no llega, systemd asume que el servicio se colgó y lo aniquila enviando 
una señal `SIGABRT` para forzar un volcado de memoria (core dump), y 
posteriormente procede a reciclarlo [26].

La estrategia de recuperación se gobierna con `Restart=on-failure`. Esto 
instruye a systemd a revivir la carga si ocurre un exit code distinto de 0, si 
el kernel detona el proceso mediante señales fatales (ej. un Segfault), o si el 
Watchdog expira y envía un `SIGABRT` [22, 28]. La semántica permite granularidad
extendiendo `SuccessExitStatus=`: podemos indicarle al scheduler que un código 
de salida `75` (TEMPFAIL) debe procesarse como una terminación normal y limpia, 
evadiendo el reinicio [29].

Para evitar que un despliegue defectuoso introduzca el clúster en un 
"crash-loop" destructivo que consuma los ciclos de disco y CPU, se aplica 
contención de tasa (rate limiting). Se utiliza `StartLimitIntervalSec=` y 
`StartLimitBurst=` para definir un tope [30]. Adicionalmente, el ecosistema 
(desde la versión 254) soporta retroceso exponencial (exponential backoff) para 
las caídas. Ajustando `RestartSteps=5` y `RestartMaxDelaySec=160s`, el demonio 
demorará progresivamente sus intentos de inicio (ej. 10s, 20s, 40s, 80s, 160s), 
dándole espacio a la infraestructura para sanar cortes de red severos en lugar 
de ahogarla en logs [31, 32].

## Seguridad, Aislamiento y Control de Recursos (Cgroups v2)

Un unit file moderno relega a configuraciones obsoletas de `sudo` o `usermod`, 
asumiendo controles de sandboxing en el hypervisor del kernel de forma nativa. 

*   **Aislamiento de Archivos**: `ProtectSystem=strict` fuerza el montaje de los
jerárquicos de Linux (`/usr`, `/etc`, `/boot`) en modo de solo lectura 
(read-only) para la perspectiva del contenedor del servicio [33]. Excepciones 
*   **Virtualización de Rutas**: `PrivateTmp=yes` instancia un namespace del 
directorio `/tmp` separado para el servicio, bloqueando inyecciones de simlinks 
maliciosos o cruce de datos con otros procesos [33, 34]. 
*   **Bloqueo de Privilegios**: `NoNewPrivileges=yes` previene vectores de 
ataque prohibiéndole al proceso o a cualquiera de sus procesos hijos ganar 
capacidades extra, anulando efectivamente flags SUID/SGID en binarios 
comprometidos [33, 34].
*   **Resource Limits (Cgroups)**: En lugar de depender del obsoleto comando 
`ulimit` que falla frecuentemente con arquitecturas forking, systemd ancla cada 
proceso a un `cgroup` (Control Group) virtualizado internamente como unidades 
`.slice` [2, 35]. Operando sobre directivas directas como `MemoryMax=1G` o 
`CPUQuota=50%`, el administrador constriñe el gasto máximo [35, 36].
*   **Manejo OOM**: Cuando se topa el límite y se activa el Out-Of-Memory 
Killer, `OOMPolicy=kill` ordenará al sub-árbol completo de Cgroups v2 matar a 
todos los child-processes adjuntos en bloque de forma atómica 
(`memory.oom.group=1`), asegurando que la API no quede en un estado zombificado 
y mutilado antes de que `Restart=on-failure` inyecte un ambiente limpio [37, 
38].

## Systemd Timers vs Cron: Scheduling Enterprise

Para el scheduling de tareas, RHEL y distribuciones empresariales marginaron a 
`cron` en favor de arquitecturas **Systemd Timers**. Esta directriz exige crear 
dos archivos: una definición ejecutable (`.service`) y su agendador disparador 
(`.timer`) [39]. 

### Tabla Comparativa: Timer vs Cron

| Característica / Funcionalidad | `cron` (crond daemon) | `systemd .timer` |
| :--- | :--- | :--- |
| **Arquitectura** | Proceso monolítico, ejecuta strings ciegos desde 
`/etc/crontab` [40, 41]. | Arquitectura disociada (dos archivos). El timer no 
ejecuta binarios; orquesta y activa un `.service` encapsulado [39]. |
| **Registro de Logs (Logging)** | Carece de trazabilidad estructurada. Depende 
de redirigir outputs crudos `>>` o MTA emails muertos [42]. | Integración 
atómica con `journald`. Todo `stdout`/`stderr` se indexa con metadatos y es 
consultable mediante `journalctl` [39, 43]. |
| **Control de Carga y Recursos** | Inexistente. Un cron con memory leak 
estrangulará el nodo bloqueando todo el VPS [42]. | Hereda Cgroups v2. Soporta 
flags nativas `MemoryMax=` y `CPUQuota=` en su unidad de servicio homóloga [36, 
43]. |
| **Persistencia ante Apagados** | Evento perdido irremediablemente si el 
servidor estuvo apagado durante el tick del cronograma [42]. | Tolerante a 
caídas. La directiva `Persistent=true` graba la ejecución a disco. Si el 
schedule expiró en el downtime, dispara en cuanto inicializa el SO [43-45]. |
| **Control de Dependencias** | Ciego a topologías. Si el job interactúa con 
NFS, fallará si el mount está dormido [42]. | Aware del sistema. Bloqueará su 
corrida si el `Requires=db.service` no se ha satisfecho [39, 46]. |

### Semántica de Timers y Thundering Herd Mitigation
El corazón del scheduler se gobierna con `OnCalendar=`, aceptando heurísticas 
semánticas superiores a la matriz octal de cron: `Mon,Tue *-*-01..04 12:00:00` u
opciones como `weekly` o `hourly` [47, 48]. El comando `systemd-analyze calendar
"expresion"` audita matemáticamente las próximas iteraciones para validar la 
sintaxis previniendo errores de capa 8 pre-deploy [48, 49].

Un defecto histórico de las redes corporativas es la tormenta de recursos 
(Thundering Herd): Si 500 máquinas poseen un cron para vaciar cachés a las 02:00
AM, las latencias de I/O colapsarán la cabina de discos instantáneamente. 
Systemd inyecta la directiva `RandomizedDelaySec=5min` para añadir *Jitter*. El 
kernel computará aleatoriamente un retraso uniformemente distribuido entre el 
tick `02:00:00` y `02:05:00` dispersando la carga atómica [50, 51]. Para que 
este vector matemático no se consolide por la política nativa de conservación de
energía de la CPU, se requiere setear el techo de agrupamiento `AccuracySec=1us`
[51, 52]. 

## Transient Units y Activación Path-Based

Existen escenarios donde el provisionamiento en disco (vía templates en `/etc`) 
no es idóneo. Mediante la API de CLI `systemd-run`, se pueden instanciar 
**Transient Units** que viven puramente en la memoria RAM [53, 54]. Un comando 
de despachador asíncrono como `systemd-run --on-active="12.5h" /bin/script.sh` 
generará un timer al vuelo y lo destruirá finalizada su ejecución sin enclavar 
artefactos basura en el file system [54].

Otro paradigma es la computación reactiva mediante inotify: los **Path Units** 
(`.path`). Estas unidades le indican al kernel observar inodos específicos. 
Configurando `PathModified=/var/spool/incoming`, en cuanto una aplicación 
externa escribe o altera metadatos dentro de esa carpeta, systemd invoca 
automáticamente al `.service` homónimo delegándole el stream de eventos sin 
requerir sub-procesos pollers ni bucles infinitos tipo `while true` que devoran 
la CPU [55-57]. 

> [!danger] Caso medido en producción: un navegador dentro de un servicio con límites
> RAMSES (`crm.service`, `TasksMax=100`, `MemoryMax=512M`) empezó a tomar la foto de la página de
> pago de Whop con Playwright desde la misma API. Mientras Chromium cargaba la página respondió **500 con
> `RuntimeError: can't start new thread`**: los hilos de Chromium cuentan contra el `TasksMax` del servicio
> y la API se quedó sin hilos. Además la página no terminaba de cargar (`Page.goto: Timeout 45000ms`),
> cuando desde una consola del mismo VPS cargaba en 0,8 segundos.
> **Arreglo:** el navegador corre en una unidad pasajera con sus propios límites, y el servicio la espera:
> `systemd-run --quiet --wait --collect --pipe --unit <nombre-único> --property=MemoryMax=1G
> --property=TasksMax=400 --property=RuntimeMaxSec=150 --working-directory=<repo> --setenv=HOME=<home>
> <python> -m <módulo> <archivo destino>`. Con `--pipe` la salida vuelve al que llamó y los datos sensibles
> (la dirección de pago con el correo del cliente) se pasan por la entrada estándar: la línea de comandos de
> una unidad pasajera queda escrita en el journal. Medido: 17,7 s por foto y ninguna unidad colgada.
> Regla: **ningún navegador headless dentro de un servicio con `TasksMax`**. Ver
> `cobro-con-la-factura-real-de-whop-2026-10-09`.

## Logging Centralizado (Journald) y Troubleshooting

El `journald` sepulta las configuraciones fragmentadas de `rsyslog`. Para forzar
a un proceso nativo (ej. un jar de Java o un script Python crudo) a indexar su 
output como log corporativo, el `.service` requiere `StandardOutput=journal` y 
`StandardError=journal` [33, 36]. Se le puede adosar 
`SyslogIdentifier=worker-backend` para reescribir el TAG de búsqueda en la 
matriz global [58].

La depuración pre-producción impone una revisión de rendimiento utilizando el 
perfilador del kernel:
1. `systemd-analyze blame`: Muestra el ranking explícito de cuánto tiempo atascó
cada servicio el vector de arranque, midiendo la penalidad arquitectónica real 
enilisegundos [59].
2. `systemd-analyze critical-chain <unit>`: Expresa visualmente el árbol de 
retardos que afectó a un nodo crítico, evidenciando bloqueos de sub-unidades 
oscuras o cuellos de botella generados por timeouts de montajes [59, 60].

Al enfrentar crash-loops o bloqueos, el workflow requiere extraer la vista cruda
y sin paginación ejecutando `journalctl -u myapp.service -n 100 --no-pager` o 
anclarse en modo cola persistente usando el flag `-f` (follow) [61, 62].

## Ejemplos Completos de Unit Files para Producción

### 1. El Servicio Base Resiliente (`/etc/systemd/system/api-worker.service`)
Un arquetipo hardened Enterprise-Grade con controles de memoria y Watchdog.

```ini
[Unit]
Description=Backend API Worker con Self-Healing y Aislamiento
Documentation=https://wiki.empresa.local/api-worker
# Falla el arranque de nuestra API si PostgreSQL no levanta correctamente
Requires=postgresql.service
# Obliga a esperar a que termine el arranque de red y la base de datos
After=network-online.target postgresql.service

[Service]
# Asignación Cgroups v2 y Drop privileges
User=appuser
Group=appgroup
# Requerimiento fundamental para WatchdogSec, espera recibir sd_notify()
Type=notify

# Tiempos de gracia y controles de latencia extrema
TimeoutStartSec=45s
TimeoutStopSec=30s
# El servicio debe enviar el ping 'WATCHDOG=1' al menos cada 10 seg
WatchdogSec=20s

# Binario base
# Reload con SIGHUP integrado (requerirá Type=notify-reload en el futuro o 
handler interno)
ExecReload=/bin/kill -HUP $MAINPID

# Estrategias de Restart ante failures
Restart=on-failure
RestartSec=3s
StartLimitIntervalSec=60s
StartLimitBurst=5

# Restricciones Cgroups v2 (Limitar a 512MB RAM y un CPU Core al 50%)
MemoryMax=512M
CPUQuota=50%
OOMPolicy=kill

# Sandboxing y Security Hardening 
NoNewPrivileges=yes
ProtectSystem=strict
PrivateTmp=yes
# Excepción a ProtectSystem para dejarle grabar adjuntos
ReadWritePaths=/var/spool/api-worker/uploads

# Streaming de telemetría a journald
StandardOutput=journal
StandardError=journal
SyslogIdentifier=api-worker-prod

[Install]
# El target de auto-arranque regular en runlevels modernos
WantedBy=multi-user.target
```

### 2. El Agendador Timer Asociado (`/etc/systemd/system/api-cleaner.timer`)
Ejemplo de temporizador robusto con mitigación de congestión (thundering herd). 
Genera triggers hacia el archivo homólogo `api-cleaner.service`.

```ini
[Unit]
Description=Timer de purga nocturna para API Worker
# Refuerzo para que crashee pre-boot si falla el servicio al que invoca
Requires=api-cleaner.service

[Timer]
# Ejecución diaria a las 03:00:00 AM hora del sistema
OnCalendar=*-*-* 03:00:00
# Rescate persistente de estados: Ejecuta inmediatamente si la VM estuvo apagada
a las 3 AM
Persistent=true
# Incrementa la rigurosidad al kernel para aplicar el jitter en el nanosegundo 
exigido
AccuracySec=1us
# Jitter aleatorio: dispara la limpieza en un slot impredecible entre las 
03:00:00 y las 03:15:00
RandomizedDelaySec=15min
# Congela el offset generado en el booteo para que sea consistente a lo largo 
del uptime
FixedRandomDelay=true

[Install]
WantedBy=timers.target
```

### 3. Modificación Quirúrgica mediante Drop-In Overrides
Si el binario proviene de un paquete `.deb`/`.rpm` que instaló un archivo en 
`/lib/systemd/system/nginx.service`, alterarlo a mano es destructivo. Ruteamos 
un patch mediante el comando `sudo systemctl edit nginx`. En la terminal 
sobrepuesta generamos el reemplazo de su arranque para inyectarle un wrapper 
custom.

```ini
### Archivo volcado dinámicamente en: 
/etc/systemd/system/nginx.service.d/override.conf
[Service]
# ¡Gotcha Crítico! Para alterar el binario original, el array de ejecución
# DEBE purgarse primero con una declaración en blanco.
ExecStart=
# Tras el flush, se reasigna la cadena final con banderas personalizadas
ExecStart=/usr/local/sbin/nginx-wrapper -c /etc/nginx/custom.conf
```

## Checklist Pre-Despliegue (Production-Ready)

Antes de dar de alta o alterar componentes core del Init System hacia las redes 
de producción, valide sistemáticamente la cadena de responsabilidades 
operativas:

1. **Flush del Demonio Daemon-Reload:** El fallo primario de todo administrador 
junior. Alterar cualquier `.service`, `.timer`, o archivo `override.conf` impone
ejecutar obligatoriamente `sudo systemctl daemon-reload` para regenerar la 
topología del grafo en memoria y aplicar configuraciones en el árbol de Cgroups 
[63, 64].
2. **Auditoría de Sintaxis Cronológica:** Ejecute empíricamente sus expresiones 
de OnCalendar antes de asociarlas. Dispare en shell `systemd-analyze calendar 
"Mon..Fri *-*-* 22:00:00"` y coteje el output matemático del calculador de 
intervalos prediciendo los siguientes 5 lapsos (utilice la flag `--iterations=5`
si dispone de versión > 250) [48, 49].
3. **Mapeo de Activación Condicional:** Verifique rigurosamente si el servicio 
requiere anclarse desde el inicio. Ejecute `systemctl is-enabled mi-servicio`. 
Si arroja "disabled" pero el despliegue obedece a un `Wants` transversal de otra
capa o lo manipula un socket/timer asíncrono, omitir el `systemctl enable` es 
correcto [65, 66].
4. **Validación de Identidad y Privilegios:** Invalide la ejecución root 
genérica en la declaración de un demonio web. Confirme que los comandos `User=` 
/ `Group=` apunten a perfiles de sistema generados con la flag explícita de 
`--shell /usr/sbin/nologin` (deshabilitando la shell interactiva perimetral) e 
incorporados al pipeline CI/CD [33]. 
5. **Testeos de Aislamiento File-System:** Tras fijar `ProtectSystem=strict` o 
`PrivateTmp=yes`, efectúe testeos de carga con `systemctl start api-worker` 
revisando instantáneamente con `journalctl -u api-worker -n 50` para cazar 
conflictos de `Permission Denied` por omisión del parámetro complementario 
`ReadWritePaths=` [33, 67].
6. **Watchdog Verification:** Con el servicio operando en producción, recabe su 
PID interno (`systemctl show api-worker --property=MainPID`) y sométalo a un 
congelamiento forzado de recursos ejecutando el kill-signal POSIX de suspensión 
(`kill -SIGSTOP <PID>`). Corrobore en `journalctl -f` que systemd levanta una 
alerta de "Watchdog timeout", eyecta un `SIGABRT` automático al transcurrir los 
*WatchdogSec* designados y lanza el trigger de recovery `Restart=on-failure` 
reanimando el thread estancado [25, 68].

---

## Cross-links

- `principios-MOC` · reglas duras
- `knowledge-MOC` · catálogo knowledge
- `feedback-meta-errores-sesion-2026-05-18` · errores que este knowledge previene
