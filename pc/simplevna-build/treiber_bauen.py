"""Erzeugt Katalog und Signatur fuer den Windows-7-Treiber (treiber-win7/simplevna-cdc.inf).

Aufruf unter Windows 10/11 mit installiertem Windows SDK:  python treiber_bauen.py [Zertifikat.pfx Kennwort]
Ohne Zertifikat wird ein neues, selbst signiertes erzeugt (nur zum Testen). Das Ergebnis liegt in treiber-win7/ausgabe:
simplevna-cdc.inf, simplevna-cdc.cat, SimpleVNA-Treiber.cer (oeffentlicher Teil, kommt mit auf den Rechner).
Der private Schluessel (.pfx) gehoert nicht ins Repository.
"""
import shutil
import subprocess
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
QUELLE = HIER / "treiber-win7"
AUSGABE = QUELLE / "ausgabe"


def sdk(name):
    treffer = sorted(Path(r"C:\Program Files (x86)\Windows Kits\10\bin").glob(f"*/x64/{name}"))
    if not treffer:
        raise SystemExit(f"{name} fehlt: Windows SDK installieren.")
    return treffer[-1]


def main():
    AUSGABE.mkdir(exist_ok=True)
    for f in ("simplevna-cdc.inf", "simplevna-cdc.cdf", "simplevna-dfu.inf", "simplevna-dfu.cdf",
              "simplevna-dfu-lite.inf", "simplevna-dfu-lite.cdf", "treiber-binden-lite.ps1"):
        shutil.copy2(QUELLE / f, AUSGABE / f)
    for cdf in ("simplevna-cdc.cdf", "simplevna-dfu.cdf", "simplevna-dfu-lite.cdf"):
        subprocess.run([str(sdk("makecat.exe")), cdf], cwd=AUSGABE, check=True)
    if len(sys.argv) == 3:
        pfx, kennwort = sys.argv[1], sys.argv[2]
    else:
        pfx, kennwort = str(AUSGABE / "test.pfx"), "test"
        ps = ("$c = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=SimpleVNA USB-Treiber' -KeyAlgorithm RSA "
              "-KeyLength 2048 -HashAlgorithm SHA256 -NotAfter (Get-Date).AddYears(20) -CertStoreLocation Cert:\\CurrentUser\\My; "
              f"Export-PfxCertificate -Cert $c -FilePath '{pfx}' -Password (ConvertTo-SecureString 'test' -Force -AsPlainText) | Out-Null; "
              f"Export-Certificate -Cert $c -FilePath '{AUSGABE / 'SimpleVNA-Treiber.cer'}' | Out-Null")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    # SHA-1, weil Windows 7 ohne Update SHA-2-Signaturen nicht prueft
    for cat in ("simplevna-cdc.cat", "simplevna-dfu.cat", "simplevna-dfu-lite.cat"):
        subprocess.run([str(sdk("signtool.exe")), "sign", "/fd", "sha1", "/f", pfx, "/p", kennwort,
                        str(AUSGABE / cat)], check=True)
    print("Fertig:", AUSGABE)


if __name__ == "__main__":
    main()
