"""Piezas visuales comunes del motor animado: paleta, fuentes, easing, sprites y texto marcado.

Todo lo caro (cajas, texto, cubos) se dibuja UNA vez como sprite RGBA y se cachea;
en cada cuadro solo se pega. Por eso el render es liviano (sin GPU, 12 GB de RAM).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import RAIZ

FUENTES_DIR = RAIZ / "assets" / "fuentes"
_MONO = [
    "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/consola.ttf", "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
]
_ARCHIVOS = {"titulo": "Anton-Regular.ttf", "texto": "Barlow-Bold.ttf", "suave": "Barlow-SemiBold.ttf"}


def rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def aclarar(c: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    return tuple(int(v + (255 - v) * f) for v in c)  # type: ignore[return-value]


def oscurecer(c: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    return tuple(int(v * (1 - f)) for v in c)  # type: ignore[return-value]


@lru_cache(maxsize=None)
def fuente(clase: str, tam: int) -> ImageFont.FreeTypeFont:
    """clase: titulo (Anton, condensada) | texto (Barlow Bold) | suave (Barlow SemiBold) | mono."""
    if clase in _ARCHIVOS:
        ruta = FUENTES_DIR / _ARCHIVOS[clase]
        if ruta.exists():
            return ImageFont.truetype(str(ruta), tam)
    else:
        for r in _MONO:
            if Path(r).exists():
                return ImageFont.truetype(r, tam)
    return ImageFont.load_default(tam)


# ---------------------------------------------------------------- easing (t de 0 a 1)
def lim(t: float) -> float:
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def lineal(t: float) -> float:
    return lim(t)


def salida(t: float) -> float:  # frena al final
    return 1 - (1 - lim(t)) ** 3


def entrada_salida(t: float) -> float:
    t = lim(t)
    return 4 * t**3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def rebote(t: float) -> float:  # se pasa un poco y vuelve (efecto "pop")
    t = lim(t)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def prog(t: float, ini: float, dur: float) -> float:
    """Avance 0..1 de una animación que empieza en `ini` y dura `dur` segundos."""
    return lim((t - ini) / dur) if dur > 0 else (1.0 if t >= ini else 0.0)


# ---------------------------------------------------------------- pegado de sprites
@lru_cache(maxsize=64)
def _lut(a32: int) -> list[int]:
    return [int(i * a32 / 32) for i in range(256)]


def pegar(lienzo: Image.Image, spr: Image.Image, x: float, y: float, alfa: float = 1.0) -> None:
    if alfa <= 0.01:
        return
    x, y = int(round(x)), int(round(y))
    if alfa >= 0.98:
        lienzo.paste(spr, (x, y), spr)
    else:
        mascara = spr.getchannel("A").point(_lut(round(alfa * 32)))
        lienzo.paste(spr, (x, y), mascara)


def revelar(spr: Image.Image, p: float) -> Image.Image | None:
    """Recorta el sprite de izquierda a derecha (efecto "wipe")."""
    w = int(spr.width * lim(p))
    return spr.crop((0, 0, w, spr.height)) if w > 0 else None


@lru_cache(maxsize=256)
def caja(w: int, h: int, relleno: tuple, borde: tuple, grosor: int = 6, radio: int = 28,
         sombra: int = 10, color_sombra: tuple | None = None) -> Image.Image:
    """Rectángulo redondeado con borde y sombra dura (estilo "sticker"), suavizado a 2x."""
    ss = 2
    W, H = (w + sombra) * ss, (h + sombra) * ss
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if sombra:
        d.rounded_rectangle((sombra * ss, sombra * ss, W - 1, H - 1), radio * ss, fill=color_sombra or borde)
    d.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radio * ss, fill=relleno, outline=borde, width=grosor * ss)
    return im.resize((w + sombra, h + sombra), Image.LANCZOS)


@lru_cache(maxsize=512)
def texto_sprite(texto: str, clase: str, tam: int, color: tuple, borde: tuple | None = None,
                 grosor: int = 0) -> Image.Image:
    f = fuente(clase, tam)
    x0, y0, x1, y1 = f.getbbox(texto, anchor="ls", stroke_width=grosor)
    im = Image.new("RGBA", (x1 - x0 + 4, y1 - y0 + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - x0, 2 - y0), texto, font=f, fill=color, anchor="ls",
                            stroke_width=grosor, stroke_fill=borde)
    return im


def envolver(texto: str, f: ImageFont.FreeTypeFont, ancho: int) -> list[str]:
    lineas, actual = [], ""
    for p in texto.split():
        prueba = f"{actual} {p}".strip()
        if f.getlength(prueba) <= ancho or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


def texto_ajustado(texto: str, ancho: int, alto: int, tam_max: int, tam_min: int = 26, clase: str = "texto",
                   interlineado: float = 1.18, max_lineas: int = 7) -> tuple[list[str], int]:
    """Líneas y tamaño más grande con el que el texto cabe en `ancho` x `alto`."""
    lineas, tam = [], tam_max
    for tam in range(tam_max, tam_min - 1, -2):
        f = fuente(clase, tam)
        lineas = envolver(texto, f, ancho)
        if len(lineas) <= max_lineas and len(lineas) * int(tam * interlineado) <= alto \
                and all(f.getlength(ln) <= ancho for ln in lineas):
            break
    return lineas, tam


# ---------------------------------------------------------------- texto con marcas
# *así* = bloque oscuro con letras blancas; _así_ = subrayado de color de etiqueta.
_PAT = re.compile(r"(\*[^*]+\*|(?<!\w)_[^_]+_(?!\w))")


def tokens(texto: str) -> list[tuple[str, str]]:
    """Palabras con su estilo: n (normal), b (bloque), s (subrayado)."""
    out: list[tuple[str, str]] = []
    for parte in _PAT.split(texto):
        if not parte:
            continue
        tipo = "n"
        if len(parte) > 2 and parte[0] == "*" and parte[-1] == "*":
            tipo, parte = "b", parte[1:-1]
        elif len(parte) > 2 and parte[0] == "_" and parte[-1] == "_":
            tipo, parte = "s", parte[1:-1]
        out += [(w, tipo) for w in parte.split()]
    return out


def _runs(linea: list[tuple[str, str]]) -> list[tuple[str, str]]:
    runs: list[list[str]] = []
    for w, t in linea:
        if runs and runs[-1][1] == t:
            runs[-1][0] += " " + w
        else:
            runs.append([w, t])
    return [(a, b) for a, b in runs]


def _medir(linea, f) -> float:
    runs = _runs(linea)
    padx = f.size * 0.22
    return sum(f.getlength(t) + (2 * padx if k == "b" else 0) for t, k in runs) + f.getlength(" ") * (len(runs) - 1)


def _envolver_marcado(toks, f, ancho):
    lineas: list[list[tuple[str, str]]] = []
    actual: list[tuple[str, str]] = []
    for tk in toks:
        if actual and _medir(actual + [tk], f) > ancho:
            lineas.append(actual)
            actual = []
        actual.append(tk)
    if actual:
        lineas.append(actual)
    return lineas


@dataclass
class Lineas:
    sprites: list[Image.Image]
    paso: int  # separación vertical entre líneas
    tam: int

    @property
    def alto(self) -> int:
        return self.paso * (len(self.sprites) - 1) + (self.sprites[-1].height if self.sprites else 0)


def _linea_sprite(linea, f, pal) -> Image.Image:
    cap = -f.getbbox("H", anchor="ls")[1]
    acc = -f.getbbox("Á", anchor="ls")[1]
    pv, px = int(f.size * 0.10), int(f.size * 0.22)
    base = acc + pv
    runs = _runs(linea)
    espacio = f.getlength(" ")
    ancho = int(_medir(linea, f)) + 8
    im = Image.new("RGBA", (ancho, base + int(f.size * 0.2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 2.0
    for txt, tipo in runs:
        w = f.getlength(txt)
        if tipo == "b":
            d.rectangle((x, base - cap - pv, x + w + 2 * px, base + pv), fill=pal["tinta"])
            d.text((x + px, base), txt, font=f, fill=pal["blanco"], anchor="ls")
            x += w + 2 * px
        else:
            d.text((x, base), txt, font=f, fill=pal["tinta"], anchor="ls")
            if tipo == "s":
                gy = base + int(f.size * 0.07)
                d.rectangle((x, gy, x + w, gy + max(6, int(f.size * 0.09))), fill=pal["etiqueta"])
            x += w
        x += espacio
    return im


def lineas_marcadas(texto: str, pal: dict, ancho_max: int, tam_max: int, tam_min: int = 60,
                    max_lineas: int = 4, alto_max: int = 10_000, clase: str = "titulo",
                    mayus: bool = True) -> Lineas:
    """Divide el texto en líneas y elige el tamaño más grande que cabe en ancho, líneas y alto."""
    toks = tokens(texto.upper() if mayus else texto)
    for tam in range(tam_max, tam_min - 1, -6):
        f = fuente(clase, tam)
        lineas = _envolver_marcado(toks, f, ancho_max)
        cap = -f.getbbox("H", anchor="ls")[1]
        paso = cap + 2 * int(f.size * 0.10) + int(f.size * 0.16)
        alto = paso * (len(lineas) - 1) + cap + int(f.size * 0.3)
        if len(lineas) <= max_lineas and alto <= alto_max and all(_medir(ln, f) <= ancho_max for ln in lineas):
            break
    sprites = [_linea_sprite(ln, f, pal) for ln in lineas]
    return Lineas(sprites, paso, f.size)


# ---------------------------------------------------------------- cubos isométricos
@lru_cache(maxsize=128)
def cubo(lado: int, color: tuple, tinta: tuple) -> Image.Image:
    """Cubo isométrico con contorno de dibujo (mismo estilo "bloque" del avatar)."""
    ss = 3
    s = lado * ss
    w, h = int(1.7320508 * s), 2 * s
    pad = 8 * ss
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda x, y: (x + pad, y + pad)  # noqa: E731
    c = P(w / 2, s)
    sup, izq, der = [P(w / 2, 0), P(w, s / 2), c, P(0, s / 2)], \
        [P(0, s / 2), c, P(w / 2, h), P(0, 1.5 * s)], [c, P(w, s / 2), P(w, 1.5 * s), P(w / 2, h)]
    for pts, col in ((sup, aclarar(color, 0.45)), (izq, color), (der, oscurecer(color, 0.22))):
        d.polygon(pts, fill=col)
    for pts in (sup, izq, der):
        d.line(pts + [pts[0]], fill=tinta, width=5 * ss, joint="curve")
    return im.resize((im.width // ss, im.height // ss), Image.LANCZOS)


PRESETS_CUBOS = {
    "escalera": [(i, 0, k) for i in range(4) for k in range(i + 1)],
    "piramide": [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 0, 2)],
    "torre": [(0, 0, k) for k in range(5)],
    "muralla": [(i, 0, 0) for i in range(4)] + [(1, 0, 1), (2, 0, 1), (1, 0, 2)],
    "ele": [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (0, 2, 0), (0, 0, 1), (0, 0, 2), (2, 0, 1)],
    "puente": [(0, 0, 0), (0, 0, 1), (0, 0, 2), (3, 0, 0), (3, 0, 1), (3, 0, 2), (1, 0, 2), (2, 0, 2)],
    "cruz": [(1, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0), (1, 2, 0), (1, 1, 1), (1, 1, 2)],
    "zigzag": [(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1), (2, 1, 1), (2, 2, 1), (2, 2, 2), (3, 2, 2)],
}


def disposicion_cubos(nombre: str, lado: int) -> list[tuple[int, int, int, int]]:
    """Devuelve [(x, y, k, orden)] relativos al origen, ya ordenados de atrás hacia adelante."""
    celdas = sorted(PRESETS_CUBOS[nombre], key=lambda c: (c[0] + c[1] + c[2], c[2]))
    return [(int((i - j) * 0.8660254 * lado), int((i + j) * 0.5 * lado - k * lado), k, n)
            for n, (i, j, k) in enumerate(celdas)]


def calcular_banda_mascara(w: int, h_izq: int, h_der: int) -> Image.Image:
    """Máscara 'L' de la banda de color superior con borde inferior inclinado (suavizada)."""
    ss = 2
    m = Image.new("L", (w * ss, max(h_izq, h_der) * ss + 4), 0)
    ImageDraw.Draw(m).polygon([(0, 0), (w * ss, 0), (w * ss, h_der * ss), (0, h_izq * ss)], fill=255)
    return m.resize((w, m.height // ss), Image.LANCZOS)


def oscila(t: float, periodo: float = 2.4, amp: float = 8.0, fase: float = 0.0) -> float:
    return math.sin(2 * math.pi * t / periodo + fase) * amp


@lru_cache(maxsize=64)
def losa(lado: int, grosor: int, color: tuple, tinta: tuple) -> Image.Image:
    """Placa isométrica (un cubo achatado), para diagramas de capas."""
    ss = 3
    s, g = lado * ss, grosor * ss
    w, h = int(1.7320508 * s), s + g
    pad = 8 * ss
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda x, y: (x + pad, y + pad)  # noqa: E731
    sup = [P(w / 2, 0), P(w, s / 2), P(w / 2, s), P(0, s / 2)]
    izq = [P(0, s / 2), P(w / 2, s), P(w / 2, s + g), P(0, s / 2 + g)]
    der = [P(w / 2, s), P(w, s / 2), P(w, s / 2 + g), P(w / 2, s + g)]
    for pts, col in ((sup, aclarar(color, 0.45)), (izq, color), (der, oscurecer(color, 0.22))):
        d.polygon(pts, fill=col)
    for pts in (sup, izq, der):
        d.line(pts + [pts[0]], fill=tinta, width=5 * ss, joint="curve")
    return im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
