"""Abstimmton: je besser das SWR, desto hoeher. GPL v3 oder neuer.

Windows piept ueber winsound. Linux und macOS spielen eine kurze WAV-Datei mit dem
Abspieler des Systems (pw-play, paplay, aplay bzw. afplay). So braucht das Paket keine
weiteren Qt-Teile. Unter Linux laesst sich das Ausgabegeraet waehlen (ueber pactl).
"""
import io
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

from . import core

RATE = 44100
LENGTH = 0.15  # Sekunden
PLAYERS = ("afplay",) if sys.platform == "darwin" else ("pw-play", "paplay", "aplay")
LINUX = sys.platform.startswith("linux")

_busy = threading.Event()
_player = None  # Pfad zum Abspieler, "" wenn keiner da
_folder = None
_output = None  # gewaehltes Ausgabegeraet (Linux), "" = Standard des Systems


def _find_player():
    global _player
    if _player is None:
        _player = next((p for p in map(shutil.which, PLAYERS) if p), "")
    return _player


def available():
    return sys.platform == "win32" or bool(_find_player())


def can_choose():
    """Ausgabegeraet waehlbar? Nur unter Linux mit PulseAudio oder PipeWire."""
    return LINUX and bool(shutil.which("pactl")) and Path(_find_player()).name in ("pw-play", "paplay")


def outputs():
    """Ausgabegeraete: Liste von dict(name, text, mute). Leer, wenn nicht ermittelbar."""
    if not can_choose():
        return []
    try:
        out = subprocess.run(["pactl", "-f", "json", "list", "sinks"], capture_output=True, text=True, timeout=3)
        return [{"name": s["name"], "text": s.get("description") or s["name"], "mute": bool(s.get("mute"))}
                for s in json.loads(out.stdout or "[]")]
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return []


def default_output():
    """Name des Standardgeraets des Systems oder ''."""
    try:
        return subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True,
                              timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _settings():
    return core.data_dir() / "ton.json"


def output():
    global _output
    if _output is None:
        try:
            _output = str(json.loads(_settings().read_text(encoding="utf-8"))["output"])
        except (OSError, ValueError, KeyError, TypeError):
            _output = ""
    return _output


def set_output(name):
    global _output
    _output = name or ""
    _settings().write_text(json.dumps({"output": _output}), encoding="utf-8")


def pitch(swr):
    return int(250 + 1750 / max(1.0, swr) ** 1.5)


def wav(freq):
    """Sinus mit kurzem Ein- und Ausblenden (gegen Knacken), 16 Bit mono."""
    n = int(RATE * LENGTH)
    fade = int(RATE * 0.01)
    frames = b"".join(struct.pack("<h", int(0.35 * 32767 * min(1.0, i / fade, (n - i) / fade)
                                            * math.sin(2 * math.pi * freq * i / RATE))) for i in range(n))
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(frames)
    return out.getvalue()


def _file(freq):
    """WAV je Tonhoehe einmal anlegen und wiederverwenden."""
    global _folder
    if _folder is None:
        _folder = Path(tempfile.mkdtemp(prefix="simplevna-ton-"))
    path = _folder / f"{freq}.wav"
    if not path.exists():
        path.write_bytes(wav(freq))
    return path


def _command(freq):
    cmd = [_player]
    if can_choose() and output():
        cmd += ["--target", output()] if Path(_player).name == "pw-play" else [f"--device={output()}"]
    return cmd + [str(_file(freq))]


def _sound(freq):
    try:
        if sys.platform == "win32":
            import winsound

            winsound.Beep(freq, int(LENGTH * 1000))
        else:
            subprocess.run(_command(freq), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=3)
    except (RuntimeError, OSError, subprocess.SubprocessError):  # kein Tongeraet
        pass


def _play(freqs):
    try:
        for i, f in enumerate(freqs):
            if i:
                time.sleep(0.12)
            _sound(f)
    finally:
        _busy.clear()


def beep(swr):
    if not available() or _busy.is_set():
        return
    _busy.set()
    threading.Thread(target=_play, args=([pitch(swr)],), daemon=True).start()


def test():
    """Tonleiter von schlechtem zu gutem SWR, so wie sie beim Abstimmen klingt."""
    if not available() or _busy.is_set():
        return
    _busy.set()
    threading.Thread(target=_play, args=([pitch(s) for s in (3.0, 2.0, 1.5, 1.2, 1.0)],), daemon=True).start()
