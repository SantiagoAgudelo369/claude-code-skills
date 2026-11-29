---
name: knowledge-debug-production-linux-sin-downtime
description: Knowledge profundo debug production · strace lsof process · ps pstree · journalctl service · Docker container exec attach logs · memory leak · SRE incident response · postmortem · netstat ss · tcpdump · sintetizado notebook 9f6c7c00
  type: reference
  ingested: 2026-05-19
  tags: ['linux', 'debug', 'production', 'sre', 'ops', 'knowledge']
---

# Debug production Linux sin downtime · strace · lsof · journalctl

> Síntesis escrita con Claude a partir de unas 90 fuentes públicas (videos técnicos y documentación) cargadas en un cuaderno de NotebookLM.

---
## Metodología SRE y Respuesta a Incidentes en Producción

En la ingeniería de confiabilidad del sitio (SRE, por sus siglas en inglés), el 
objetivo principal durante un incidente en producción no es encontrar de 
inmediato la causa raíz (root cause), sino mitigar el impacto para el usuario y 
restaurar el servicio sin causar disrupciones adicionales ni requerir tiempos de
inactividad (downtime). Reiniciar un servidor o un servicio a ciegas borra la 
evidencia en memoria y los estados de los procesos que son vitales para entender
por qué ocurrió la falla.

La gestión de incidentes se basa en un triaje estructurado: observar los 
síntomas, aislar el componente defectuoso utilizando herramientas del sistema a 
bajo nivel y aplicar una corrección temporal (mitigación) mientras se captura el
estado del sistema para un análisis forense posterior. Una vez mitigado el 
problema, la cultura SRE dicta que se debe redactar un *blameless postmortem* 
(postmortem sin culpas). Escribir un postmortem no es un castigo, sino una 
oportunidad de aprendizaje para toda la empresa, cuyo objetivo es asegurar que 
el incidente quede documentado, que las causas raíces se entiendan a la 
perfección y que se implementen acciones preventivas para reducir la 
probabilidad o el impacto de que vuelva a ocurrir [1].

Para lograr esto en entornos Linux de alta disponibilidad sin afectar el tráfico
en vivo, los administradores de sistemas y SREs dependen de un arsenal de 
herramientas nativas que permiten inspeccionar el kernel, la memoria, la red y 
el sistema de archivos en caliente.

## Inspección y Trazado de Procesos a Bajo Nivel: strace y lsof

Cuando un proceso se comporta de forma anómala (se cuelga, consume demasiada CPU
o falla silenciosamente sin dejar logs), adivinar no es una estrategia válida. 
Aquí es donde intervienen `strace` y `lsof`.

### Trazado de llamadas al sistema con strace

Todo programa en Linux interactúa con el kernel a través de llamadas al sistema 
(syscalls) para leer archivos, escribir en sockets, asignar memoria o crear 
procesos hijos [2]. `strace` intercepta estas llamadas y las imprime en tiempo 
real. 

Para debuggear un servidor en producción sin downtime, **nunca** reinicies el 
proceso bajo `strace`. En su lugar, debes adjuntar `strace` al proceso en 
ejecución utilizando su Process ID (PID) mediante la flag `-p` [3, 4]. El 
proceso continuará ejecutándose normalmente cuando te desvincules con `Ctrl+C` 
[4].

**Comandos Completos y Escenarios con strace:**

*   **Ver en qué archivo de configuración está atascado un proceso:**
    Si recargaste un servicio y los cambios no aplican, puedes ver exactamente 
qué rutas está abriendo el proceso:
    ```bash
    strace -p <PID> -e trace=file -y
    ```
    La flag `-e trace=file` filtra solo las operaciones del sistema de archivos 
[5]. La flag `-y` es crucial porque traduce los file descriptors (FD) numéricos 
(ej. `read(3, ...)`) directamente a las rutas reales de los archivos (ej. 
`read(3</etc/passwd>, ...)`) [6].
*   **Diagnosticar un proceso colgado (Hang):**
    ```bash
    strace -p <PID>
    ```
    Si el output se queda atascado en `read(5, ...)`, el proceso está esperando 
