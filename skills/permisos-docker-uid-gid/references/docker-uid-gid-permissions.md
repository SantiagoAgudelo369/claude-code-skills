---
name: knowledge-docker-uid/gid-y-permisos-containers-y-bind-mounts-security
description: Knowledge profundo sobre cómo Linux maneja UID/GID en Docker bind mounts · userns-remap · gosu · rootless · POSIX ACL · chmod patterns 640/750 · cómo NO romper containers como hicimos hoy 2026-05-18 con chmod 600 a /runner-secrets/ · sintetizado de
  type: reference
  ingested: 2026-05-19
  tags: ['docker', 'security', 'linux', 'permissions', 'containers', 'knowledge']
---

# Docker UID/GID + permisos containers + bind mounts security

> Síntesis escrita con Claude a partir de unas 90 fuentes públicas (videos técnicos y documentación) cargadas en un cuaderno de NotebookLM.

---
El kernel de Linux ignora por completo los nombres de usuario y los grupos 
alfanuméricos, gestionando la identidad y el control de acceso exclusivamente a 
través de identificadores numéricos: el UID (User ID) y el GID (Group ID) [1]. 
Este diseño basal es la raíz absoluta de los errores de `Permission denied` en 
Docker: cuando un desarrollador ejecuta un contenedor desde un usuario host 
regular (ej. UID=1000), el proceso interno del contenedor corre, por defecto, 
con privilegios absolutos como `root` (UID=0) [2]. 

Si este proceso interno emite un log, como `/app/logs/output.log`, en un 
directorio vinculado al sistema principal mediante un *bind mount* (ej. 
`./logs/output.log`), el kernel registra al UID 0 como propietario inmutable de 
dicho archivo en el sistema de archivos del host [2]. Consecuentemente, el 
usuario UID 1000 que inició el contenedor original queda despojado de cualquier 
capacidad de lectura, modificación o eliminación sobre esos mismos artefactos, 
enfrentándose a bloqueos operativos en el servidor [2, 3]. 

A nivel estadístico, foros de la comunidad de Docker reportan que un 40% de los 
usuarios principiantes enfrentan colisiones de permisos en volúmenes y, ante la 
urgencia, un alarmante 60% opta por aplicar fuerza bruta mediante comandos como 
`chmod 777` [4, 5]. Esta métrica refleja un anti-patrón crítico que destruye 
todo el modelo de seguridad del sistema, facilitando escapes de contenedores, 
exposición a malware y fugas pasivas de información [4, 5]. La discrepancia a 
menudo pasa desapercibida en estaciones de desarrollo debido a las disparidades 
arquitectónicas de los sistemas operativos. Motores de virtualización en Mac 
(como el framework de virtualización de Apple utilizando VirtioFS) y en Windows 
(Hyper-V o WSL2) incorporan de forma nativa capas de traducción de permisos en 
tiempo real, enmascarando el conflicto y modificando automáticamente la 
propiedad de los archivos en el host [6-8]. Por el contrario, Docker sobre Linux
nativo ejecuta la carga interactuando directamente sin emuladores intermedios, 
exponiendo implacablemente el desacople real del UID/GID del container [7, 9]. 

## Diagnóstico y Localización de Conflictos UID/GID

En lugar de alterar recursivamente un sistema de archivos con modificaciones 
enmascaradas, la ingeniería DevOps requiere auditar el conflicto bajo un 
protocolo estricto de tres niveles empleando herramental estándar.

### 1. Extracción de Identidades Numéricas del Host (`ls -ln`)
La auditoría comienza examinando la propiedad numérica explícita. El flag `-n` 
de `ls` omite las llamadas de resolución a `/etc/passwd` e imprime los UIDs/GIDs
crudos almacenados en el inodo [10].
```bash
$ ls -ln ./logs/output.log
-rw-r--r-- 1 0 0 10485 May 17 03:00 ./logs/output.log
```
En el output técnico provisto por la herramienta: la tercera columna `0` denota 
el UID del propietario y la cuarta columna `0` el GID [3]. Si el usuario 
ejecutor local en el host (e.g. UID `1000`) trata de modificarlo, la petición 
será denegada al cruzarse con el espacio de privilegios del root [3, 11]. En un 
archivo correctamente asignado a su propietario, la salida debería reflejar 
explícitamente `1000 1000` [3].

