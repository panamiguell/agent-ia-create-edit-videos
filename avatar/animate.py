"""Animación barata: banco de sprites (boca x giro de cabeza) + composición 2D.

Costo: se renderizan ~18 sprites UNA vez (se guardan en ``avatar/cache``); después
cada cuadro del video es solo copiar/pegar imágenes (milisegundos), sin tokens.
"""
from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from . import render as R
from .profile import profile_hash
from .scene import Pose, Scene
from .sdf import hash01
from .voxel import render_voxel

CACHE_DIR = Path(__file__).parent / "cache"
CODE_VERSION = "2"

# Formas de boca (visemas simplificados). mouth_open 0..1, mouth_wide -1..1
VISEMES = {
    "rest": dict(mouth_open=0.0, mouth_wide=0.0),
    "small": dict(mouth_open=0.28, mouth_wide=0.0),
    "ee": dict(mouth_open=0.32, mouth_wide=0.9, smile=0.85),
    "oh": dict(mouth_open=0.62, mouth_wide=-0.8, smile=0.0),
    "ah": dict(mouth_open=1.0, mouth_wide=0.1),
}
YAWS = (-10.0, 0.0, 10.0)


def _render(scene: Scene, pose: Pose, size, ss, models):
    if scene.prof["render"]["style"] == "voxel":
        return render_voxel(scene, pose, size, ss, models=models)
    return R.render(scene, pose, size, ss)


class SpriteBank:
    def __init__(self, prof: dict, size=(540, 640), ss=2, cache: bool = True):
        self.prof, self.size, self.ss = prof, size, ss
        self.scene = Scene(prof)
        key = profile_hash(prof, f"{size}-{ss}-{CODE_VERSION}")
        self.dir = CACHE_DIR / f"{prof['name']}-{key}"
        self.use_cache = cache
        self.sprites: dict[tuple[float, str], Image.Image] = {}
        self.blink: dict[float, Image.Image] = {}
        self._models: dict = {}
        self.eye_rows = self._eye_rows()

    def _eye_rows(self) -> tuple[int, int]:
        s = self.scene
        h = self.size[1]
        def row(y):
            return int((0.5 - (y - R.FRAME_CENTER[1]) / R.FRAME_HEIGHT) * h)
        top = row(s.ey + 0.26)
        bot = row(s.ey - 0.19)
        return max(0, top), min(h, bot)

    def build(self, verbose: bool = False) -> "SpriteBank":
        self.dir.mkdir(parents=True, exist_ok=True) if self.use_cache else None
        for yaw in YAWS:
            for name, kw in VISEMES.items():
                f = self.dir / f"y{int(yaw):+d}_{name}.png"
                if self.use_cache and f.exists():
                    self.sprites[(yaw, name)] = Image.open(f).convert("RGBA")
                    continue
                if verbose:
                    print(f"  renderizando yaw={yaw:+.0f} boca={name}")
                im = _render(self.scene, Pose(yaw=yaw, **kw), self.size, self.ss, self._models)
                self.sprites[(yaw, name)] = im
                if self.use_cache:
                    im.save(f)
            f = self.dir / f"y{int(yaw):+d}_blink.png"
            if self.use_cache and f.exists():
                self.blink[yaw] = Image.open(f).convert("RGBA")
            else:
                if verbose:
                    print(f"  renderizando yaw={yaw:+.0f} parpadeo")
                im = _render(self.scene, Pose(yaw=yaw, blink=1.0, **VISEMES["rest"]), self.size, self.ss, self._models)
                self.blink[yaw] = im
                if self.use_cache:
                    im.save(f)
        return self

    def frame(self, yaw: float, viseme: str, blink: bool, bob: float = 0.0) -> Image.Image:
        im = self.sprites[(yaw, viseme)]
        if blink:
            t, b = self.eye_rows
            im = im.copy()
            im.paste(self.blink[yaw].crop((0, t, self.size[0], b)), (0, t))
        if bob:
            out = Image.new("RGBA", im.size, (0, 0, 0, 0))
            out.alpha_composite(im, (0, int(round(bob))))
            im = out
        return im


