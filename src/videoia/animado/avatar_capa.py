"""Avatar de bloques como capa del motor animado: la boca sigue la voz del propio video.

Usa el paquete `avatar/` del repo (SpriteBank). Los sprites se dibujan una sola vez (caché en
avatar/cache); cada cuadro solo pega una imagen, así que casi no cuesta nada.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

from ..config import RAIZ
from . import estilo as E

POSICIONES = ("abajo-centro", "abajo-izquierda", "abajo-derecha")
TAM_SPRITE = (540, 640)  # el mismo tamaño que usa `python -m avatar`, para reutilizar su caché


class AvatarError(RuntimeError):
    pass


class CapaAvatar:
    def __init__(self, cfg_av: dict, fps: int, audio_wav: Path, total: float, visible: list[bool],
                 inicios: list[float], ancho_video: int, alto_video: int):
        if cfg_av["pos"] not in POSICIONES:
            raise AvatarError(f"avatar.pos debe ser uno de: {', '.join(POSICIONES)}")
        if not (RAIZ / "avatar").is_dir():
            raise AvatarError("No encuentro la carpeta avatar/ (viene en el PR del avatar). Une ese PR o desactiva el avatar.")
        if str(RAIZ) not in sys.path:
            sys.path.insert(0, str(RAIZ))
        from avatar.animate import SpriteBank, plan_frames, read_envelope
        from avatar.profile import load_profile

        prof = load_profile(cfg_av["perfil"])
        print("  Preparando el avatar (la primera vez tarda unos minutos; luego queda en caché)…", file=sys.stderr)
        self.banco = SpriteBank(prof, TAM_SPRITE, 2).build(verbose=False)
        n = int(round(total * fps))
        env = read_envelope(audio_wav, fps)
        env = np.pad(env, (0, max(0, n - len(env))))[:n]
        self.plan = plan_frames(env, fps, prof["seed"])
        self.fps, self.visible, self.inicios = fps, visible, inicios
        self.aw = int(ancho_video * float(cfg_av["ancho"])) // 2 * 2
        self.ah = int(round(self.aw * TAM_SPRITE[1] / TAM_SPRITE[0]))
        margen = 40
        self.x = {"abajo-centro": (ancho_video - self.aw) // 2, "abajo-izquierda": margen,
                  "abajo-derecha": ancho_video - self.aw - margen}[cfg_av["pos"]]
        self.y = alto_video - self.ah + 24  # busto: se corta un poco abajo, como en cámara
        self.cache: dict = {}

    def _presencia(self, i: int, tl: float) -> float:
        """1 = visible, 0 = escondido; se desliza al cambiar de escena (`avatar: false` en el guion)."""
        ahora = 1.0 if self.visible[i] else 0.0
        antes = (1.0 if self.visible[i - 1] else 0.0) if i > 0 else 0.0  # en el primer cuadro sube desde abajo
        return antes + (ahora - antes) * E.salida(E.prog(tl, 0.0, 0.35 if i > 0 else 0.6))

    def pintar(self, img: Image.Image, t: float, i: int) -> None:
        pres = self._presencia(i, t - self.inicios[i])
        if pres <= 0.01:
            return
        f = self.plan[min(len(self.plan) - 1, int(t * self.fps))]
        clave = (f["yaw"], f["viseme"], f["blink"], round(f["bob"]))
        spr = self.cache.get(clave)
        if spr is None:
            spr = self.cache[clave] = self.banco.frame(f["yaw"], f["viseme"], f["blink"], f["bob"]).resize(
                (self.aw, self.ah), Image.LANCZOS)
        img.paste(spr, (self.x, int(self.y + (1 - pres) * (self.ah + 40))), spr)
