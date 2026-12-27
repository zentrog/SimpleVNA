"""Gemeinsames Oeffnen von https-Adressen, robust gegen fehlende Zertifikate. GPL v3 oder neuer.

Python prueft Zertifikate gegen den Speicher des Systems. Fehlt dort ein Stammzertifikat (z.B. auf einem Windows-Rechner,
der seine Zertifikate lange nicht aktualisiert hat) oder faengt ein Virenscanner/Proxy den Verkehr ab, kommt
"unable to get local issuer certificate". Deshalb gilt hier IMMER beides zusammen: der Systemspeicher (fuer Firmen-
und Scanner-Zertifikate) UND die mitgelieferte Sammlung (certifi). Die Pruefung bleibt dabei immer an.
"""
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request

from .i18n import _t

_ctx = None


def kontext():
    """SSL-Kontext mit Systemspeicher plus mitgelieferten Zertifikaten (einmal gebaut)."""
    global _ctx
    if _ctx is None:
        ctx = ssl.create_default_context()
        try:
            import certifi
            ctx.load_verify_locations(cafile=certifi.where())
        except Exception:  # certifi fehlt oder Datei unlesbar -> nur der Systemspeicher
            pass
        _ctx = ctx
    return _ctx


def _is_cert_error(exc):
    if isinstance(exc, ssl.SSLCertVerificationError):
        return True
    return isinstance(exc, urllib.error.URLError) and isinstance(getattr(exc, "reason", None), ssl.SSLCertVerificationError)


def urlopen(req, timeout=15):
    """Wie urllib.request.urlopen, aber mit dem gemeinsamen Kontext."""
    return urllib.request.urlopen(req, timeout=timeout, context=kontext())


def erklaere(exc, handlink):
    """Fehler beim Suchen/Laden -> verstaendlicher Text fuer Einsteiger mit Ausweg per Hand und technischer Angabe."""
    tech = _t('Technische Angabe: {0}').format(getattr(exc, "reason", None) or exc)
    if _is_cert_error(exc):
        text = _t("Die sichere Verbindung konnte nicht geprüft werden (Zertifikatsfehler). Das liegt fast immer am Rechner, "
                  "nicht am Programm: Auf Windows fehlen manchmal aktuelle Zertifikate (dann hilft Windows Update), oder ein "
                  "Virenscanner oder eine Firewall greift in die verschlüsselte Verbindung ein. Wenn dein Virenscanner eine "
                  "„HTTPS-Prüfung“ hat, nimm SimpleVNA davon aus.")
    elif isinstance(exc, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError)):
        text = _t("Keine Internetverbindung, oder der Server ist gerade nicht erreichbar. Bitte die Verbindung prüfen und in "
                  "ein paar Minuten noch einmal versuchen.")
    else:
        text = _t("Die Suche ist leider fehlgeschlagen.")
    return text + "\n" + _t('Die neue Version gibt es auch von Hand: {0}').format(handlink) + "\n" + tech


def diagnose(hosts=("api.github.com", "github.com", "do1anb.de")):
    """Kurzer Verbindungstest fuer den Support: Text mit einer Zeile je Pruefung."""
    z = []
    z.append(_t('System: {0}').format(sys.platform))
    z.append(_t('Datum und Uhrzeit des Rechners: {0}').format(time.strftime("%Y-%m-%d %H:%M")))
    try:
        import certifi
        z.append(_t('Mitgelieferte Zertifikate: ja ({0})').format(certifi.__version__))
    except Exception:
        z.append(_t("Mitgelieferte Zertifikate: nein"))
    for host in hosts:
        for name, ctx in ((_t("Systemspeicher"), ssl.create_default_context()), (_t("mit mitgelieferten Zertifikaten"), kontext())):
            try:
                with socket.create_connection((host, 443), timeout=10) as s, ctx.wrap_socket(s, server_hostname=host):
                    z.append(f"{host} ({name}): " + _t("ok"))
            except Exception as exc:
                z.append(f"{host} ({name}): " + _t("Fehler") + f" {exc}")
    return "\n".join(z)
