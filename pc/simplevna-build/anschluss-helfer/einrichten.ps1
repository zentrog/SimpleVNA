# Muss einmal mit Administratorrechten laufen (der Installer macht das). Legt die geplante Aufgabe an, die jeder Benutzer
# dieses Rechners ohne weitere Windows-Rueckfrage starten darf. Sie kann nichts ausser den USB-Anschluss eines VNA zuruecksetzen.
param([string]$Skript = (Join-Path $PSScriptRoot 'anschluss-reset.ps1'))
$ErrorActionPreference = 'Stop'
$ordner = Join-Path $env:ProgramData 'SimpleVNA'
New-Item -ItemType Directory -Force -Path $ordner | Out-Null
# Die Skriptkopie liegt unter ProgramData und ist nur fuer Administratoren beschreibbar (sonst koennte jemand Code mit Systemrechten einschleusen)
$ziel = Join-Path $ordner 'anschluss-reset.ps1'
Copy-Item -Force $Skript $ziel
# SIDs statt Namen: die Gruppennamen sind auf jedem Windows je nach Sprache anders
icacls $ziel /inheritance:r /grant:r "*S-1-5-18:(F)" "*S-1-5-32-544:(F)" "*S-1-5-32-545:(RX)" | Out-Null
# Die Datei mit dem Anschluss darf jeder Benutzer beschreiben
$datei = Join-Path $ordner 'anschluss.txt'
if (-not (Test-Path $datei)) { Set-Content -Path $datei -Value '' }
icacls $datei /grant "*S-1-5-32-545:(M)" | Out-Null
$name = 'AnschlussReset'; $pfad = '\SimpleVNA\'
$aktion = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$ziel`""
$recht = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$einst = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
Register-ScheduledTask -TaskName $name -TaskPath $pfad -Action $aktion -Principal $recht -Settings $einst -Force | Out-Null
# Starten (nicht aendern) darf jeder angemeldete Benutzer
$dienst = New-Object -ComObject Schedule.Service
$dienst.Connect()
$aufgabe = $dienst.GetFolder('\SimpleVNA').GetTask($name)
$aufgabe.SetSecurityDescriptor('D:(A;;FA;;;SY)(A;;FA;;;BA)(A;;GRGX;;;AU)', 0)
Write-Output 'ok'