datos en un socket o tubería que nunca llegan [7]. Si ves `futex(..., 
FUTEX_WAIT, ...)`, el proceso está esperando que se libere un lock de memoria, 
lo que puede indicar un interbloqueo (deadlock) [7].
*   **Analizar problemas de rendimiento o latencia de I/O:**
    ```bash
    strace -p <PID> -T -c
    ```
    La flag `-T` imprime el tiempo exacto en segundos que tomó cada syscall al 
final de la línea (ej. `<0.002341>`) [8]. Si ves llamadas de lectura tomando más
de 0.5 segundos, tienes un cuello de botella [9]. La flag `-c` proporciona un 
resumen estadístico al finalizar (o al presionar `Ctrl+C`), mostrando cuántas 
veces se llamó cada syscall y el tiempo total invertido [9, 10].
*   **Seguir procesos hijos en daemons (ej. Apache, PHP-FPM o Nginx):**
    Muchos servidores hacen *fork* de trabajadores hijos. Sin la flag `-f`, solo
trazarás al padre [11].
    ```bash
    strace -f -p <PID_DEL_PADRE> -e trace=network -s 256
    ```
    La flag `-s 256` incrementa la longitud de los strings capturados (por 
defecto truncados a 32 caracteres), permitiendo ver queries HTTP completos o 
mensajes de error detallados [11].

### Auditoría de archivos abiertos y descriptores con lsof

`lsof` (List Open Files) muestra una tabla detallada de todos los archivos, 
sockets y tuberías abiertos en el sistema [12]. 

**Comandos Completos y Escenarios con lsof:**

*   **Descubrir archivos eliminados que siguen consumiendo disco (Unlinked 
files):**
    Un problema clásico en producción es cuando el monitoreo alerta que el disco
`/tmp` o `/var` está al 100%, pero el comando `ls` o `du` no muestra ningún 
archivo grande. Esto ocurre cuando un proceso abre un archivo, pero otra persona
o proceso lo borra (`rm`). El sistema de archivos elimina la entrada del 
directorio, pero el kernel no libera los inodos ni el espacio hasta que el 
proceso que lo tiene abierto lo cierra [13].
    ```bash
    lsof +L1
    ```
    La flag `+L` lista el conteo de enlaces de los archivos abiertos. Un archivo
no enlazado (borrado) en un disco local tiene un conteo de enlaces igual a cero 
[14]. Una vez identificado el PID, puedes ir a `/proc/<PID>/fd/` y truncar el 
archivo (`> /proc/<PID>/fd/<FD_NUM>`) para liberar espacio sin matar el proceso.
*   **Identificar qué proceso bloquea el desmontaje de un disco:**
    ```bash
    lsof +D /mnt/disco_lleno
    ```
    Esto lista todos los archivos abiertos recursivamente bajo ese punto de 
montaje, indicándote qué PIDs debes detener o notificar antes de ejecutar 
`umount` [15, 16].
*   **Auditoría de conexiones de un usuario específico:**
    ```bash
    lsof -u www-data -a -i
    ```
    Muestra los sockets de red (`-i`) abiertos exclusivamente (AND lógico con 
`-a`) por el usuario `www-data` [17, 18].

## Análisis de Jerarquías y Estados de Procesos: ps, pstree, top y perf

Para obtener el panorama del uso de CPU y memoria sin interrumpir el servicio, 
la combinación de `top`, `ps` y perfiladores es indispensable.

*   **Identificación rápida de anomalías con ps y pstree:**
    `ps` (Process Statistics) muestra los procesos en ejecución con sus PIDs y 
propietarios [19]. 
    ```bash
    ps aux --sort=-%cpu | head -n 15
    ```
    Esto ordena los procesos por consumo de CPU. Para entender quién generó un 
proceso rebelde, visualizar el árbol de procesos es fundamental:
    ```bash
    pstree -p <PID>
    # Alternativa si pstree no está instalado:
    ps ax --forest
    ```
    Esto te mostrará si el proceso es un hilo huérfano o si pertenece a un 
