"""Ed25519-Signaturen (RFC 8032), rein in Python, ohne Zusatzpakete. GPL v3 oder neuer.

Damit prueft das Programm, dass eine Update-Information und die Pruefsummenliste wirklich von uns stammen,
egal ueber welchen Weg (GitHub oder Spiegel) und egal, wie es um die Zertifikate des Rechners steht.
Der oeffentliche Schluessel ist fest im Programm; der geheime liegt nur beim Herausgeber (nie im Repository).
Pruefen (verify) dauert wenige Zehntelsekunden, das reicht fuer eine Datei pro Update.
"""
import hashlib

PUBLIC_KEY_HEX = "3efc36746861d9460e47b2e8be6b3e16160de65cf7b1174a21ba310457d0a403"  # wird beim Einrichten des Signierschluessels eingetragen (tools/signieren.py schluessel)

_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x):
    return pow(x, _P - 2, _P)


_D = -121665 * _inv(121666) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _recover_x(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * _inv(_D * y * y + 1) % _P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _I % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


_GY = 4 * _inv(5) % _P
_GX = _recover_x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _add(p, q):
    a = (p[1] - p[0]) * (q[1] - q[0]) % _P
    b = (p[1] + p[0]) * (q[1] + q[0]) % _P
    c = 2 * p[3] * q[3] * _D % _P
    d = 2 * p[2] * q[2] % _P
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _mul(s, p):
    r = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            r = _add(r, p)
        p = _add(p, p)
        s >>= 1
    return r


def _equal(p, q):
    return (p[0] * q[2] - q[0] * p[2]) % _P == 0 and (p[1] * q[2] - q[1] * p[2]) % _P == 0


def _compress(p):
    zi = _inv(p[2])
    x, y = p[0] * zi % _P, p[1] * zi % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _decompress(b):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    x = _recover_x(y, sign)
    return None if x is None else (x, y, 1, x * y % _P)


def _h(m):
    return int.from_bytes(hashlib.sha512(m).digest(), "little")


def _secret(seed):
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public_key(seed):
    return _compress(_mul(_secret(seed)[0], _G))


def sign(seed, message):
    a, prefix = _secret(seed)
    pub = _compress(_mul(a, _G))
    r = _h(prefix + message) % _Q
    rs = _compress(_mul(r, _G))
    k = _h(rs + pub + message) % _Q
    return rs + ((r + k * a) % _Q).to_bytes(32, "little")


def verify(pub, message, sig):
    """True nur bei gueltiger Signatur. Jeder Fehler (falsche Laenge, kaputte Daten) ergibt False."""
    try:
        if len(sig) != 64 or len(pub) != 32:
            return False
        a = _decompress(pub)
        r = _decompress(sig[:32])
        s = int.from_bytes(sig[32:], "little")
        if a is None or r is None or s >= _Q:
            return False
        k = _h(sig[:32] + pub + message) % _Q
        return _equal(_mul(s, _G), _add(r, _mul(k, a)))
    except Exception:
        return False


def verify_program(message, sig):
    """Gegen den fest eingebauten Schluessel des Programms. Ohne eingetragenen Schluessel immer False."""
    try:
        pub = bytes.fromhex(PUBLIC_KEY_HEX)
    except ValueError:
        return False
    return bool(pub) and verify(pub, message, sig)
