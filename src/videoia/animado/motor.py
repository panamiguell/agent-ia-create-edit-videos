"""Motor animado: pinta cada cuadro con Pillow y se los pasa a ffmpeg por una tubería (rgb24).

Una escena = un objeto de escenas.py. El motor añade lo común: fondo de rejilla con cámara que
se desliza, banda de color, transición con desenfoque, subtítulos palabra por palabra y marca.
"""
from __future__ import annotations

import bisect
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

from .. import ffutil
from . import estilo as E
from .escenas import REGISTRO, Ctx, Vacia, H, W

CELDA = 90  # divide a 1080: la rejilla queda continua al deslizar escenas


def paleta(cfg: dict) -> dict:
    p = cfg["animado"]["paleta"]
    out = {k: E.rgb(v) for k, v in p.items() if isinstance(v, str)}
    out["bandas"] = [E.rgb(c) for c in p["bandas"]]
    out["banda_a"] = out["bandas"][0]
    return out


class Fondo:
    """Rejilla periódica: un recorte desplazado de un mosaico = cámara infinita y casi gratis."""

    def __init__(self, pal: dict, ancho: int, alto: int):
        self.tile = Image.new("RGB", (ancho + CELDA, alto + CELDA), pal["fondo"])
        from PIL import ImageDraw
        d = ImageDraw.Draw(self.tile)
        for x in range(0, ancho + CELDA, CELDA):
            d.line((x, 0, x, alto + CELDA), fill=pal["rejilla"], width=3)
        for y in range(0, alto + CELDA, CELDA):
            d.line((0, y, ancho + CELDA, y), fill=pal["rejilla"], width=3)
        self.ancho, self.alto = ancho, alto
        self.banda = E.calcular_banda_mascara(ancho, 800, 690)

    def lienzo(self, cam: tuple[float, float], banda: tuple) -> Image.Image:
        dx, dy = int(cam[0]) % CELDA, int(cam[1]) % CELDA
        img = self.tile.crop((dx, dy, dx + self.ancho, dy + self.alto))
        img.paste(banda, (0, 0, self.ancho, self.banda.height), self.banda)
        return img


