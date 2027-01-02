# SimpleVNA: Treiber fuer den Update-Modus (DFU) des LiteVNA 64 (USB 2E3C:DF11) auf Windows 7, 8, 10 und 11 einrichten
# und ein schon angestecktes Geraet darauf umbinden. Braucht Administratorrechte. Wird vom Programm selbst gestartet,
# sobald ein Geraet im Update-Modus ohne Treiber gefunden wird ("Unbekanntes USB-Geraet"). Der Nutzer muss nichts tun.
$ErrorActionPreference = 'Continue'
$ordner = $PSScriptRoot
$cer = Join-Path $ordner 'SimpleVNA-Treiber.cer'
certutil -addstore -f Root $cer | Out-Null
certutil -addstore -f TrustedPublisher $cer | Out-Null
$inf = Join-Path $ordner 'simplevna-dfu-lite.inf'
# Windows 10/11: pnputil /add-driver, Windows 7/8: pnputil -i -a
if ([Environment]::OSVersion.Version -ge [Version]'10.0') { pnputil /add-driver $inf /install | Out-Null } else { pnputil -i -a $inf | Out-Null }
# pnputil legt den Treiber nur ab. Ein schon angestecktes Geraet bleibt ohne Treiber, bis es umgebunden wird.
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class SvNdLite {
  [DllImport("newdev.dll", SetLastError=true, CharSet=CharSet.Unicode)]
  public static extern bool UpdateDriverForPlugAndPlayDevices(IntPtr h, string hwid, string inf, uint flags, out bool reboot);
}
"@
$neustart = $false
[void][SvNdLite]::UpdateDriverForPlugAndPlayDevices([IntPtr]::Zero, 'USB\VID_2E3C&PID_DF11', $inf, 1, [ref]$neustart)