### 2. Verificación de Identidad del Proceso (`docker exec`)
El segundo vector es interrogar al orquestador sobre el usuario que está 
despachando los procesos dentro del espacio aislado.
```bash
$ docker exec <container_name> id
uid=0(root) gid=0(root) groups=0(root)
```
Efectuar `id` localmente en la terminal host devolverá algo como 
`uid=1000(usuario) gid=1000(usuario)`. La confrontación de ambas salidas revela 
el desajuste o "mismatch" exacto responsable del bloqueo [11, 12].

### 3. Inspección del Tipo de Montaje (`docker inspect`)
Se debe validar si el punto de anclaje opera bajo un *bind mount* crudo o si es 
un *named volume* gestionado [12, 13].
```bash
$ docker inspect -f '{{ json .Mounts }}' <container_name>
[
  {
    "Type": "bind",
    "Source": "/home/user/logs",
    "Destination": "/app/logs",
    "Mode": "",
    "RW": true
  }
]
```
Los problemas severos son preponderantes en montajes `Type: bind`, dado que 
mapean indiscriminadamente las jerarquías y políticas de acceso absolutas del 
directorio `Source` en la máquina anfitriona [13, 14]. 

## Patrones de Permisos Tradicionales (chmod) y Propiedad (chown)

Cuando se ajustan directorios host para garantizar el acceso al consumer interno
del contenedor, las alteraciones con `chmod` y `chown` deben adherirse a 
estrictas normativas POSIX. Jamás se debe incurrir en configuraciones `777`.

*   **Patrones chmod estándar:**
    *   `chmod 644 filename`: Define lectura y escritura para el propietario 
exclusivo, y permisos strictos de "sólo lectura" (read-only) para grupos 
adjuntos y terceros (otros) [15, 16]. 
    *   `chmod 444 filename`: Establece bloqueo total (read-only global). 
Modificar el fichero (incluso mediante editores de texto) estará vetado para 
cualquier usuario que no sea dueño, y hasta el dueño se verá obligado a forzar 
un guardado. Mismas restricciones para eliminación [15, 16].
    *   `chmod 111 directory-name`: Asigna permisos globales de 'solo-ejecución'
(`execute-only`) en directorios. Un usuario podrá ejecutar y leer archivos 
específicos siempre que conozca el path, pero se le prohíbe listar los archivos 
del interior usando comandos como `ls` o `find` [17, 18].
    *   `chmod 000 directory-name`: Supresión total de permisos. Sin embargo, en
Linux, este directorio todavía podría ser borrado (con `rmdir` si está vacío) o 
renombrado usando `mv` [17, 18].

*   **Configuraciones Especiales (SGID, SUID, Sticky Bit):**
    *   **SUID (`chmod u+s filename`):** Otorga un bit de *set-user-id*. Un 
binario ejecutado bajo este formato correrá con los privilegios nativos del 
dueño de ese binario, incluso al ser instanciado por un usuario no privilegiado 
[19, 20]. 
    *   **SGID (`chmod g+s dir`):** *Set-group-id*. De importancia crítica para 
la compartición. Todo archivo instanciado dentro de un directorio SGID pertenece
intrínsecamente al grupo asociado al directorio subyacente, sin importar el 
grupo del usuario que invocó su creación [21, 22]. 
    *   **Sticky Bit (`chmod 1777 dir`):** O `save-text-mode` flag. Aplicable 
usualmente en espacios públicos como `/tmp`. Los usuarios tienen lectura, 
escritura y ejecución totales, pero *sólo* el owner original de un archivo (o el
usuario root) posee privilegios de borrado o alteración en los elementos allí 
creados. Impide borrados inadvertidos cruzados [19, 20, 23, 24].

*   **Configuración chown en Producción:**
    Cuando se sabe de antemano el UID con el que el servicio interno requerirá 
