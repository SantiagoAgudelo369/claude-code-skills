---
name: apagar-al-terminar
description: "Vigila las sesiones de Claude Code abiertas en la app de escritorio de Windows y, cuando todas terminan, programa el apagado del PC a 30 segundos (o lo suspende). Usar cuando pidan 'apaga el PC cuando terminen las sesiones', 'cuando acabes apaga', 'supervisa y apaga' o algo parecido. Trae el script probado, un respaldo que apaga aunque la sesión muera y los errores que ya costaron."
---

# Apagar el PC cuando todas las sesiones terminen

## Cómo se sabe si una sesión trabaja

- **Fuente principal:** `~/.claude/sessions/<pid>.json`, campo `status`. `busy` cuenta también los agentes y tareas
  en segundo plano de esa sesión. `idle` y `waiting` (esperando respuesta) cuentan como terminada.
- **Segunda señal:** la herramienta `ListAgents`.
- **No sirve:** el `isRunning` de la lista de sesiones de la app, porque solo mira el turno visible. Marcó como
  terminada una sesión con un agente corriendo.

## Pasos

1. **Pid de esta sesión y foto inicial.** Buscar en `~/.claude/sessions/*.json` el que tenga el `sessionId` de esta
   sesión, y ver si quedó un vigilante viejo vivo:

```powershell
Get-ChildItem "$env:USERPROFILE\.claude\sessions\*.json" | ForEach-Object { $j = Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json; $p = Get-Process -Id $j.pid -ErrorAction SilentlyContinue; '{0,-6} claude={1,-5} {2,-8} {3} sesion={4}' -f $j.pid, ($p -and $p.ProcessName -eq 'claude'), $j.status, $j.name, $j.sessionId.Substring(0,8) }
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'esperar_sesiones' } | ForEach-Object { "vigilante viejo vivo: pid $($_.ProcessId)" }
```

2. **Respaldo que apaga solo.** Se lanza con `Win32_Process.Create` para que quede fuera del árbol de procesos de la
   sesión y apague aunque la sesión muera. Espera 180 s de calma:

```powershell
$s = "$env:USERPROFILE\.claude\skills\apagar-al-terminar\scripts\esperar_sesiones.ps1"
$dirLog = "$env:TEMP\apagar-al-terminar"
New-Item -ItemType Directory -Force $dirLog | Out-Null
$log = Join-Path $dirLog ("respaldo-" + (Get-Date -Format 'yyyy-MM-dd-HHmm') + ".log")
$cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$s`" -MiPid 0 -MaxSeg 0 -EstableSeg 180 -Apagar -Log `"$log`""
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd }
```

   `-MiPid` saca esa sesión de la cuenta. Con la orden "cuando acabes, apaga" va `-MiPid 0`, para que espere también a
   esta sesión. Con "apaga cuando terminen las otras" va el pid propio.

3. **Vigilante de esta sesión** (90 s de calma, sin apagar), para avisar al terminar:
   - Normal: en segundo plano con `-MaxSeg 0`.
   - Con un `/goal` activo: en primer plano con `-MaxSeg 570` y timeout de 600000, repitiendo mientras salga `SIGUE`
     (código 2). En segundo plano el hook de Stop despertaría la sesión en bucle.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.claude\skills\apagar-al-terminar\scripts\esperar_sesiones.ps1" -MiPid <PID> -MaxSeg 0
```

4. **Cuando salga LISTO:** revisar otra vez y apagar en el mismo comando:

```powershell
$ocupadas = Get-ChildItem "$env:USERPROFILE\.claude\sessions\*.json" | ForEach-Object { Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json } | Where-Object { $_.pid -ne <PID> -and $_.status -eq 'busy' -and ((Get-Process -Id $_.pid -ErrorAction SilentlyContinue).ProcessName -eq 'claude') }
if ($ocupadas) { "NO APAGO: " + (($ocupadas | ForEach-Object { $_.name }) -join ', ') } else { shutdown.exe /s /t 30 /c "Todas las sesiones de Claude terminaron. Para cancelar: shutdown /a"; "codigo $LASTEXITCODE" }
```

   Código 0 = programado. 1190 = ya había uno (lo puso el respaldo).

## Suspender

Si algo programado tiene que seguir corriendo en el PC, conviene ofrecer suspender. Apagado no corre nada hasta que
se prenda y se inicie sesión; suspendido tampoco, pero al abrir la tapa todo sigue solo sin iniciar sesión otra vez.

- No usar `rundll32 powrprof.dll,SetSuspendState`: con la hibernación activa (`powercfg /a`) ese comando hiberna.
- El respaldo con `-Apagar` solo sabe apagar: si se elige suspender, no se lanza (o se detiene si ya corría):

```powershell
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'esperar_sesiones' -and $_.CommandLine -match '-Apagar' } | ForEach-Object { Stop-Process -Id $_.ProcessId; "respaldo detenido: pid $($_.ProcessId)" }
```

- Cuando el vigilante sale LISTO:

```powershell
$ocupadas = Get-ChildItem "$env:USERPROFILE\.claude\sessions\*.json" | ForEach-Object { Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json } | Where-Object { $_.pid -ne <PID> -and $_.status -eq 'busy' -and ((Get-Process -Id $_.pid -ErrorAction SilentlyContinue).ProcessName -eq 'claude') }
if ($ocupadas) { "NO SUSPENDO: " + (($ocupadas | ForEach-Object { $_.name }) -join ', ') } else { Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.Application]::SetSuspendState([System.Windows.Forms.PowerState]::Suspend, $false, $false) }
```

## Qué decir

- Al armar: qué sesiones faltan, el pid del respaldo y el comando para cancelar: `shutdown /a`.
- Avisar si una sesión se abrió hace poco: 90 s de calma con todo quieto bastan para apagar.
- Al apagar: hora del `shutdown`, hora en que se apaga (+30 s) y cuándo terminó cada sesión.

## Errores que ya costaron

- Windows reusa pids: el script solo cuenta procesos que se llamen `claude`. Un pid viejo pasó a ser otro programa.
- Una sesión recién abierta trae `status` vacío unos segundos: cuenta como ocupada sus primeros 120 s.
- PowerShell 5.1 lee un `.ps1` sin BOM como ANSI: el script va en ASCII puro.
- Si el portátil se suspende, el vigilante también y el apagado nunca llega. El respaldo llama a
  `SetThreadExecutionState` para que Windows no se suspenda por inactividad mientras espera. Cerrar la tapa sí lo
  puede suspender.
- El registro del respaldo aparece unos 10 s después de lanzarlo. Antes de decir "no detectó nada", leer los
  registros de `%TEMP%\apagar-al-terminar\`.
- Las sesiones de segundos que corren al terminar cada respuesta (los `claude -p` de los hooks) cuentan como trabajo
  y el vigilante las espera. Es lo correcto.
- Lanzar el respaldo con el pid propio cuando la orden era "cuando acabes, apaga": a los 10 s ya decía "ninguna
  ocupada" con la sesión a mitad de trabajo.
- No ve trabajo lanzado aparte por una sesión (un render, una descarga, una transcripción en un proceso suelto). Para
  eso, antes del respaldo, un script que espere a ese proceso y mantenga el PC despierto.
- `Win32_Process.Create` no lanza el alias de Python de la Microsoft Store (`WindowsApps\pythonw3.11.exe`): devuelve
  código 8. Se lanza un `powershell.exe` con `Start-Process` del alias adentro.
- Un mensaje del usuario a mitad de un comando en primer plano lo pasa a segundo plano; detener esa copia antes de
  relanzar para no tener dos vigilantes.
