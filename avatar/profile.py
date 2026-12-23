"""Perfil de avatar: un YAML con proporciones, colores y rasgos de una persona.

Digitalizar a otra persona = copiar ``profiles/_template.yaml`` y cambiar valores
(o generarlo con ``python -m avatar from-photo``). Todo lo que falte toma el
valor por defecto de ``DEFAULTS``; una clave desconocida da error para cazar typos.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import yaml

PROFILES_DIR = Path(__file__).parent / "profiles"

# Proporciones relativas: 1.0 = promedio. Colores en hex "#RRGGBB".
DEFAULTS: dict = {
    "name": "persona",
    "seed": 1,  # semilla de los mechones de pelo
    "head": {
        "width": 1.0,
        "height": 1.0,
        "depth": 1.0,
        "jaw_width": 1.0,  # mandíbula
        "chin": 0.0,  # -1 corto .. +1 largo
        "cheeks": 1.0,
    },
    "skin": {"tone": "#B98563", "blush": 0.25, "shadow_tint": "#7A4A5E"},
    "eyes": {
        "size": 1.0,
        "spacing": 1.0,
        "height": 0.0,  # sube/baja los ojos
        "tilt": 0.0,  # grados; + = comisura externa arriba
        "openness": 0.7,  # 0 = entrecerrados .. 1 = muy abiertos
        "iris_color": "#3A2418",
        "iris_size": 1.0,
    },
    "brows": {
        "color": "#1C1715",
        "thickness": 1.0,
        "length": 1.0,
        "height": 0.0,
        "tilt": 0.0,  # grados; + = extremo externo arriba
    },
    "nose": {"size": 1.0, "width": 1.0, "length": 1.0},
    "mouth": {
        "width": 1.0,
        "height": 0.0,  # posición vertical
        "lip_color": "#B2605A",
        "default_smile": 0.35,
        "teeth": "#F4F0E8",
    },
    "ears": {"size": 1.0, "earring": "none"},  # none | left | right | both
    "hair": {
        "style": "short_messy",  # short_messy | buzz | bald
        "color": "#1B1716",
        "height": 1.0,
        "tufts": 12,
        "sideburns": 1.0,
    },
    "facial_hair": {"stubble": 0.0, "color": "#2A201C"},  # 0..1
    "glasses": {"enabled": False, "color": "#16161A", "width": 1.0, "height": 1.0},
    "render": {
        "style": "voxel",  # voxel (barato, estilo bloques) | smooth (suave, más lento)
        "outline_color": "#211212",  # contorno de la silueta (claro si el fondo es oscuro/morado)
        "outline_width": 2,  # grosor en px del sprite (540x640)
        "voxel_size": 0.022,  # más chico = más detalle y más costo (0.036 = bloques grandes)
    },
    "body": {
        "shoulder_width": 1.0,
        "neck": 1.0,
        "shirt_color": "#3F62D6",
        "shirt_style": "hoodie",  # hoodie | tshirt
        "print": "none",  # estampado en el pecho: none | robot | bars
        "print_color": "#FACC15",
    },
}

_HEX = "0123456789abcdefABCDEF"


def _is_color(v) -> bool:
    return isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(c in _HEX for c in v[1:])


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    """'#RRGGBB' -> (r, g, b) en 0..1."""
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (1, 3, 5))  # type: ignore[return-value]


def _merge(base: dict, over: dict, path: str = "") -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if k not in base:
            raise ValueError(f"Clave desconocida en el perfil: '{path}{k}'")
        if isinstance(base[k], dict):
            if not isinstance(v, dict):
                raise ValueError(f"'{path}{k}' debe ser un bloque (clave: valor)")
            out[k] = _merge(base[k], v, f"{path}{k}.")
        else:
            out[k] = v
    return out


def _validate(d: dict, ref: dict = DEFAULTS, path: str = "") -> None:
    for k, rv in ref.items():
        v = d[k]
        if isinstance(rv, dict):
            _validate(v, rv, f"{path}{k}.")
        elif _is_color(rv):
            if not _is_color(v):
                raise ValueError(f"'{path}{k}' debe ser un color '#RRGGBB', recibí {v!r}")
        elif isinstance(rv, bool):
            if not isinstance(v, bool):
                raise ValueError(f"'{path}{k}' debe ser true/false")
        elif isinstance(rv, (int, float)):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError(f"'{path}{k}' debe ser un número, recibí {v!r}")


def _validate_enums(d: dict) -> None:
    if d["hair"]["style"] not in ("short_messy", "buzz", "bald"):
        raise ValueError("hair.style debe ser short_messy, buzz o bald")
    if d["ears"]["earring"] not in ("none", "left", "right", "both"):
        raise ValueError("ears.earring debe ser none, left, right o both")
    if d["render"]["style"] not in ("voxel", "smooth"):
        raise ValueError("render.style debe ser voxel o smooth")
    if d["body"]["print"] not in ("none", "robot", "bars"):
        raise ValueError("body.print debe ser none, robot o bars")
    if d["body"]["shirt_style"] not in ("hoodie", "tshirt"):
        raise ValueError("body.shirt_style debe ser hoodie o tshirt")


def load_profile(path_or_name: str | Path) -> dict:
    """Carga un perfil por ruta o por nombre (busca en ``avatar/profiles``)."""
    p = Path(path_or_name)
    if not p.exists():
        p = PROFILES_DIR / f"{path_or_name}.yaml"
    if not p.exists():
        raise FileNotFoundError(f"No encuentro el perfil '{path_or_name}'")
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    prof = _merge(DEFAULTS, raw)
    _validate(prof)
    _validate_enums(prof)
    return prof


def profile_hash(prof: dict, extra: str = "") -> str:
    blob = json.dumps(prof, sort_keys=True) + extra
    return hashlib.sha1(blob.encode()).hexdigest()[:12]


def dump_profile(prof: dict, path: Path, header: str = "") -> None:
    text = yaml.safe_dump(prof, sort_keys=False, allow_unicode=True)
    path.write_text((header + "\n" if header else "") + text, encoding="utf-8")