lectura, es práctica común asignar propiedad explícita al host mount 
post-despliegue usando un formato mixto `chown root:1000`. Esto asocia al 
usuario `root` del host (UID=0) al grupo receptor `1000`. Esta práctica permite 
que el contenedor, si corre bajo GID 1000 (o pertenece a este `supplementary 
group`), ingrese y lea ficheros sin alterar recursivamente las propiedas 
administrativas o comprometer credenciales [25-27]. Si un servicio corre con un 
usuario sin cuenta (`usermod` deshabilitado), las validaciones posteriores 
pueden confirmarse utilizando condicionales bash con operadores de prueba de 
archivo, como `[ -r "$file" ]` (verifica que el consumidor posede permisos de 
lectura) o `[ -w "$file" ]` (permisos de escritura) [21, 22, 28].

## Gestión Bidireccional Híbrida: POSIX ACL (`setfacl` / `getfacl`)

Cuando múltiples actores (ej., un entorno dual de host local y contenedor en 
red) requieren acceso de lectura/escritura concurrente sin desatar batallas 
recursivas de `chown`, las *Access Control Lists (ACLs)* de POSIX ofrecen un 
engranaje granular. Las ACL superan los limitantes clásicos "owner, owning group
y other", logrando añadir usuarios o grupos arbitrarios directamente a la matriz
de metadatos de los file system blocks [29-32]. 

### Estructura y Flujo de POSIX ACL
*   **Access ACLs:** Asignan controles persistentes para archivos o directorios 
instanciados [33].
*   **Default ACLs:** Exclusivas para directorios, dictan una máscara de permiso
latente. Toda nueva estructura generada descendentemente del directorio parental
incorpora esta plantilla ACL subyacente de manera directa, operando 
simultáneamente como su *Default* y su *Access ACL* nativo [33-35].

Para inspeccionar un file y sus reglas cruzadas asociadas:
```bash
$ getfacl yearly_budget.csv
# file: yearly_budget.csv
# owner: accountant
# group: budgetgrp
user::rw-
user:bozo:rw-
user:accountant:rw-
group::rw-
mask::rw-
other::r--
```
Se pueden observar registros extendidos, evidenciando usuarios extra como `bozo`
mediante el *named user* block `user:bozo:rw-`, así como un bloque obligatorio 
denominado `mask` [36, 37]. La entrada `mask` rige el nivel superior máximo de 
efectividad para los roles. Si la máscara contiene `r-x` (lectura/ejecución) 
pero un *named group* ACL dispone de `rwx` (más escritura), la superposición 
determina un acceso efectivo únicamente de lectura/ejecución filtrado (`# 
effective:r-x`) [38-41]. 

### Mitigación vía ACL
Para un despliegue Dockerizado que experimenta fallas compartidas, establecer un
POSIX ACL evita fallos sistémicos:
```bash
# Asignación dual: el UID local 1000 y el daemon contenedor no-root.
setfacl -m u:1000:rwx,u:999:rwx /data/shared_volume
```
La bandera `-m` instruye la modificación del ACL subyacente. Adicionalmente, se 
configuran perfiles `Default ACL` utilizando el modificador `-d` [42-44]. Si un 
contenedor con el UID 999 posteriormente interactúa generando código fuente o 
backups dentro del target persistente, la operación heredará el esquema del 
parent directory, cruzándose en el algoritmo lógico con el comando `umask` del 
kernel para estabilizar los niveles exactos, garantizando accesibilidad de host 
a contenedor a la inversa de manera perpetua [35, 43, 45].

## Estrategias de Aislamiento y Configuración para Producción

Existen 5 soluciones de control y evasión a implementar dependiendo del stack 
corporativo, la seguridad y los requerimientos del runtime de la aplicación.

