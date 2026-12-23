"""Superponer el avatar hablando sobre un video ya hecho (de `videoia crear` o `videoia editar`).

Lee el audio del propio video, mueve la boca según su volumen y pega el avatar en una
esquina con un solo ffmpeg. No modifica el video original ni vuelve a tocar su audio.
"""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from .animate import SpriteBank, plan_frames, read_envelope

POSICIONES = ("abajo-derecha", "abajo-izquierda", "arriba-derecha", "arriba-izquierda")


class OverlayError(RuntimeError):
    pass


def _probe(video: Path) -> dict:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode != 0:
        raise OverlayError(f"ffprobe no pudo leer {video}:\n{r.stderr.strip()[-400:]}")
    info = json.loads(r.stdout)
    vs = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if vs is None:
        raise OverlayError(f"{video} no tiene video")
    num, den = (int(x) for x in vs["r_frame_rate"].split("/"))
    return {
        "w": int(vs["width"]),
        "h": int(vs["height"]),
        "fps": num / den if den else 30.0,
        "dur": float(info["format"]["duration"]),
        "audio": any(s.get("codec_type") == "audio" for s in info["streams"]),
    }


def _run(cmd: list[str], stdin=None, log: Path | None = None) -> None:
    with open(log, "wb") if log else subprocess.DEVNULL as err:  # type: ignore[arg-type]
        r = subprocess.run(cmd, stdin=stdin, stdout=subprocess.DEVNULL, stderr=err)
    if r.returncode != 0:
        tail = log.read_text(errors="replace")[-600:] if log else ""
        raise OverlayError(f"Falló ffmpeg ({cmd[0]}):\n{tail}")


def colocar(pos: str, vw: int, vh: int, aw: int, ah: int, margen: int, margen_v: int) -> tuple[int, int]:
    """Esquina (x, y) del avatar. margen = lateral; margen_v = vertical."""
    if pos not in POSICIONES:
        raise OverlayError(f"--pos debe ser uno de: {', '.join(POSICIONES)}")
    x = vw - aw - margen if pos.endswith("derecha") else margen
    y = vh - ah - margen_v if pos.startswith("abajo") else margen_v
    return x, y


def overlay_avatar(
    video: Path,
    out: Path,
    prof: dict,
    pos: str = "abajo-derecha",
    ancho: float = 0.30,
    margen: int = 24,
    margen_v: int = 0,
    size: tuple[int, int] = (540, 640),
    ss: int = 2,
    verbose: bool = True,
) -> Path:
    """Escribe ``out`` = ``video`` + avatar. ``ancho`` es la fracción del ancho del video."""
    video, out = Path(video), Path(out)
    if not video.exists():
        raise FileNotFoundError(f"No existe {video}")
    info = _probe(video)
    if not info["audio"]:
        raise OverlayError(f"{video} no tiene audio: el avatar necesita una voz para mover la boca")
    fps = info["fps"]
    n = int(math.ceil(info["dur"] * fps))
    aw = int(info["w"] * ancho) // 2 * 2
    ah = int(round(aw * size[1] / size[0])) // 2 * 2
    x, y = colocar(pos, info["w"], info["h"], aw, ah, margen, margen_v)

    with tempfile.TemporaryDirectory(prefix="avatar-") as tmp:
        tmp = Path(tmp)
        wav = tmp / "voz.wav"
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(wav)],
             log=tmp / "a.log")
        env = read_envelope(wav, int(round(fps)))
        env = np.pad(env, (0, max(0, n - len(env))))[:n]
        if verbose:
            print("Preparando el avatar (la primera vez tarda unos minutos; luego queda en caché)...")
        bank = SpriteBank(prof, size, ss).build(verbose=verbose)
        plan = plan_frames(env, int(round(fps)), prof["seed"])
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{aw}x{ah}", "-framerate", f"{fps:.5f}", "-i", "-",
            "-filter_complex", f"[0:v][1:v]overlay=x={x}:y={y}:format=auto:shortest=1,format=yuv420p[v]",
            "-map", "[v]", "-map", "0:a:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "copy", "-movflags", "+faststart", str(out),
        ]
        log = tmp / "o.log"
        cache: dict = {}
        with open(log, "wb") as err:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
            try:
                for f in plan:
                    key = (f["yaw"], f["viseme"], f["blink"], round(f["bob"]))
                    if key not in cache:
                        im = bank.frame(f["yaw"], f["viseme"], f["blink"], f["bob"])
                        cache[key] = im.resize((aw, ah), Image.LANCZOS).tobytes()
                    proc.stdin.write(cache[key])  # type: ignore[union-attr]
            except BrokenPipeError:
                pass
            finally:
                try:
                    proc.stdin.close()  # type: ignore[union-attr]
                except OSError:
                    pass
                code = proc.wait()
        if code != 0:
            raise OverlayError(f"Falló ffmpeg:\n{log.read_text(errors='replace')[-600:]}")
    return out