daemon principal gestionado por `systemd` [20, 21].

*   **Ceguera de top ante procesos efímeros (Short-lived processes):**
    A menudo, `top` mostrará una utilización masiva de CPU en espacio de sistema
(system time, ej. 45% `sy`) sin que ningún proceso en la lista parezca estar 
consumiendo CPU de manera sostenida [22]. Esto se debe a que la debilidad de 
`top` es que no captura procesos que nacen y mueren en cuestión de milisegundos 
[23].
    Para debuggear esto sin reiniciar, debes usar perfiladores a nivel de kernel
como `perf`:
    ```bash
    perf record -F 99 -a -g -- sleep 10
    ```
    Esto graba muestras en todo el sistema (`-a`) incluyendo gráficos de 
llamadas (`-g`) a 99 Hertz (`-F 99`). Se usa 99 Hz en lugar de 100 Hz para 
evitar muestrear en *lockstep* con procesos que corren a intervalos de tiempo 
regulares, previniendo así un sesgo en los datos [23]. Luego ejecutas `perf 
report` para ver la función exacta del kernel que está devorando la CPU (ej. 
saturación por checksums de red o encriptación excesiva) [23].

## Diagnóstico de Fugas de Memoria (Memory Leaks) y Saturación de Recursos

En un entorno SRE, una fuga de memoria suele manifestarse primero a través de un
aumento sostenido en la utilización de RAM seguido de la activación de la 
memoria de intercambio (swap), lo que degrada drásticamente la latencia (disk 
thrashing).

*   **Identificar el uso de Swap y RAM:**
    Utiliza el comando `free` o `vmstat` para obtener un resumen rápido [24, 
25].
    ```bash
    vmstat 1 5
    ```
    Si las columnas de `swap` (si/so - swap in/swap out) son consistentemente 
mayores a cero, el servidor se ha quedado sin memoria física y está paginando 
agresivamente a disco [26].
*   **Investigación en el pseudo-sistema de archivos /proc:**
    El directorio `/proc` contiene información vital del kernel en vivo [27]. 
Para un análisis detallado de la saturación general, puedes revisar:
    ```bash
    cat /proc/meminfo
    ```
    Si notas que un proceso en particular aumenta su tamaño sin cesar, puedes 
cruzar datos ejecutando `strace` y filtrando por llamadas al sistema 
relacionadas con la asignación de memoria:
    ```bash
    strace -p <PID> -e trace=mmap,brk,munmap
    ```
    Si observas constantes llamadas a `mmap` y `brk` sin sus correspondientes 
llamadas a `munmap` o sin llamadas al comando `free()` detectadas a través de 
`ltrace` [28, 29], estás frente a una fuga de memoria a nivel de aplicación que 
requiere parcheo del código.

## Auditoría de Red en Tiempo Real: netstat, ss y tcpdump

Los problemas de conectividad entre microservicios, bases de datos saturadas o 
ataques volumétricos requieren inspección de red directa.

*   **Identificar puertos a la escucha y conexiones activas:**
    El comando `netstat` es clásico (aunque obsoleto frente a `ss`), e 
identifica el estado de la red interactuando con `/proc/net` [30].
    ```bash
    netstat -lptun
    # O su equivalente moderno y más rápido:
    ss -lptun
    ```
    Las flags `-lptun` muestran: `l` (listening sockets), `p` (programs/PIDs), 
`t` (TCP), `u` (UDP), `n` (numeric IPs en lugar de resolver DNS, lo cual evita 
que el comando se cuelgue) [31, 32]. Esto es vital para verificar rápidamente si
un servidor fue comprometido y está abriendo bind shells, o si simplemente un 
servicio backend como MySQL o Nginx no pudo bindear el puerto esperado.

*   **Interceptación de Paquetes con tcpdump:**
    Cuando el servicio backend asegura estar enviando los datos pero el frontend
dice recibir un timeout, `tcpdump` es el árbitro final para analizar el tráfico 
(sniffer de red) decodificando cabeceras [33].
    ```bash
    ```
    Este comando captura todo el tráfico de la interfaz `eth0` hacia el host de 