### Solución 1: Sobreescritura UID/GID en Runtime (`--user`)
Es el arreglo ideal de desarrollo, eludiendo la construcción iterativa del 
Dockerfile [46]. Consiste en forzar un entorno degradado en el arranque, 
diciéndole literalmente al motor "corre este entorno encapsulado clonando mis 
privilegios de host". Los archivos eyectados pertenecerán 1:1 al creador [46].
```bash
docker run -d --user 1000:1000 -v $(pwd)/data:/app/data my-image
```
**Dentro de configuraciones de Docker Compose:**
```yaml
services:
  myapp:
    image: myapp:latest
    user: "${UID:-1000}:${GID:-1000}"
    volumes:
      - ./data:/app/data
```
*   **Limitaciones Gotcha:** Si la suite de red empotrada en el binario necesita
privilegios del hipervisor primario (bind en puertos inferiores a 1024, como 
Nginx/HTTP en puerto 80), fracasará con `Permission Denied` [46, 47]. En 
desarrollos transversales inter-equipo (desarrolladores dispares con UIDs 
diferentes, como un Mac vs Ubuntu host), se exige el aprovisionamiento de un 
`.env` sincronizado para que las variables bash (`$UID`) sean interpoladas 
correctamente por el engine de Compose [48].

### Solución 2: Anclaje Nativo No-Root en Dockerfile
Este es considerado el patrón óptimo y corporativo (Enterprise Grade) para la 
colaboración y el CI/CD, ya que consolida todo el entorno virtual desde la 
pre-compilación, evitando desvíos impredecibles [49, 50].

```dockerfile
FROM node:18
# Construimos un entorno que admita customizaciones vía Build Arguments
ARG UID=1000
ARG GID=1000

# Emparejamos un usuario idéntico a las métricas subyacentes
RUN groupadd -g ${GID} appgroup && \
    useradd -u ${UID} -g ${GID} -m -s /bin/bash appuser

USER appuser
```
*   **Ejecución de Build:** `docker build --build-arg UID=$(id -u) --build-arg 
GID=$(id -g) -t myapp .` [49].
*   **Contras Pragmáticas:** Una vez fijado el binario inmutable final, si este 
artefacto base se provee a otro clúster de desarrolladores cuyas IDs basales 
dictan un UID `1001` o `1002`, los problemas de inconsistencia afloran de 
vuelta. Deben regenerar el cache y el build por su cuenta o aplicar otras capas 
de resolución [49].

### Solución 3: Inicialización Asíncrona (gosu Pattern)
Reservada expresamente para aquellos daemons que, operativamente, *deben* cargar
librerías SUID como root, preparar chowns recursivos para base de datos o 
asignar descriptores de configuración del sistema, pero su proceso perimetral 
"MAIN" no debe jamás permanecer con privilegios por seguridad [51, 52]. Utilizar
escalada con comandos convencionales como `sudo` genera procesos zombies e 
interrumpe el ciclo normal de PIDs en contenedores; `gosu` intercepta estos 
problemas [52].

**Esquema Entrypoint:**
```bash
#!/bin/bash
# Recepta variables del daemon e inicializa el UID dinámicamente si no existe
USER_ID=${LOCAL_UID:-9001}
GROUP_ID=${LOCAL_GID:-9001}

groupadd -g ${GROUP_ID} appgroup
useradd -u ${USER_ID} -g appgroup appuser

# Ejecución de inicialización y alteración bajo root
chown -R appuser:appgroup /app/data

# Entrega del control atómico y degradación al proceso principal (e.g. nginx, 
node)
exec gosu appuser "$@"
```
El Dockerfile debe incluir un paso de inicialización ejecutando el shell: 
`ENTRYPOINT ["/entrypoint.sh"]` y el arranque directo `CMD ["npm", "start"]` 
[52].

### Solución 4: Namespaced User Remapping (`userns-remap`)
Es un requerimiento imperativo en infraestructuras reguladas (como entornos de 
salud o financieras que operan multitenancy). Impide activamente todo escape de 
root desde la perspectiva del daemon, instruyendo el aislamiento del `user 
namespace` del núcleo de Linux [53-56].

