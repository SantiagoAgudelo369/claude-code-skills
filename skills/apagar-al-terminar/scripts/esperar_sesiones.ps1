# Espera a que ninguna otra sesion de Claude Code (app de escritorio) este trabajando.
# Fuente: cada sesion publica su estado en ~/.claude/sessions/<pid>.json ("status":"busy" mientras trabaja).
# Sale con LISTO cuando ninguna otra sesion viva lleva -EstableSeg segundos seguidos ocupada,
# o con SIGUE al cumplir -MaxSeg (para volver a llamarlo sin pasarse del limite de 10 min de la herramienta).
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File esperar_sesiones.ps1 -MiPid <pid de esta sesion>
# Respaldo independiente: -MaxSeg 0 (sin limite) -Apagar -Log <archivo>, lanzado fuera del arbol de la sesion
# (Win32_Process.Create) para que apague aunque la sesion de Claude muera. Cancelar el apagado: shutdown /a
param(
    [int]$MiPid = 0,
    [int]$Intervalo = 15,
    [int]$EstableSeg = 90,
    [int]$MaxSeg = 570,
    [switch]$Apagar,
    [string]$Log = ''
)

$dir = Join-Path $env:USERPROFILE '.claude\sessions'
$inicio = Get-Date
$quietDesde = $null
# 26-oct: centinela para que la PRIMERA lectura siempre quede escrita, aunque no haya ninguna ocupada
$ultimo = '<inicio>'
$ultimoAviso = Get-Date

# 26-oct: mientras espera para apagar, pide a Windows que no se suspenda por inactividad
# (ES_CONTINUOUS | ES_SYSTEM_REQUIRED). Si el portatil se duerme, el vigilante tambien y el apagado nunca llega.
if ($Apagar) {
    try {
        Add-Type -Namespace Apagado -Name Energia -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);' -ErrorAction Stop
        [void][Apagado.Energia]::SetThreadExecutionState([uint32]2147483649)
    } catch { }
}

function Decir([string]$m) {
    $m
    if ($Log) { Add-Content -Path $Log -Value $m -Encoding UTF8 }
}

function Leer-Ocupadas {
    $ocupadas = @()
    foreach ($f in Get-ChildItem (Join-Path $dir '*.json') -ErrorAction SilentlyContinue) {
        try { $j = Get-Content $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
        if (-not $j.pid -or $j.pid -eq $MiPid) { continue }
        # pid reusado por Windows (08-oct: el 33208 paso a ser SDXHelper.exe): solo cuenta si sigue siendo claude
        $proc = Get-Process -Id $j.pid -ErrorAction SilentlyContinue
        if (-not $proc -or $proc.ProcessName -ne 'claude') { continue }
        if ($j.status -eq 'busy') { $ocupadas += ('{0} [{1}]' -f $j.name, $j.pid) }
        elseif (-not $j.status -and $j.startedAt) {
            # 13-oct: una sesion recien abierta no publica estado durante unos segundos; cuenta como ocupada sus primeros 120 s
            $edad = ([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - [int64]$j.startedAt) / 1000
            if ($edad -lt 120) { $ocupadas += ('{0} [{1}] arrancando' -f $j.name, $j.pid) }
        }
    }
    return ,$ocupadas
}

while ($true) {
    $ahora = Get-Date
    $ocupadas = Leer-Ocupadas
    $resumen = ($ocupadas | Sort-Object) -join ' | '
    if ($resumen -ne $ultimo) {
        if ($ocupadas.Count -eq 0) { Decir ('{0} ninguna ocupada, confirmando {1} s' -f $ahora.ToString('HH:mm:ss'), $EstableSeg) }
        else { Decir ('{0} ocupadas ({1}): {2}' -f $ahora.ToString('HH:mm:ss'), $ocupadas.Count, $resumen) }
        $ultimo = $resumen
        $ultimoAviso = $ahora
    } elseif (($ahora - $ultimoAviso).TotalSeconds -ge 600) {
        # 26-oct: latido cada 10 min para que el registro muestre que sigue vivo y que espera
        Decir ('{0} sigue esperando: {1}' -f $ahora.ToString('HH:mm:ss'), $(if ($resumen) { $resumen } else { 'ninguna ocupada' }))
        $ultimoAviso = $ahora
    }
    if ($ocupadas.Count -eq 0) {
        if (-not $quietDesde) { $quietDesde = $ahora }
        elseif (($ahora - $quietDesde).TotalSeconds -ge $EstableSeg) {
            Decir ('{0} LISTO: ninguna sesion ocupada durante {1} s' -f $ahora.ToString('HH:mm:ss'), $EstableSeg)
            if ($Apagar) {
                $out = & shutdown.exe /s /t 30 /c "Todas las sesiones de Claude terminaron. Para cancelar: shutdown /a" 2>&1
                Decir ('{0} shutdown /s /t 30 -> codigo {1} {2}' -f (Get-Date).ToString('HH:mm:ss'), $LASTEXITCODE, ($out -join ' '))
            }
            exit 0
        }
    } else {
        $quietDesde = $null
    }
    if ($MaxSeg -gt 0 -and ($ahora - $inicio).TotalSeconds -ge $MaxSeg) {
        Decir ('{0} SIGUE: {1}' -f $ahora.ToString('HH:mm:ss'), $(if ($resumen) { $resumen } else { 'en confirmacion' }))
        exit 2
    }
    Start-Sleep -Seconds $Intervalo
}
