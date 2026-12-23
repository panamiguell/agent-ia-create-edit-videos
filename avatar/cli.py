"""Línea de comandos: ``python -m avatar <comando>``."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from PIL import Image

from .animate import (
    SpriteBank,
    VISEMES,
    convert_to_wav,
    read_envelope,
    render_talk,
    synthetic_envelope,
)
from .profile import PROFILES_DIR, dump_profile, load_profile
from .scene import Pose, Scene

OUT = Path(__file__).parent / "out"


def _size(txt: str) -> tuple[int, int]:
    w, h = txt.lower().split("x")
    return int(w), int(h)


def _bg(im: Image.Image, color: str) -> Image.Image:
    if color == "transparent":
        return im
    base = Image.new("RGBA", im.size, tuple(int(color[i : i + 2], 16) for i in (1, 3, 5)) + (255,))
    base.alpha_composite(im)
    return base


def cmd_render(a) -> None:
    from .animate import _render

    prof = load_profile(a.profile)
    scene = Scene(prof)
    pose = Pose(yaw=a.yaw, pitch=a.pitch, mouth_open=a.mouth, smile=a.smile, blink=1.0 if a.blink else 0.0)
    t = time.time()
    im = _render(scene, pose, _size(a.size), a.ss, {})
    out = Path(a.out) if a.out else OUT / f"{prof['name']}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    _bg(im, a.bg).save(out)
    print(f"{out}  ({time.time() - t:.1f} s)")


def cmd_sheet(a) -> None:
    from .animate import _render

    prof = load_profile(a.profile)
    scene = Scene(prof)
    size = _size(a.size)
    poses = [
        Pose(),
        Pose(**VISEMES["ah"]),
        Pose(yaw=-22, pitch=3, **VISEMES["ee"]),
        Pose(yaw=22, pitch=3, **VISEMES["oh"]),
        Pose(blink=1.0),
    ]
    models: dict = {}
    sheet = Image.new("RGBA", (size[0] * len(poses), size[1]), (236, 238, 244, 255))
    for i, p in enumerate(poses):
        sheet.alpha_composite(_render(scene, p, size, a.ss, models), (size[0] * i, 0))
    out = Path(a.out) if a.out else OUT / f"{prof['name']}_hoja.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out)
    print(out)


def cmd_talk(a) -> None:
    prof = load_profile(a.profile)
    t = time.time()
    bank = SpriteBank(prof, _size(a.size), a.ss).build(verbose=True)
    print(f"banco listo ({time.time() - t:.0f} s)")
    audio = None
    if a.audio:
        audio = Path(a.audio)
        if audio.suffix.lower() != ".wav":
            audio = convert_to_wav(audio, OUT / "_audio.wav")
        env = read_envelope(audio, a.fps)
    else:
        env = synthetic_envelope(a.seconds, a.fps)
        print("sin --audio: uso habla sintética de demostración")
    default = "webm" if a.bg == "transparent" else "mp4"
    out = Path(a.out) if a.out else OUT / f"{prof['name']}_habla.{default}"
    res = render_talk(bank, env, a.fps, out, a.bg, Path(a.audio) if a.audio else None, Path(a.frames) if a.frames else None)
    print(f"{res}  ({len(env)} cuadros, {time.time() - t:.0f} s en total)")


def cmd_overlay(a) -> None:
    from .overlay import overlay_avatar

    prof = load_profile(a.profile)
    video = Path(a.video)
    out = Path(a.out) if a.out else video.with_name(f"{video.stem}_avatar.mp4")
    t = time.time()
    res = overlay_avatar(video, out, prof, a.pos, a.ancho, a.margen, a.margen_v, _size(a.size), a.ss)
    print(f"Listo: {res}  ({time.time() - t:.0f} s)")


def cmd_from_photo(a) -> None:
    from .photo import suggest_profile

    face = tuple(int(v) for v in a.face.split(",")) if a.face else None
    prof = suggest_profile(Path(a.photo), a.name, face)  # type: ignore[arg-type]
    out = Path(a.out) if a.out else PROFILES_DIR / f"{a.name}.yaml"
    dump_profile(prof, out, "# Perfil sugerido desde una foto; ajusta el resto a mano (ver docs).")
    print(f"{out}\n  piel {prof['skin']['tone']}  pelo {prof['hair']['color']}  ancho cabeza {prof['head']['width']}")
    print(f"Siguiente: python -m avatar sheet --profile {a.name}")


def cmd_list(_a) -> None:
    for p in sorted(PROFILES_DIR.glob("[!_]*.yaml")):
        print(p.stem)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m avatar", description="Avatar 3D desde Python")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--profile", default="miguel", help="nombre en avatar/profiles o ruta .yaml")
        p.add_argument("--size", default="540x640", help="ancho x alto en px")
        p.add_argument("--ss", type=int, default=2, help="supermuestreo: 1 borrador, 2 final")
        p.add_argument("--bg", default="transparent", help="transparent o #RRGGBB")
        p.add_argument("--out", default=None)

    p = sub.add_parser("render", help="imagen fija")
    common(p)
    p.add_argument("--yaw", type=float, default=0)
    p.add_argument("--pitch", type=float, default=0)
    p.add_argument("--mouth", type=float, default=0.25, help="apertura de boca 0..1")
    p.add_argument("--smile", type=float, default=None)
    p.add_argument("--blink", action="store_true")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("sheet", help="hoja de poses para revisar el parecido")
    common(p)
    p.set_defaults(fn=cmd_sheet)

    p = sub.add_parser("talk", help="video del avatar hablando (audio -> boca)")
    common(p)
    p.add_argument("--audio", default=None, help="WAV/MP3/M4A con la voz")
    p.add_argument("--seconds", type=float, default=6.0, help="duración de la demo sin audio")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--frames", default=None, help="carpeta donde conservar los PNG")
    p.set_defaults(fn=cmd_talk)

    p = sub.add_parser("overlay", help="poner el avatar hablando sobre un video con voz")
    p.add_argument("video", help="video de `videoia crear` o `videoia editar`")
    p.add_argument("--profile", default="miguel")
    p.add_argument("--pos", default="abajo-derecha", help="abajo-derecha|abajo-izquierda|arriba-derecha|arriba-izquierda")
    p.add_argument("--ancho", type=float, default=0.30, help="ancho del avatar como fracción del video")
    p.add_argument("--margen", type=int, default=24, help="margen lateral en px")
    p.add_argument("--margen-v", type=int, default=0, dest="margen_v", help="margen vertical en px")
    p.add_argument("--size", default="540x640", help="tamaño de los sprites (caché)")
    p.add_argument("--ss", type=int, default=2)
    p.add_argument("--out", default=None)
    p.set_defaults(fn=cmd_overlay)

    p = sub.add_parser("from-photo", help="sugerir un perfil desde una foto local")
    p.add_argument("--photo", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--face", default=None, help="x,y,w,h de la cara (si no hay OpenCV)")
    p.add_argument("--out", default=None)
    p.set_defaults(fn=cmd_from_photo)

    p = sub.add_parser("list", help="perfiles disponibles")
    p.set_defaults(fn=cmd_list)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
