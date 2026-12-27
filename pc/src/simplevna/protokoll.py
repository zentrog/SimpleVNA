"""Messprotokoll als einzelne HTML-Datei (Bild eingebettet). Laesst sich in jedem Browser ansehen und als PDF
drucken, auf Windows, Linux, Raspberry Pi und Mac gleich."""
from .i18n import _t

import base64
import html
import time


def erzeuge(titel, version, geraet, kalibrierung, urteil, zeilen, erklaerung, schritte, bild_png=None, notiz=""):
    h = html.escape
    teile = [
        _t("<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'>"),
        _t('<title>{0} - Messprotokoll</title>').format(h(titel)),
        _t("<style>body{font-family:Segoe UI,Arial,sans-serif;max-width:820px;margin:24px auto;padding:0 16px;color:#111}"
        "h1{font-size:22px;margin-bottom:2px}.dim{color:#555;font-size:13px}table{border-collapse:collapse;width:100%;"
        "margin:12px 0}td{border-bottom:1px solid #ddd;padding:6px 8px;vertical-align:top}td:first-child{color:#555;"
        "width:42%}.urteil{font-size:20px;font-weight:700;margin:14px 0 4px}img{max-width:100%;border:1px solid #ccc}"
        "@media print{body{margin:0}}</style></head><body>"),
        f"<h1>{h(titel)}</h1>",
        _t("<div class='dim'>Messprotokoll vom {0} · SimpleVNA {1}</div>").format(time.strftime('%d.%m.%Y %H:%M'), h(version)),
        "<table>",
        _t('<tr><td>Messgerät</td><td>{0}</td></tr>').format(h(geraet or _t('unbekannt'))),
        _t('<tr><td>Kalibrierung</td><td>{0}</td></tr>').format(h(kalibrierung)),
        "</table>",
        _t("<div class='urteil'>{0}</div>").format(h(urteil)),
    ]
    if bild_png:
        teile.append(_t("<img alt='Kurve' src='data:image/png;base64,") + base64.b64encode(bild_png).decode("ascii") + "'>")
    if zeilen:
        teile.append("<table>" + "".join(f"<tr><td>{h(str(a))}</td><td>{h(str(b))}</td></tr>" for a, b in zeilen)
                     + "</table>")
    if erklaerung:
        teile.append("<p>" + h(erklaerung).replace("\n", "<br>") + "</p>")
    if schritte:
        teile.append(_t("<h3>Das kannst du tun</h3><ol>") + "".join(f"<li>{h(s)}</li>" for s in schritte) + "</ol>")
    if notiz.strip():
        teile.append("<h3>Notiz</h3><p>" + h(notiz).replace("\n", "<br>") + "</p>")
    teile.append(_t("<p class='dim'>Die Auswertung ist eine Einschätzung und ersetzt keine Prüfung durch Fachleute. "
                 "Es gilt der Haftungsausschluss von SimpleVNA.</p></body></html>"))
    return "".join(teile)
