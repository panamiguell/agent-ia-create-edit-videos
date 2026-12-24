"""Carga de configuración: config/default.yml + sobrescritura por guion."""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
DEFECTO = RAIZ / "config" / "default.yml"


def mezclar(base: dict, extra: dict | None) -> dict:
    """Mezcla recursiva: `extra` gana sobre `base` (no modifica ninguno)."""
    out = copy.deepcopy(base)
    for clave, valor in (extra or {}).items():
        if isinstance(valor, dict) and isinstance(out.get(clave), dict):
            out[clave] = mezclar(out[clave], valor)
        else:
            out[clave] = copy.deepcopy(valor)
    return out


def cargar_config(extra: dict | None = None, ruta: Path | None = None) -> dict:
    with open(ruta or DEFECTO, encoding="utf-8") as f:
        base = yaml.safe_load(f)
    return mezclar(base, extra)
