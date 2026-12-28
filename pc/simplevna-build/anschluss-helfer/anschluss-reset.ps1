# Wird als geplante Aufgabe "SimpleVNA\AnschlussReset" mit Systemrechten gestartet (Windows).
# Macht einen festhaengenden USB-Anschluss eines VNA frei: Treiber aus- und wieder einschalten, wie Kabel abziehen und anstecken.
# Der Anschluss steht in %ProgramData%\SimpleVNA\anschluss.txt (vom Programm geschrieben). Angefasst werden nur serielle
# Anschluesse mit den USB-Kennungen der von SimpleVNA unterstuetzten Geraete; alles andere wird ignoriert.
$ErrorActionPreference = 'Stop'
$ordner = Join-Path $env:ProgramData 'SimpleVNA'
$datei = Join-Path $ordner 'anschluss.txt'
$log = Join-Path $ordner 'anschluss-reset.log'
function Schreib($t) { Add-Content -Path $log -Value ("{0:s} {1}" -f (Get-Date), $t) }
try {
    $port = (Get-Content -Path $datei -TotalCount 1).Trim()
    if ($port -notmatch '^COM\d{1,3}$') { Schreib "ungueltiger Anschluss '$port'"; exit 2 }
    $erlaubt = 'VID_04B4&PID_0008', 'VID_0483&PID_5740', 'VID_1209&PID_0001', 'VID_16C0&PID_0483'
    $geraete = Get-PnpDevice -Class Ports | Where-Object {
        $id = $_.InstanceId; $_.FriendlyName -like "*($port)*" -and ($erlaubt | Where-Object { $id -like "*$_*" }) }
    if (-not $geraete) { Schreib "kein passendes Geraet an $port"; exit 3 }
    foreach ($g in $geraete) {
        Schreib "setze $($g.InstanceId) zurueck"
        Disable-PnpDevice -InstanceId $g.InstanceId -Confirm:$false
        Start-Sleep -Seconds 2
        Enable-PnpDevice -InstanceId $g.InstanceId -Confirm:$false
    }
    Schreib "fertig"
    exit 0
} catch { Schreib "Fehler: $($_.Exception.Message)"; exit 1 }