class Subtitulos:
    """Cajitas por palabra (3 a la vez); la palabra que se dice va resaltada con el color de la escena."""

    def __init__(self, palabras, cfg: dict, pal: dict):
        self.p, self.pal = palabras, pal
        self.n = max(1, int(cfg["subtitulos"]["palabras_por_bloque"]))
        self.mayus = cfg["subtitulos"]["mayusculas"]
        self.y = cfg["video"]["alto"] - int(cfg["subtitulos"]["margen_inferior"]) - 90
        self.inicios = [x.ini for x in palabras]
        self.cache: dict = {}

    def _fila(self, bloque: int, activa: int, color: tuple) -> Image.Image:
        pal = self.pal
        ps = self.p[bloque * self.n:(bloque + 1) * self.n]
        txts = [(x.texto.upper() if self.mayus else x.texto).strip("«»\"") for x in ps]
        tam = 92
        while True:
            f = E.fuente("titulo", tam)
            anchos = [int(f.getlength(t)) + 52 for t in txts]
            if sum(anchos) + 16 * (len(txts) - 1) <= 1010 or tam <= 40:
                break
            tam -= 4
        alto = int(tam * 1.38)
        fila = Image.new("RGBA", (sum(anchos) + 16 * (len(txts) - 1) + 12, alto + 22), (0, 0, 0, 0))
        x = 0
        for j, (t, a) in enumerate(zip(txts, anchos)):
            on = j == activa
            caja = E.caja(a, alto, color if on else pal["blanco"], pal["tinta"], 6, 18, 6)
            fila.paste(caja, (x, 4 if on else 10), caja)
            txt = E.texto_sprite(t, "titulo", tam, pal["tinta"])
            fila.paste(txt, (x + (a - txt.width) // 2, (4 if on else 10) + (alto - txt.height) // 2 + 4), txt)
            x += a + 16
        return fila

    def pintar(self, img: Image.Image, t: float, color: tuple) -> None:
        i = bisect.bisect_right(self.inicios, t) - 1
        if i < 0 or t > self.p[i].fin + 0.10:
            return
        clave = (i, color)
        fila = self.cache.get(clave)
        if fila is None:
            fila = self.cache[clave] = self._fila(i // self.n, i % self.n, color)
        img.paste(fila, ((W - fila.width) // 2, self.y - fila.height // 2), fila)


class Motor:
    def __init__(self, guion, cfg: dict, duraciones: list[float], palabras, audio_wav: Path | None = None):
        v = cfg["video"]
        if (v["ancho"], v["alto"]) != (W, H):
            raise ValueError(f"El motor animado está diseñado para {W}x{H}; el guion pide {v['ancho']}x{v['alto']}")
        self.cfg, self.fps = cfg, v["fps"]
        self.pal = paleta(cfg)
        self.tr = float(cfg["animado"]["transicion"])
        self.cam = cfg["animado"]["camara"]
        self.fondo = Fondo(self.pal, W, H)
        self.durs = duraciones
        self.inicios = [sum(duraciones[:i]) for i in range(len(duraciones))]
        self.total = sum(duraciones)
        self.subs = Subtitulos(palabras, cfg, self.pal)
        self.escenas = []
        for i, e in enumerate(guion.escenas):
            ctx = Ctx(self.pal, self.pal["bandas"][i % len(self.pal["bandas"])], i, duraciones[i], cfg,
                      guion.ruta.parent, guion.titulo)
            self.escenas.append(self._crear(e.tarjeta, i, guion.titulo, ctx))
        marca = cfg.get("marca", "")
        self.marca = None
        if marca:
            txt = E.texto_sprite(marca, "texto", 40, self.pal["blanco"])
            self.marca = E.caja(txt.width + 44, 66, self.pal["tinta"], self.pal["tinta"], 4, 33, 0).copy()
            self.marca.paste(txt, (22, (66 - txt.height) // 2 + 2), txt)
        self.col_barra = self.pal["etiqueta"]
        self.avatar = None
        if cfg.get("avatar", {}).get("activo") and audio_wav is not None:
            from .avatar_capa import CapaAvatar
            self.avatar = CapaAvatar(cfg["avatar"], self.fps, audio_wav, self.total,
                                     [e.avatar is not False for e in guion.escenas], self.inicios, W, H)

    @staticmethod
    def _crear(tarjeta: dict | None, i: int, titulo: str, ctx: Ctx):
        if not tarjeta:
            return REGISTRO["titulo"]({"texto": titulo}, ctx) if i == 0 else Vacia({}, ctx)
        return REGISTRO[tarjeta["tipo"]](tarjeta, ctx)

    # -- cuadros
    def _camara(self, t: float) -> tuple[float, float]:
        return t * self.cam[0], t * self.cam[1]

    def _escena(self, i: int, tl: float, t: float) -> Image.Image:
        e = self.escenas[i]
        img = self.fondo.lienzo(self._camara(t), e.c.banda)
        e.pintar(img, tl)
        return img

    def _transicion(self, i: int, tl: float, t: float) -> Image.Image:
        """La escena nueva entra deslizando desde la derecha; 3 muestras = desenfoque de movimiento."""
        antes = self._escena(i - 1, self.durs[i - 1] + tl, t)
        ahora = self._escena(i, tl, t)
        p = E.entrada_salida(tl / self.tr)
        vel = 3 * W / self.tr * (4 * (2 * p) ** 2 if p < 0.5 else 4 * (2 - 2 * p) ** 2) / 12  # px/s aprox.
        d = min(70.0, vel / self.fps * 0.5)

        def comp(s: float) -> Image.Image:
            lienzo = Image.new("RGB", (W, H))
            s = int(round(s))
            lienzo.paste(antes, (-s, 0))
            lienzo.paste(ahora, (W - s, 0))
            return lienzo

        s = p * W
        if d < 3:
            return comp(s)
        a, b, c = comp(s - d), comp(s), comp(s + d)
        return Image.blend(Image.blend(a, c, 0.5), b, 1 / 3)

    def cuadro(self, t: float) -> Image.Image:
        i = max(0, bisect.bisect_right(self.inicios, t + 1e-6) - 1)
        tl = t - self.inicios[i]
        img = self._transicion(i, tl, t) if i > 0 and tl < self.tr else self._escena(i, tl, t)
        if self.avatar:
            self.avatar.pintar(img, t, i)
        if self.marca:
            img.paste(self.marca, (W - self.marca.width - 50, 96), self.marca)
        self.subs.pintar(img, t, self.escenas[i].c.banda if tl >= self.tr * 0.5 or i == 0 else self.escenas[i - 1].c.banda)
        if self.cfg["estilo"]["barra_progreso"]:
            img.paste(self.col_barra, (0, 0, int(W * t / self.total), 12))
        return img


def renderizar(guion, cfg: dict, plan: list[dict], palabras, audio_wav: Path, salida: Path) -> None:
    """Escribe el MP4: los cuadros viajan a ffmpeg por stdin como rgb24 (sin archivos intermedios)."""
    motor = Motor(guion, cfg, [p["dur"] for p in plan], palabras, audio_wav)
    fps, n = motor.fps, round(motor.total * motor.fps)
    cmd = ["ffmpeg", "-hide_banner", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-i", str(audio_wav), "-t", f"{motor.total:.4f}",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(salida)]
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
        try:
            ultimo = -1
            for k in range(n):
                proc.stdin.write(motor.cuadro(k / fps).tobytes())
                pct = k * 100 // n // 10 * 10
                if pct != ultimo:
                    ultimo = pct
                    print(f"  Renderizando… {pct}%", file=sys.stderr, flush=True)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        if proc.wait() != 0:
            log.seek(0)
            cola = "\n".join(log.read().decode("utf-8", "replace").strip().splitlines()[-12:])
            raise ffutil.FFmpegError(f"ffmpeg falló al codificar los cuadros:\n{cola}")
    motor.cuadro(min(1.0, motor.total / 2)).save(salida.with_name(f"{salida.stem}-portada.png"))


def previa(guion, cfg: dict, carpeta: Path, segundos: float = 5.0) -> None:
    """Un PNG por escena, ya terminada su animación: sirve para revisar el diseño en segundos."""
    durs = [segundos + 1.0] * len(guion.escenas)
    motor = Motor(guion, cfg, durs, [])
    for i in range(len(guion.escenas)):
        motor.cuadro(motor.inicios[i] + segundos).save(carpeta / f"{guion.slug}-previa-{i + 1:02d}.png")
