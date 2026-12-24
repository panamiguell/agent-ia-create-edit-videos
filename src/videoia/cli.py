"""Línea de comandos: python -m videoia <crear|editar|nuevo|noticias|voces|doctor>."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from .config import RAIZ

PLANTILLA = RAIZ / "guiones" / "_plantilla.yml"


def _doctor() -> int:
    ok = True
    for b in ("ffmpeg", "ffprobe"):
        ruta = shutil.which(b)
        print(f"{'OK ' if ruta else 'FALTA'} {b}: {ruta or 'instálalo (docs/instalacion.md)'}")
        if ruta and b == "ffmpeg":
            import subprocess
            print("    " + subprocess.run([b, "-version"], capture_output=True, text=True).stdout.splitlines()[0])
        ok &= bool(ruta)
    for mod in ("yaml", "PIL", "numpy"):
        try:
            __import__(mod)
            print(f"OK  {mod}")
        except ImportError:
            print(f"FALTA {mod}: pip install -r requirements.txt")
            ok = False
    for mod, para in (("edge_tts", "voz por defecto"), ("piper_tts", "voz offline"), ("pyttsx3", "voz de Windows"), ("faster_whisper", "--transcribir")):
        try:
            __import__(mod)
            print(f"OK  {mod} (opcional, {para})")
        except ImportError:
            print(f"--  {mod} no instalado (opcional, {para})")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="videoia", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("crear", help="guion .yml -> video vertical con voz y subtítulos")
    c.add_argument("guion")
    c.add_argument("-o", "--salida")
    c.add_argument("--previa", action="store_true", help="solo genera las imágenes de las escenas")

    e = sub.add_parser("editar", help="grabación -> cortes, zoom, volumen y subtítulos")
    e.add_argument("video")
    e.add_argument("-o", "--salida")
    e.add_argument("--srt", help="subtítulos existentes (.srt)")
    e.add_argument("--transcribir", action="store_true", help="transcribe con faster-whisper (opcional)")

    n = sub.add_parser("nuevo", help="copia la plantilla de guion")
    n.add_argument("nombre")

    from .noticias import registrar_cli
    registrar_cli(sub)

    sub.add_parser("instalar-voz", help="descarga la voz gratuita de Piper (~63 MB, una vez)")
    sub.add_parser("voces", help="lista las voces del sistema (pyttsx3)")
    sub.add_parser("doctor", help="revisa que todo esté instalado")

    a = p.parse_args(argv)
    if a.cmd == "doctor":
        return _doctor()
    if a.cmd == "noticias":
        from .noticias import NoticiasError, ejecutar
        try:
            return ejecutar(a)
        except NoticiasError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
    if a.cmd == "instalar-voz":
        from .tts import instalar_voz_piper
        print(f"Lista: {instalar_voz_piper()}")
        return 0
    if a.cmd == "voces":
        from .tts import listar_voces
        print("\n".join(listar_voces()))
        return 0
    if a.cmd == "nuevo":
        destino = Path("guiones") / f"{a.nombre}.yml"
        if destino.exists():
            print(f"{destino} ya existe", file=sys.stderr)
            return 1
        destino.parent.mkdir(exist_ok=True)
        shutil.copy(PLANTILLA, destino)
        print(f"Creado {destino}. Edítalo y corre: python -m videoia crear {destino}")
        return 0
    try:
        if a.cmd == "crear":
            from .crear import main_crear
            main_crear(a.guion, a.salida, a.previa)
        else:
            from .editar import editar_video
            out = editar_video(Path(a.video), Path(a.salida) if a.salida else None, a.srt, a.transcribir)
            print(f"Listo: {out}")
    except Exception as exc:  # errores esperados con mensaje claro, sin traza larga
        from .ffutil import FFmpegError
        from .guion import GuionError
        from .tts import TTSError
        if isinstance(exc, (FFmpegError, GuionError, TTSError, FileNotFoundError)):
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        raise
    return 0