# ---------------------------------------------------------------- audio
def read_envelope(wav_path: Path, fps: int) -> np.ndarray:
    """Energía (RMS) por cuadro, normalizada a 0..1. WAV PCM 16 bits."""
    with wave.open(str(wav_path), "rb") as w:
        ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError("Se espera WAV PCM de 16 bits (usa convert_to_wav)")
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    hop = max(1, int(sr / fps))
    nfr = int(math.ceil(len(x) / hop))
    pad = np.pad(x, (0, nfr * hop - len(x)))
    rms = np.sqrt((pad.reshape(nfr, hop) ** 2).mean(1))
    ref = np.percentile(rms, 95) + 1e-6
    env = np.clip(rms / ref, 0, 1.2)
    k = np.array([0.25, 0.5, 0.25], np.float32)  # suavizado leve
    return np.convolve(np.pad(env, 1, mode="edge"), k, mode="valid")


def convert_to_wav(src: Path, dst: Path) -> Path:
    """Convierte cualquier audio a WAV mono 16 kHz con ffmpeg (instalado en el sistema)."""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", "16000", str(dst)],
        check=True,
    )
    return dst


def synthetic_envelope(seconds: float, fps: int) -> np.ndarray:
    """Envolvente falsa de 'habla' para pruebas y demos sin audio."""
    n = int(seconds * fps)
    t = np.arange(n) / fps
    syl = np.clip(np.sin(2 * np.pi * 3.3 * t + 0.6 * np.sin(2 * np.pi * 0.4 * t)), 0, 1)
    gate = (np.sin(2 * np.pi * 0.35 * t + 1.0) > -0.55).astype(np.float32)
    return (syl * gate * (0.55 + 0.45 * np.sin(2 * np.pi * 0.9 * t) ** 2)).astype(np.float32)


# ---------------------------------------------------------------- guion de cuadros
def plan_frames(env: np.ndarray, fps: int, seed: int = 1) -> list[dict]:
    """Decide boca, giro de cabeza y parpadeo por cuadro, de forma determinista."""
    out, next_blink, blink_left = [], int(fps * 1.8), 0
    for i, e in enumerate(env):
        if e < 0.10:
            v = "rest"
        elif e < 0.32:
            v = "small"
        elif e < 0.58:
            v = ("ee", "oh", "small")[int(hash01(i // 3, seed) * 3)]
        else:
            v = "ah" if hash01(i // 2, seed + 5) > 0.25 else "oh"
        sway = math.sin(i / fps * 0.8) + 0.5 * math.sin(i / fps * 0.31 + 1.7)
        yaw = 10.0 if sway > 0.7 else (-10.0 if sway < -0.7 else 0.0)
        if i >= next_blink:
            blink_left = 3
            next_blink = i + int(fps * (2.2 + 2.8 * hash01(i, seed + 11)))
        blink = blink_left > 0
        blink_left = max(0, blink_left - 1)
        out.append(dict(viseme=v, yaw=yaw, blink=blink, bob=-2.5 * float(e) ** 1.2))
    return out


def render_talk(
    bank: SpriteBank,
    env: np.ndarray,
    fps: int,
    out: Path,
    bg: str = "transparent",
    audio: Path | None = None,
    keep_frames: Path | None = None,
) -> Path:
    """Escribe el video. bg='transparent' -> WebM VP9 con alfa; '#RRGGBB' -> MP4 H.264."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("Falta ffmpeg en el sistema (https://ffmpeg.org)")
    plan = plan_frames(env, fps, bank.prof["seed"])
    tmp = Path(tempfile.mkdtemp(prefix="avatar_")) if keep_frames is None else keep_frames
    tmp.mkdir(parents=True, exist_ok=True)
    solid = None if bg == "transparent" else tuple(int(bg[i : i + 2], 16) for i in (1, 3, 5))
    cache: dict = {}
    for i, f in enumerate(plan):
        key = (f["yaw"], f["viseme"], f["blink"], round(f["bob"]))
        if key not in cache:
            cache[key] = bank.frame(f["yaw"], f["viseme"], f["blink"], f["bob"])
        im = cache[key]
        if solid:
            base = Image.new("RGBA", im.size, solid + (255,))
            base.alpha_composite(im)
            im = base
        im.save(tmp / f"f{i:05d}.png", compress_level=1)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tmp / "f%05d.png")]
    if audio:
        cmd += ["-i", str(audio)]
    if solid:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20"]
    else:
        cmd += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30", "-auto-alt-ref", "0"]
    if audio:
        cmd += ["-c:a", "aac" if solid else "libopus", "-shortest"]
    cmd.append(str(out))
    subprocess.run(cmd, check=True)
    if keep_frames is None:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
