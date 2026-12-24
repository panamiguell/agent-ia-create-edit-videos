"""Dibuja la imagen de cada escena (fondo degradado + tarjeta) con Pillow.

Cada escena se renderiza una sola vez como PNG; ffmpeg la mantiene en pantalla.
Esto es lo que hace barato el render: no hay animación cuadro a cuadro.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_NEGRITA = [
    "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
_MONO = [
    "C:/Windows/Fonts/consola.ttf", "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]


def _fuente(candidatas: list[str], tam: int, preferida: str | None = None) -> ImageFont.FreeTypeFont:
    for ruta in ([preferida] if preferida else []) + candidatas:
        if ruta and Path(ruta).exists():
            return ImageFont.truetype(ruta, tam)
    return ImageFont.load_default(tam)


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def fondo_degradado(ancho: int, alto: int, arriba: str, abajo: str) -> Image.Image:
    a, b = np.array(_rgb(arriba), np.float32), np.array(_rgb(abajo), np.float32)
    t = np.linspace(0, 1, alto, dtype=np.float32)[:, None, None]
    fila = (a * (1 - t) + b * t).astype(np.uint8)
    return Image.fromarray(np.broadcast_to(fila, (alto, ancho, 3)).copy(), "RGB")


def _ajustar(draw: ImageDraw.ImageDraw, texto: str, fuente, ancho_max: int) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if draw.textlength(prueba, font=fuente) <= ancho_max or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def _texto_centrado(draw, lineas, fuente, cx, y, color, interlineado=1.2) -> int:
    for ln in lineas:
        draw.text((cx, y), ln, font=fuente, fill=color, anchor="ma", stroke_width=2, stroke_fill=(0, 0, 0))
        y += int(fuente.size * interlineado)
    return y


def render_escena(escena_tarjeta: dict | None, indice: int, titulo: str, cfg: dict, base_dir: Path) -> Image.Image:
    v, est = cfg["video"], cfg["estilo"]
    W, H = v["ancho"], v["alto"]
    arriba, abajo = est["fondos"][indice % len(est["fondos"])]
    img = fondo_degradado(W, H, arriba, abajo)
    d = ImageDraw.Draw(img)
    texto, acento = _rgb(est["texto"]), _rgb(est["acento"])
    f_marca = _fuente(_NEGRITA, 44, est.get("fuente_archivo"))
    d.text((W // 2, 110), cfg.get("marca", ""), font=f_marca, fill=acento, anchor="ma")

    t = escena_tarjeta
    if not t:
        t = {"tipo": "titulo", "texto": titulo} if indice == 0 else None
    if not t:
        return img
    cx, ancho_max = W // 2, W - 160
    tipo = t["tipo"]

    if tipo == "titulo":
        f = _fuente(_NEGRITA, 118, est.get("fuente_archivo"))
        lineas = _ajustar(d, t["texto"], f, ancho_max)
        _texto_centrado(d, lineas, f, cx, 330, texto)

    elif tipo == "stat":
        f_num = _fuente(_NEGRITA, 330, est.get("fuente_archivo"))
        f_lbl = _fuente(_NEGRITA, 82, est.get("fuente_archivo"))
        d.text((cx, 380), str(t["valor"]), font=f_num, fill=acento, anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0))
        _texto_centrado(d, _ajustar(d, t["texto"], f_lbl, ancho_max), f_lbl, cx, 780, texto)

    elif tipo == "lista":
        f_tit = _fuente(_NEGRITA, 96, est.get("fuente_archivo"))
        f_it = _fuente(_NEGRITA, 76, est.get("fuente_archivo"))
        y = _texto_centrado(d, _ajustar(d, t.get("texto", ""), f_tit, ancho_max), f_tit, cx, 300, acento)
        y += 50
        for n, item in enumerate(t["items"], 1):
            d.ellipse((90, y + 6, 90 + 84, y + 90), fill=acento)
            d.text((132, y + 48), str(n), font=f_it, fill=(0, 0, 0), anchor="mm")
            lineas = _ajustar(d, item, f_it, ancho_max - 150)
            yy = y
            for ln in lineas:
                d.text((200, yy), ln, font=f_it, fill=texto, stroke_width=2, stroke_fill=(0, 0, 0))
                yy += int(f_it.size * 1.15)
            y = max(yy, y + 100) + 40

    elif tipo == "codigo":
        lineas = t["texto"].rstrip().splitlines()
        tam = 64
        f = _fuente(_MONO, tam, None)
        while tam > 28 and max(d.textlength(ln, font=f) for ln in lineas) > W - 70 * 2 - 80:
            tam -= 2
            f = _fuente(_MONO, tam, None)
        alto_caja = int(len(lineas) * tam * 1.35) + 120
        x0, y0 = 70, 330
        d.rounded_rectangle((x0, y0, W - 70, y0 + alto_caja), 36, fill=(13, 17, 23), outline=acento, width=4)
        for k, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((x0 + 36 + k * 50, y0 + 30, x0 + 66 + k * 50, y0 + 60), fill=col)
        for k, ln in enumerate(lineas):
            d.text((x0 + 40, y0 + 100 + int(k * tam * 1.35)), ln, font=f, fill=(230, 237, 243))

    elif tipo == "imagen":
        ruta = Path(t["ruta"])
        if not ruta.is_absolute():
            ruta = base_dir / ruta
        foto = Image.open(ruta).convert("RGB")
        foto.thumbnail((W - 140, int(H * 0.5)))
        x, y = (W - foto.width) // 2, 300
        mascara = Image.new("L", foto.size, 0)
        ImageDraw.Draw(mascara).rounded_rectangle((0, 0, *foto.size), 40, fill=255)
        img.paste(foto, (x, y), mascara)
        if t.get("texto"):
            f = _fuente(_NEGRITA, 74, est.get("fuente_archivo"))
            _texto_centrado(d, _ajustar(d, t["texto"], f, ancho_max), f, cx, y + foto.height + 50, texto)
    return img