base de datos en el puerto 3306 y lo escribe a un archivo (`-w trace.pcap`) que 
luego puede ser descargado y analizado gráficamente en Wireshark [33, 34]. La 
doble flag `-n -nn` evita resolución DNS inversa y traducción de puertos, 
reduciendo enormemente la latencia y carga de CPU durante la depuración en 
producción.

## Centralización y Depuración de Logs con journalctl

En la era moderna de Linux, `systemd` reemplazó los sistemas init tradicionales.
Junto con él, el demonio `journald` gestiona centralmente todos los logs de los 
procesos del kernel, del *initrd*, y el `stderr/stdout` de las aplicaciones de 
espacio de usuario [35, 36]. 

Dado que el journal almacena datos en un formato binario indexado, permite 
manipulación dinámica de salida que los logs tradicionales en texto plano 
(`/var/log/messages`) no soportan [37, 38].

**Comandos Completos de journalctl:**

*   **Filtrar por unidad de servicio:**
    En lugar de buscar mediante `grep` en múltiples archivos, agrupa los logs 
del servicio y su contexto:
    ```bash
    journalctl -u nginx.service --no-pager
    ```
    Para debugeo correlacional, puedes cruzar logs de varios servicios 
secuencialmente (ej. Nginx y PHP-FPM):
    ```bash
    journalctl -u nginx.service -u php-fpm.service --since "1 hour ago"
    ```
    Los filtros `--since "yesterday"` o `--since "10:00"` y `--until "11:00"` te
permiten enfocar la ventana de tiempo del incidente exacto [39, 40].
*   **Modo de Monitoreo en Vivo (Live Tail):**
    Equivalente a `tail -f`, pero englobando un servicio de systemd:
    ```bash
    journalctl -u my-app.service -f
    ```
    Ideal para ver cómo reacciona la aplicación frente al tráfico entrante justo
en el momento en que intentas reproducir el error [41-43].
*   **Filtrar por severidad e integrar con herramientas externas:**
    Para obviar ruido de nivel `INFO` o `DEBUG` y enfocarse en emergencias de la
base de datos:
    ```bash
    journalctl -u postgresql -p err
    ```
    Esto muestra mensajes clasificados como error, critical, alert o emerg [44].
Además, al ser un log binario, puede exportarse estructuralmente a un stack de 
observabilidad:
    ```bash
    journalctl -u mi-app.service -o json-pretty
    ```
    Esto generará objetos JSON que son extremadamente fáciles de procesar 
mediante `jq` o enviar a sistemas tipo ELK o Datadog [45].
*   **Inspección del Kernel y Últimos Boots:**
    Para ver solo logs equivalentes a `dmesg` correspondientes al arranque 
fallido anterior:
    ```bash
    journalctl -k -b -1
    ```
    La flag `-b -1` indica "un boot antes del actual" [46-48].

## Troubleshooting de Contenedores Docker sin Afectar Producción

Un error garrafal al depurar infraestructura contenerizada en producción es 
detener o eliminar contenedores bajo sospecha, o peor aún, ejecutar `sshd` 
dentro de ellos (una grave brecha de seguridad antipatrón) [49]. Todo el 
troubleshooting debe hacerse utilizando interfaces nativas del Docker Daemon.

*   **Identificación e Inspección del Estado:**
    Verifica las configuraciones de montaje y red sin entrar al contenedor, 
identificando asimetrías de permisos de volumen:
    ```bash
    docker ps -q | xargs docker inspect --format '{{ .Id }}: Volumes={{ .Mounts 
}}'
    ```
    Esto revela si los directorios del host montados están en modo 
lectura/escritura (`rw`) de manera inadvertida, lo cual es la fuente principal 
de errores de permisos (`Permission Denied`) cuando los UIDs entre contenedor 
(normalmente root UID 0 remapeado o namespaces dispares) y el host difieren 
[50-52].
*   **Ejecución interactiva (El enfoque recomendado SRE):**
    En lugar de conectarte por red al contenedor, conéctate a su *namespace* 
