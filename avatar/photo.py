"""Sugerir un perfil a partir de una foto (todo local; nada se sube a ningún servicio).

Solo estima lo que se puede medir con confianza: tono de piel, color de pelo y la
proporción ancho/alto de la cara. El resto (cejas, nariz, pelo, accesorios) se afina
a mano en el YAML. Detección de cara automática solo si está instalado OpenCV
(opcional); si no, pasa ``--face x,y,w,h`` en píxeles.
"""
from __future__ import annotations

import colorsys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .profile import DEFAULTS, _merge


def _hex(rgb) -> str:
    r, g, b = (int(max(0, min(255, round(v)))) for v in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _normalize_lightness(rgb, target: float) -> tuple[float, float, float]:
    """Lleva la luminosidad al rango de un tono "de caricatura", conservando el matiz."""
    h, l, s = colorsys.rgb_to_hls(*(v / 255.0 for v in rgb))
    r, g, b = colorsys.hls_to_rgb(h, target, min(1.0, s * 1.05))
    return r * 255, g * 255, b * 255


def detect_face(img: Image.Image) -> tuple[int, int, int, int] | None:
    try:
        import cv2  # type: ignore
    except ImportError:
        return None
    gray = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
    cas = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = cas.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    return int(x), int(y), int(w), int(h)


def _median(img: Image.Image, box) -> np.ndarray:
    a = np.asarray(img.crop(tuple(int(v) for v in box)).convert("RGB")).reshape(-1, 3)
    return np.median(a, 0)


def suggest_profile(photo: Path, name: str, face: tuple[int, int, int, int] | None = None) -> dict:
    img = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
    img.thumbnail((1600, 1600))  # 'face' debe venir en coordenadas de esta imagen reducida
    box = face or detect_face(img)
    if box is None:
        raise SystemExit(
            "No pude ubicar la cara. Pasa --face x,y,w,h (en píxeles de la foto original)\n"
            "o instala opcionalmente opencv-python-headless para detección automática."
        )
    x, y, w, h = box
    skin_patches = [
        (x + 0.20 * w, y + 0.55 * h, x + 0.38 * w, y + 0.72 * h),  # mejilla izquierda
        (x + 0.62 * w, y + 0.55 * h, x + 0.80 * w, y + 0.72 * h),  # mejilla derecha
        (x + 0.42 * w, y + 0.12 * h, x + 0.58 * w, y + 0.24 * h),  # frente
    ]
    skin = np.median([_median(img, b) for b in skin_patches], 0)
    skin = _normalize_lightness(skin, 0.52)
    hair_box = (x + 0.25 * w, max(0, y - 0.16 * h), x + 0.75 * w, max(1, y + 0.04 * h))
    hair = _median(img, hair_box)
    hair = _normalize_lightness(hair, min(0.35, max(0.06, colorsys.rgb_to_hls(*(hair / 255))[1])))
    ratio = w / h  # cara típica ~0.80
    overrides = {
        "name": name,
        "skin": {"tone": _hex(skin)},
        "hair": {"color": _hex(hair)},
        "head": {"width": round(float(np.clip(ratio / 0.80, 0.85, 1.2)), 2)},
    }
    return _merge(DEFAULTS, overrides)