El contenedor experimenta internamente el PID y shell de superusuario (UID 0), 
ignorando que el daemon del host está trasladando estas peticiones dinámicamente
a un mapeo atenuado no privilegiado (comúnmente UID `100000` y superiores). Si 
un script ofuscado escapa exitosamente del cgroup del contenedor, es confinado 
instantáneamente como un ID externo alto (100000), resultando en cero impacto 
sobre el host nativo o binarios del kernel [54, 56, 57].

**Setup Sub-Id:**
La arquitectura obedece a directivas integradas en los ficheros posix 
`/etc/subuid` y `/etc/subgid` [54, 58-60]. Un registro asimilado es:
```text
dockremap:231072:65536
```
Este renglón instruye un usuario ancla (e.g., `dockremap` generado dinámicamente
o cualquier sysadmin asignado) mapeado al offset inicial 231072, habilitado a 
escalar para cubrir las siguientes 65536 identidades consecutivas en secuencias 
ininterrumpidas (el contenedor UID 0 es host 231072, el contenedor UID 1 será 
host 231073, etc.) [54, 56, 58, 61]. Los rangos no pueden superponerse en ningún
punto [61, 62].

**Habilitación del Daemon:**
Edición obligatoria del archivo de persistencia `daemon.json` bajo 
`/etc/docker/daemon.json` [56, 63]:
```json
{
  "userns-remap": "default"
}
```
*   **Gotchas del Namespace:**
    *   **Inutilización del Almacén Inmutable:** Una vez reiniciado el systemctl
capas aufs/overlayfs, redes estáticas) quedará bloqueada en favor de una 
sub-carpeta estructurada matemáticamente con el respectivo UID, lo que obliga a 
reconstruir imágenes base [61, 64, 65].
    *   **Incompatibilidad Kernel Block:** Un usuario degradado está prohibido 
explícitamente de originar bloques Mknod dentro de la abstracción de root del 
contenedor. Herramientas basadas en dependencias estrictas Cgroups, 
configuraciones IPC / Host network (`--network=host`) o external volume drivers 
de red quedan invalidados o arrojarán colisiones severas [65-67]. 

### Solución 5: Modo Rootless Docker (Arquitectura Sin Precedentes)
Para mitigación completa, la bifurcación no radica en modificar al proceso 
descendente (el contenedor), sino degradar la arquitectura del ejecutor 
principal (el demonio `dockerd` originario), operándolo puramente desde una 
shell de usuario sin elevación pre-sistema [68]. Este modelo requiere soporte 
mandatorio de las primitivas `newuidmap/newgidmap` desde el núcleo y no requiere
de configuraciones previas manuales en un `dockerd` activo [47].
*   **Limitaciones Rigurosas:** Desactiva intrínsecamente puertos red de rango 
protegido (< 1024, HTTP 80/HTTPS 443), no procesa correctamente topologías 
inter-red de Cgroups avanzadas y puede mermar el rendimiento por su overhead 
estructural al reempaquetar subsistemas de namespace sin interactuar en la 
macroestructura predeterminada [47].

### Alternativa Base a Volúmenes Crudos (Named Volumes)
Para minimizar bloqueos severos generados por *Bind Mounts*, el ecosistema 
propugna estandarizar implementaciones mediante *Named Volumes*. Estos no 
definen caminos estáticos crudos (`-v ./path:/container/path`), sino 
identificadores controlados (`-v volume_name:/container/path`) [14, 27, 31, 69].
Los Named Volumes subcontratan la manipulación estricta de las flags de 
propietario a los dominios privados del propio demonio de Docker, reduciendo 
discrepancias cross-platform para bases de datos (típicamente PostgreSQL, Redis,
Mongo —quienes migran frecuentemente a GID 999) [27].
*   Las integraciones de bases de datos PostgreSQL o MySQL fallan con *EACCES* 
sistemáticamente al cruzar discos duros NTFS a Ext4 (en el entorno 
Hyper-V/Windows). Al anular Bind Mounts o forzando montaje WSL2 explícito 
(`\\wsl$\Ubuntu\home...`) con una declaración `type: volume` controlada, estos 
permisos críticos se autorresuelven [27, 69].

