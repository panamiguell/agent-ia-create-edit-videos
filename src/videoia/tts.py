"""Voz sintética con caché. Proveedores: silencio, pyttsx3 (Windows), espeak.

La caché (.cache/tts) evita volver a sintetizar escenas que no cambiaron.
"""
from __future__ import annotations

import hashlib
import shutil
import wave
from pathlib import Path

from . import ffutil
from .config import RAIZ

CACHE = RAIZ / ".cache" / "tts"


class TTSError(RuntimeError):
    pass


def duracion_estimada(texto: str, palabras_por_minuto: float) -> float:
    return len(texto.split()) * 60.0 / palabras_por_minuto + 0.3


def _silencio(texto: str, destino: Path, cfg: dict) -> None:
    dur = duracion_estimada(texto, cfg["velocidad"])
    sr = 24000
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"\x00\x00" * int(sr * dur))


def _pyttsx3(texto: str, destino: Path, cfg: dict) -> None:
    try:
        import pyttsx3
    except ImportError as e:
        raise TTSError("Falta pyttsx3: pip install -r requirements-opcional.txt") from e
    motor = pyttsx3.init()
    motor.setProperty("rate", cfg["velocidad"])
    if cfg.get("voz"):
        buscada = str(cfg["voz"]).lower()
        for v in motor.getProperty("voices"):
            if buscada in (v.name or "").lower() or buscada in (v.id or "").lower():
                motor.setProperty("voice", v.id)
                break
        else:
            raise TTSError(f"No hay una voz con '{cfg['voz']}'. Usa `videoia voces` para verlas.")
    motor.save_to_file(texto, str(destino))
    motor.runAndWait()
    if not destino.exists() or destino.stat().st_size == 0:
        raise TTSError("pyttsx3 no generó audio")


def _espeak(texto: str, destino: Path, cfg: dict) -> None:
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise TTSError("No encuentro espeak-ng en el PATH")
    voz = cfg.get("voz") or "es"
    ffutil.ejecutar([exe, "-v", voz, "-s", str(cfg["velocidad"]), "-w", str(destino), texto])


PROVEEDORES = {"silencio": _silencio, "pyttsx3": _pyttsx3, "espeak": _espeak}


def listar_voces() -> list[str]:
    try:
        import pyttsx3
    except ImportError:
        return ["(instala pyttsx3 para listar las voces del sistema)"]
    return [f"{v.name}  [{v.id}]" for v in pyttsx3.init().getProperty("voices")]


def sintetizar(texto: str, cfg_voz: dict) -> Path:
    """Devuelve la ruta de un .wav con `texto` hablado (usa la caché si existe)."""
    prov = cfg_voz["proveedor"]
    if prov not in PROVEEDORES:
        raise TTSError(f"Proveedor de voz desconocido: {prov}. Opciones: {sorted(PROVEEDORES)}")
    clave = hashlib.sha256(
        f"{prov}|{cfg_voz.get('voz')}|{cfg_voz['velocidad']}|{texto}".encode()
    ).hexdigest()[:20]
    CACHE.mkdir(parents=True, exist_ok=True)
    destino = CACHE / f"{prov}-{clave}.wav"
    if not destino.exists():
        tmp = destino.with_suffix(".tmp.wav")
        PROVEEDORES[prov](texto, tmp, cfg_voz)
        tmp.replace(destino)
    return destino
