# SimpleVNA: USB-Treiber unter Windows 7/8 einrichten und bereits angesteckte Geraete auf ihn umbinden.
# Braucht Administratorrechte. Wird vom Installer und, falls Windows den Treiber des Update-Modus wieder
# durch den ST-Treiber ersetzt hat (dfu-util meldet LIBUSB_ERROR_NOT_SUPPORTED), vom Programm selbst gestartet.
$ErrorActionPreference = 'Continue'
$ordner = $PSScriptRoot
$cer = Join-Path $ordner 'SimpleVNA-Treiber.cer'
certutil -addstore -f Root $cer | Out-Null
certutil -addstore -f TrustedPublisher $cer | Out-Null
pnputil -i -a (Join-Path $ordner 'simplevna-cdc.inf') | Out-Null
pnputil -i -a (Join-Path $ordner 'simplevna-dfu.inf') | Out-Null
# pnputil legt den Treiber nur ab. Ein schon angestecktes Geraet bleibt am alten Treiber, bis es umgebunden wird.
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class SvNd {
  [DllImport("newdev.dll", SetLastError=true, CharSet=CharSet.Unicode)]
  public static extern bool UpdateDriverForPlugAndPlayDevices(IntPtr h, string hwid, string inf, uint flags, out bool reboot);
}
"@
$neustart = $false
foreach ($paar in @(@('USB\VID_0483&PID_DF11', 'simplevna-dfu.inf'))) {
  [void][SvNd]::UpdateDriverForPlugAndPlayDevices([IntPtr]::Zero, $paar[0], (Join-Path $ordner $paar[1]), 1, [ref]$neustart)
}
