"""Utilidades de ffmpeg/ffprobe. Nunca usa shell=True."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def requerir_ffmpeg() -> None:
    faltan = [b for b in ("ffmpeg", "ffprobe") if shutil.which(b) is None]
    if faltan:
        raise FFmpegError(
            f"No encuentro {', '.join(faltan)} en el PATH. Mira docs/instalacion.md."
        )


def ejecutar(cmd: list[str], cwd: Path | None = None) -> str:
    """Ejecuta un comando y devuelve stderr (donde ffmpeg escribe sus mensajes)."""
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        cola = "\n".join(r.stderr.strip().splitlines()[-15:])
        raise FFmpegError(f"Falló: {' '.join(cmd[:3])} ...\n{cola}")
    return r.stderr


_LIMITE_INLINE = 12000  # Windows limita la línea de comandos a ~32 000 caracteres
_opcion_archivo: str | None = None


def _opcion_filtro_archivo() -> str:
    """Opción para leer el filtro de un archivo, según la versión de ffmpeg.

    `-filter_complex_script` (ffmpeg < 8) fue retirada; la sustituye `-/filter_complex` (ffmpeg >= 7).
    """
    global _opcion_archivo
    if _opcion_archivo is None:
        ayuda = subprocess.run(["ffmpeg", "-hide_banner", "-h", "full"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace").stdout
        _opcion_archivo = "-filter_complex_script" if "-filter_complex_script" in ayuda else "-/filter_complex"
    return _opcion_archivo


def filtro_complejo(grafo: str, tmp: Path, nombre: str = "filtro.txt") -> list[str]:
    """Argumentos de ffmpeg para un filtro complejo, válidos en cualquier versión.

    Si es corto va en la línea de comandos (`-filter_complex`, existe siempre); si es muy largo
    se escribe a un archivo y se usa la opción que esa versión de ffmpeg entienda.
    """
    if len(grafo) <= _LIMITE_INLINE:
        return ["-filter_complex", grafo.replace(";\n", ";").replace("\n", "")]
    (tmp / nombre).write_text(grafo, encoding="utf-8")
    return [_opcion_filtro_archivo(), nombre]


def ffmpeg(args: list[str], cwd: Path | None = None) -> str:
    return ejecutar(["ffmpeg", "-hide_banner", "-y", "-loglevel", "info", *args], cwd)


def sonda(ruta: Path) -> dict:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(ruta)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout
    return json.loads(salida)


def duracion(ruta: Path) -> float:
    return float(sonda(ruta)["format"]["duration"])


def dimensiones(ruta: Path) -> tuple[int, int]:
    for s in sonda(ruta)["streams"]:
        if s.get("codec_type") == "video":
            return int(s["width"]), int(s["height"])
    raise FFmpegError(f"{ruta} no tiene video")


def tiene_audio(ruta: Path) -> bool:
    return any(s.get("codec_type") == "audio" for s in sonda(ruta)["streams"])


_RE_INI = re.compile(r"silence_start:\s*(-?[\d.]+)")
_RE_FIN = re.compile(r"silence_end:\s*(-?[\d.]+)")


def detectar_silencios(ruta: Path, umbral_db: float, minimo: float) -> list[tuple[float, float | None]]:
    """Devuelve [(inicio, fin)] de los silencios; fin=None si dura hasta el final."""
    log = ffmpeg(["-i", str(ruta), "-vn", "-af", f"silencedetect=noise={umbral_db}dB:d={minimo}", "-f", "null", "-"])
    out: list[tuple[float, float | None]] = []
    ini: float | None = None
    for linea in log.splitlines():
        m = _RE_INI.search(linea)
        if m:
            ini = max(0.0, float(m.group(1)))
            continue
        m = _RE_FIN.search(linea)
        if m and ini is not None:
            out.append((ini, float(m.group(1))))
            ini = None
    if ini is not None:
        out.append((ini, None))
    return out
