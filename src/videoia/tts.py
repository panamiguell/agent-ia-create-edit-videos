"""Voz sintética con caché. Proveedores: piper (recomendado), silencio, pyttsx3, espeak.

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
VOCES = RAIZ / ".cache" / "voces"
URL_VOCES = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
# Voces de Piper con su huella SHA-256 fijada: si el archivo descargado no coincide, se rechaza.
VOCES_PIPER = {
    "es_MX-ald-medium": {
        "ruta": "es/es_MX/ald/medium",
        "sha256": {
            "onnx": "6ca4b9bc22b3fa19792c212822186fa0f34cb73c1bdced6be83e4038aa946e10",
            "json": "94bd0137c7736b2b13ec5c04943e4a0a121b2793ad4bf20c64d625365839edc9",
        },
    },
}
VOZ_PIPER_DEFECTO = "es_MX-ald-medium"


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


def instalar_voz_piper(nombre: str = VOZ_PIPER_DEFECTO) -> Path:
    """Descarga una voz de Piper (una sola vez) y verifica su SHA-256."""
    import hashlib
    import urllib.request

    if nombre not in VOCES_PIPER:
        raise TTSError(f"Voz desconocida: {nombre}. Disponibles: {sorted(VOCES_PIPER)}")
    info = VOCES_PIPER[nombre]
    VOCES.mkdir(parents=True, exist_ok=True)
    for ext in ("onnx", "json"):
        destino = VOCES / (f"{nombre}.onnx" if ext == "onnx" else f"{nombre}.onnx.json")
        if destino.exists():
            continue
        url = f"{URL_VOCES}/{info['ruta']}/{destino.name}"
        print(f"Descargando {url}")
        tmp = destino.with_suffix(destino.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != info["sha256"][ext]:
            tmp.unlink()
            raise TTSError(f"{destino.name}: la huella SHA-256 no coincide; descarga rechazada")
        tmp.replace(destino)
    return VOCES / f"{nombre}.onnx"


_voz_piper_cargada: dict = {}


def _piper(texto: str, destino: Path, cfg: dict) -> None:
    try:
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError as e:
        raise TTSError("Falta piper: pip install -r requirements-opcional.txt") from e
    nombre = cfg.get("voz") or VOZ_PIPER_DEFECTO
    modelo = VOCES / f"{nombre}.onnx"
    if not modelo.exists():
        raise TTSError(f"Falta la voz {nombre}. Instálala con: python -m videoia instalar-voz")
    if nombre not in _voz_piper_cargada:
        _voz_piper_cargada[nombre] = PiperVoice.load(str(modelo))
    ajustes = SynthesisConfig(length_scale=float(cfg.get("ritmo", 1.1)), sentence_silence=0.15)
    with wave.open(str(destino), "wb") as w:
        _voz_piper_cargada[nombre].synthesize_wav(texto, w, syn_config=ajustes)


def _auto(texto: str, destino: Path, cfg: dict) -> None:
    raise AssertionError("se resuelve en sintetizar()")


PROVEEDORES = {"piper": _piper, "silencio": _silencio, "pyttsx3": _pyttsx3, "espeak": _espeak, "auto": _auto}


def resolver_proveedor(cfg_voz: dict) -> dict:
    """`auto` usa Piper si está instalado con su voz; si no, avisa y usa `silencio`."""
    if cfg_voz["proveedor"] != "auto":
        return cfg_voz
    try:
        import piper_tts  # noqa: F401
        if (VOCES / f"{cfg_voz.get('voz') or VOZ_PIPER_DEFECTO}.onnx").exists():
            return {**cfg_voz, "proveedor": "piper"}
    except ImportError:
        pass
    print("AVISO: sin voz instalada, el video saldrá mudo. Instálala con: python -m videoia instalar-voz")
    return {**cfg_voz, "proveedor": "silencio"}


def listar_voces() -> list[str]:
    try:
        import pyttsx3
    except ImportError:
        return ["(instala pyttsx3 para listar las voces del sistema)"]
    return [f"{v.name}  [{v.id}]" for v in pyttsx3.init().getProperty("voices")]


def sintetizar(texto: str, cfg_voz: dict) -> Path:
    """Devuelve la ruta de un .wav con `texto` hablado (usa la caché si existe)."""
    cfg_voz = resolver_proveedor(cfg_voz)
    prov = cfg_voz["proveedor"]
    if prov not in PROVEEDORES:
        raise TTSError(f"Proveedor de voz desconocido: {prov}. Opciones: {sorted(PROVEEDORES)}")
    clave = hashlib.sha256(
        f"{prov}|{cfg_voz.get('voz')}|{cfg_voz['velocidad']}|{cfg_voz.get('ritmo')}|{texto}".encode()
    ).hexdigest()[:20]
    CACHE.mkdir(parents=True, exist_ok=True)
    destino = CACHE / f"{prov}-{clave}.wav"
    if not destino.exists():
        tmp = destino.with_suffix(".tmp.wav")
        PROVEEDORES[prov](texto, tmp, cfg_voz)
        tmp.replace(destino)
    return destino
