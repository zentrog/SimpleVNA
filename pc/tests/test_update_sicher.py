"""Update-Absicherung ohne Netz: Signatur, Zertifikatskontext, Rueckfall auf den Spiegel, Manipulationsschutz.
Aufruf: python pc/tests/test_update_sicher.py   (laeuft auf Windows, Linux, Raspberry Pi und Mac gleich)."""
import hashlib
import json
import os
import ssl
import sys
import tempfile
import urllib.error
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
os.environ["SIMPLEVNA_LANG"] = "de"

from simplevna import core, netz, signatur, update  # noqa: E402

SEED = hashlib.sha256(b"nur-fuer-den-test").digest()
ORIGINAL_SCHLUESSEL = signatur.PUBLIC_KEY_HEX


def _schluessel_setzen():
    signatur.PUBLIC_KEY_HEX = signatur.public_key(SEED).hex()


class Antwort:
    def __init__(self, data):
        self.data, self.headers = data, {"Content-Length": str(len(data))}

    def read(self, n=-1):
        out, self.data = (self.data, b"") if n is None or n < 0 else (self.data[:n], self.data[n:])
        return out

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_rfc8032_vektoren():
    seed = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    pub = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
    assert signatur.public_key(seed) == pub
    assert signatur.sign(seed, b"") == sig
    assert signatur.verify(pub, b"", sig)
    assert not signatur.verify(pub, b"x", sig)
    assert not signatur.verify(pub, b"", sig[:-1] + b"\x00")
    assert not signatur.verify(pub, b"", sig[:10])


def test_programmschluessel_ist_eingetragen():
    assert len(bytes.fromhex(ORIGINAL_SCHLUESSEL)) == 32, "PUBLIC_KEY_HEX fehlt (signieren.py schluessel)"


def test_kontext_prueft_immer():
    ctx = netz.kontext()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname


def test_zertifikatsfehler_wird_erklaert():
    exc = urllib.error.URLError(ssl.SSLCertVerificationError(1, "unable to get local issuer certificate"))
    text = netz.erklaere(exc, "https://beispiel")
    assert "Zertifikat" in text and "https://beispiel" in text and "local issuer" in text


def _spiegel(tmp, tag="1.99", fehler_signatur=False, datei=b"inhalt"):
    sums = f"{hashlib.sha256(datei).hexdigest()}  SimpleVNA-Setup-{tag}.exe\n".encode()
    base = update.MIRROR_BASE
    latest = json.dumps({"tag_name": tag, "body": "n", "assets": [
        {"name": f"SimpleVNA-Setup-{tag}.exe", "browser_download_url": f"{base}{tag}/SimpleVNA-Setup-{tag}.exe"},
        {"name": "SHA256SUMS.txt", "browser_download_url": f"{base}{tag}/SHA256SUMS.txt"},
        {"name": "SHA256SUMS.txt.sig", "browser_download_url": f"{base}{tag}/SHA256SUMS.txt.sig"}]}).encode()
    sig_sums = signatur.sign(SEED, sums if not fehler_signatur else b"anderes")
    return {base + "latest.json": latest, base + "latest.json.sig": signatur.sign(SEED, latest),
            f"{base}{tag}/SHA256SUMS.txt": sums, f"{base}{tag}/SHA256SUMS.txt.sig": sig_sums,
            f"{base}{tag}/SimpleVNA-Setup-{tag}.exe": datei}


def _mit_netz(dateien, fn):
    """GitHub ist unerreichbar (Zertifikatsfehler), nur der Spiegel antwortet."""
    alt_open, alt_dir = update._open, core.data_dir
    cert = urllib.error.URLError(ssl.SSLCertVerificationError(1, "unable to get local issuer certificate"))

    def fake(url):
        if url in dateien:
            return Antwort(dateien[url])
        raise cert
    update._open = fake
    with tempfile.TemporaryDirectory() as tmp:
        core.data_dir = lambda: Path(tmp)
        try:
            return fn()
        finally:
            update._open, core.data_dir = alt_open, alt_dir


def test_rueckfall_auf_spiegel_bei_zertifikatsfehler():
    _schluessel_setzen()
    rel = _mit_netz(_spiegel(None), update.check)
    assert rel and rel["spiegel"]
    assert any(n == "SHA256SUMS.txt.sig" for n in rel["assets"])


def test_gefaelschte_update_information_wird_abgelehnt():
    _schluessel_setzen()
    d = _spiegel(None)
    d[update.MIRROR_JSON] = d[update.MIRROR_JSON].replace(b'"1.99"', b'"2.00"')
    try:
        _mit_netz(d, update.check)
    except (OSError, ValueError):
        return
    raise AssertionError("gefaelschte latest.json wurde angenommen")


def test_download_vom_spiegel_und_manipulation():
    _schluessel_setzen()
    d = _spiegel(None)   # die Pruefkette haengt nicht vom Paketnamen der Plattform ab
    rel = update.parse(json.loads(d[update.MIRROR_JSON]), spiegel=True)
    ziel = _mit_netz(d, lambda: update.download(rel, "SimpleVNA-Setup-1.99.exe").read_bytes())
    assert ziel == b"inhalt"
    d2 = _spiegel(None, fehler_signatur=True)
    rel2 = update.parse(json.loads(d2[update.MIRROR_JSON]), spiegel=True)
    try:
        _mit_netz(d2, lambda: update.download(rel2, "SimpleVNA-Setup-1.99.exe"))
    except (OSError, ValueError):
        return
    raise AssertionError("falsche Signatur der Pruefsummen wurde angenommen")


def test_ohne_signatur_wird_nichts_geladen():
    """Eine Veroeffentlichung ohne SHA256SUMS.txt.sig (auch bei GitHub) wird nie benutzt."""
    _schluessel_setzen()
    d = _spiegel(None)
    info = json.loads(d[update.MIRROR_JSON])
    info["assets"] = [a for a in info["assets"] if a["name"] != "SHA256SUMS.txt.sig"]
    rel = update.parse(info, spiegel=True)
    rel["spiegel"] = False   # so sieht eine GitHub-Veroeffentlichung aus
    d.pop(update.MIRROR_BASE + "1.99/SHA256SUMS.txt.sig")
    try:
        _mit_netz(d, lambda: update._download(rel, "SimpleVNA-Setup-1.99.exe", lambda p: None))
    except OSError as e:
        assert "nicht signiert" in str(e)
        return
    raise AssertionError("unsignierte Veroeffentlichung wurde angenommen")


if __name__ == "__main__":
    fehler = 0
    laeufe = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in laeufe:
        try:
            fn()
            print("ok    ", name)
        except Exception as e:
            fehler += 1
            print("FEHLER", name, type(e).__name__, e)
    print(len(laeufe) - fehler, "von", len(laeufe), "in Ordnung")
    sys.exit(1 if fehler else 0)