interno usando `docker exec` [53].
    ```bash
    docker exec -it <CONTAINER_ID> /bin/bash
    ```
    O si usa una base mínima tipo Alpine:
    ```bash
    docker exec -it <CONTAINER_ID> sh
    ```
*   **Extracción de Logs Nativos:**
    Si un contenedor tiene un loop de fallas, el `exec` fallará porque el 
contenedor no permanece activo. Usa:
    ```bash
    docker logs --tail 100 -f <CONTAINER_ID>
    ```
*   **Extracción de Estado de Procesos:**
    Para ver los procesos del host tal como se ven desde el aislamiento del 
contenedor:
    ```bash
    docker exec <CONTAINER_ID> ps -ef
    ```

## Plantilla Blameless Postmortem (Estilo Google SRE)

Después de que los comandos anteriores han ayudado a restaurar el servicio 
estableciendo *zero downtime* prolongado, debe documentarse el evento de manera 
metódica. El enfoque principal es que el *sistema* falló, no las *personas* 
[54]. Utiliza esta estructura integrando metadata para análisis automatizado 
[55]:

*   **Metadatos del Incidente:**
    *   **Fecha/Hora:** (UTC)
    *   **Autores:**
    *   **Estado:** (Borrador, En Revisión, Finalizado)
    *   **Impacto de Negocio:** (Métricas degradadas, pérdida estimada de 
ingresos, afectación al SLO de Latencia/Disponibilidad)
*   **Resumen Ejecutivo:** Descripción de 2 párrafos para stakeholders, 
explicando qué ocurrió, por qué ocurrió (alto nivel) y cómo se restauró el 
servicio.
*   **Línea de Tiempo (Timeline):** Cronología en formato "Hora (UTC) - 
Evento/Acción - Enlace a log/Dashboards". Incluir cuándo comenzaron los primeros
síntomas, cuándo se alertó, y cada paso tomado para depurar con los comandos 
pertinentes (ej. "A las 14:10 se observó pico de sys time, se aplicó `perf 
record` descubriendo colapso en disco").
*   **Causa Raíz (Root Cause):** Análisis profundo en formato "Cinco Por Qué" 
(Five Whys) de la falla técnica subyacente. No quedarse en "el disco se llenó", 
sino llegar a "el disco se llenó porque logrotate falló debido a un cambio de 
propiedad en `/var/log` tras un despliegue manual".
*   **Resolución y Recuperación:** Explicar detalladamente la medida paliativa 
introducida y las herramientas utilizadas.
*   **Lecciones Aprendidas (What went well / What went wrong):**
    *   *Qué funcionó bien:* Alertas dispararon a tiempo, el equipo on-call 
escaló adecuadamente.
    *   *Qué falló:* El runbook estaba desactualizado, el comando de reseteo 
mató procesos secundarios inesperados.
    *   *Dónde tuvimos suerte:* El tráfico estaba en horas valle.
*   **Elementos de Acción (Action Items):** Tareas específicas con responsables 
asignados y fechas límite generadas como tickets en Jira/Jira/Trello (ej. 
"Añadir retención de 3 días en logrotate.conf", "Implementar `systemd` timers en
lugar de `cron` para prever dependencias de inicio").

## Checklist Operativo para On-Call SRE

Cuando te avisa el PagerDuty en medio de la noche, sigue estos pasos 
estructurados antes de modificar algo de forma destructiva:

1.  [ ] **Asegurar la visibilidad de acceso**: Acceder al nodo con privilegios 
elevados (`sudo` / `root`) y verificar que se cuenta con el contexto de las 
herramientas necesarias (`lsof`, `strace`, `sysstat`).
2.  [ ] **Revisar estado macro (OOM/CPU/Disco)**:
    *   `uptime` (Ver load average) [56].
    *   `vmstat 1` y `free -m` (Checar uso de RAM y Swap in/out) [24, 26].
    *   `df -h` y `df -i` (Checar espacio de disco e inodos disponibles) [57].
3.  [ ] **Analizar métricas de red y procesos**:
    *   `ss -lptun` (¿Está levantado el puerto correcto?) [31].
    *   `top` o `htop` (Si se observan picos de tiempo `sy` o `wa` (iowait) que 
dictaminan cuello de botella en CPU o IO de disco) [26].
4.  [ ] **Consulta de bitácoras del orquestador**:
    *   Si es nativo: `journalctl -xe` y `systemctl status <servicio>`. Verifica
errores de tipo "ExecStart command not found" o bucles de reinicio "Start 
request repeated too quickly" [58, 59].
    *   Si es docker: `docker ps`, `docker logs --tail 200 -f <ID>`.
5.  [ ] **Rastreo Profundo In Situ**:
    *   Proceso no responde: Attach con `strace -p <PID> -T -f` [8, 11].
    *   Recurso de disco ocupado que no permite purga: `lsof | grep deleted` 
[13].
6.  [ ] **Comunicación con equipo secundario**: Notificar estado en el canal de 
Slack de incidentes según el runbook SRE antes de forzar un kill agresivo (`kill
-9`) [60, 61].

## Gotchas y Consideraciones Críticas en Producción

*   **Peligros de strace:** `strace` usa la interfaz del kernel `ptrace`. Al 
interceptar *cada* syscall, inyecta latencia extrema (hasta 100x de sobrecarga).
Usarlo en una base de datos PostgreSQL principal a pleno tráfico de producción 
puede causar una cascada de time-outs en la aplicación. Siempre filtra con `-e` 
de inmediato y ciérralo apenas recojas los datos [2, 62].
*   **Syscalls Ocultas por Librerías:** `strace` muestra interacción con el 
kernel. Si el bug reside enteramente en espacio de usuario, como un loop 
criptográfico o cálculos en librerías compartidas (ej. libc o libssl sin 
interactuar con I/O), `strace` no verá nada. En tales casos, requieres perfilar 
el programa o usar `ltrace` para llamadas a librerías [29].
*   **Docker Privilegiado vs Aislamiento SRE:** Un "solucionador rápido" a 
problemas de contenedores suele ser invocar `docker exec --privileged` o `docker
run --privileged`. Esto elimina las capacidades seccomp protectoras, dando 
acceso `root` efectivo al kernel del host [63]. SRE debe siempre diagnosticar el
límite de los cgroups (verificando `Memory=` con `docker inspect` [64, 65]) y 
mapeo de UIDs en lugar de ceder privilegios ciegamente.
*   **Logs Volátiles por Defecto:** Muchas distribuciones Linux almacenan el 
journal de `systemd` bajo `/run/log/journal/`, el cual es un montaje `tmpfs` en 
memoria RAM. **Esto borra toda la evidencia en caso de un kernel panic o 
reinicio abrupto.** Para un SRE, esto es inaceptable. Asegúrate de configurar 
persistentemente el almacenamiento modificando `/etc/systemd/journald.conf` para
establecer `Storage=persistent` y ejecutar `mkdir -p /var/log/journal; systemctl
restart systemd-journald` [46, 66, 67].
*   **Ceguera de Service Workers o Daemons de Alta Frecuencia:** Los 
temporizadores de `systemd` (reemplazo moderno de cronjobs con recolección 
nativa de dependencias y logs [68, 69]) no se pueden debuggear simplemente 
buscando al proceso, ya que este nace y muere en un intervalo. Siempre asocia 
tus búsquedas con `systemctl list-timers` y depura sus logs de trigger 
individuales bajo `journalctl -u <timer.timer>` [70, 71]. 

Aplicar estas estrategias te garantiza una depuración resiliente, profesional y 
asertiva que respeta el SLA del sistema mientras resuelve crisis complejas en 
sistemas Linux de altísima demanda y de naturaleza efímera o estática.

---

## Cross-links

- `principios-MOC` · reglas duras
- `knowledge-MOC` · catálogo knowledge
- `feedback-meta-errores-sesion-2026-05-18` · errores que este knowledge previene