### Colisiones en Kubernetes: Seguridad Pod
El salto directo hacia orquestadores a gran escala introduce el error de 
lectura/escritura (`EACCES`). Todo objeto en K8s está intrínsecamente limitado 
por bloques de privilegios.
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secured-pod
spec:
  securityContext:
    runAsUser: 1000
    runAsGroup: 1000
    fsGroup: 1000
```
La asignación paramétrica `fsGroup` actúa directamente ordenando a la jerarquía 
Kubelet que la propiedad fundamental en un volumen persistente sea otorgada y 
forzada hacia dicho clúster grupal unificado, sorteando de base problemas de 
`Permission Denied` entre el engine subyacente y la API [70, 71].

## Tabla Comparativa Estructural de Resolución

| Contexto / Síntoma | Solución Mandatoria | Recomendación Crítica |
| :--- | :--- | :--- |
| Entornos Multiplataforma Locales y Windows / Fallo de acceso o logs retenidos 
[48] | Parametrizar CLI/Compose `--user` | Uso inyectado de 
`${UID:-1000}:${GID:-1000}` como contingente `.env` [48, 71]. |
| Carga de estáticos NGINX en flujos compilados [50] | Usuario persistente 
`Dockerfile` | Generar explícitamente cuenta no-root (e.g. `USER appuser`) 
complementando un Named Volume [50, 71, 72]. |
| Inicialización pre-ejecución Root-Level o DBs [27] | Patrón de Scripts 
(Entrypoint + `gosu`) | Usar `gosu` en reemplazo total de `su`/`sudo` para 
descartar overhead PIDs zombificados [51, 52]. |
| Aislamiento Multi-Tenant Empresarial Linux Server [56] | Mapeo Namespaces 
(`userns-remap`) | Manipular `/etc/docker/daemon.json` para encadenar las 
identidades a falsos root [56, 71]. |
| Artefactos bloqueados en CI/CD pipeline Gitlab/GitHub [73] | Forzar asignación
`--user` al build | Restringir el step del runner mediante `docker run --user 
$(id -u):$(id -g)` [71, 73]. |

## Checklist Pre-Deploy para Ambientes Multi-Stage

Antes de migrar instancias contenerizadas fuera del nodo de testing y liberar 
imágenes finales a registros de producción, una mitigación exhaustiva requiere 
evaluar:

*   **Identidad Estricta en Imágenes Base:** Verificar que en todos los ficheros
`Dockerfile` se haya incluido el aprovisionamiento nativo de variables mediante 
`groupadd` / `useradd` seguidos irrevocablemente por una asignación final a un 
entorno `USER` antes de las primitivas de `CMD` [49, 50].
*   **Inspección Ocular de ACLs y File Systems:** Ejecutar rutinas `ls -ln` 
sobre todos y cada uno de los directorios de persistencia definidos en las 
máquinas receptoras (VPS Linux o Clusters). Comprobar correspondencia biunívoca 
con las identidades virtuales `UID/GID` declaradas por los procesos internos 
`docker exec <container> id` [3, 10-12, 74].
*   **Abandono Inmediato de `chmod 777`:** Invalidar globalmente todo manual, 
pipeline o recomendación que haga uso de permisos extendidos sin barreras de 
seguridad, dado su vector incontrolable para desbordamientos e inserciones 
maliciosas cruzadas que anulan el modelo intrínseco de aislamientos por 
contenedores [4, 5, 11]. 
*   **Validaciones para Remapping:** Si `userns-remap` se aplica 
corporativamente por cumplimiento, garantizar la reserva manual o automática de 
nudos `/etc/subuid` libres de superposiciones atómicas [54, 59, 61, 62, 75]. En 
consecuencia, reemplazar mapeos dependientes con `Bind Mounts` hacia volúmenes 
controlados `Named Volumes`, o realizar preventivamente un traspaso del ID de 
usuario host empleando chown al nuevo offset proyectado (ej. `chown 
231072:231072 path/`) [61, 64, 76].

---

## Cross-links

- `principios-MOC` · reglas duras
- `knowledge-MOC` · catálogo knowledge
- `feedback-meta-errores-sesion-2026-05-18` · errores que este knowledge previene
