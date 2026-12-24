"""Lectura y validación de un guion YAML (ver docs/guion-formato.md)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

TIPOS_TARJETA = {"titulo", "stat", "lista", "codigo", "imagen"}  # motor estático
TIPOS_ANIMADOS = TIPOS_TARJETA | {"chat", "barras", "mito", "vacia", "flujo", "linea_tiempo", "comparar", "cita", "tabla", "capas"}  # motor animado (docs/escenas.md)


class GuionError(ValueError):
    pass


@dataclass
class Escena:
    texto: str
    tarjeta: dict | None = None
    audio: Path | None = None  # narración ya grabada o clonada (sustituye a la voz sintética)
    avatar: bool | None = None  # False oculta el avatar en esta escena (motor animado)


@dataclass
class Guion:
    titulo: str
    escenas: list[Escena]
    config: dict = field(default_factory=dict)
    ruta: Path | None = None
    fuente: dict | None = None  # {nombre, url, fecha} si el guion nace de una noticia

    @property
    def slug(self) -> str:
        base = self.ruta.stem if self.ruta else self.titulo
        return "".join(c if c.isalnum() or c in "-_" else "-" for c in base.lower()).strip("-")


def cargar_guion(ruta: Path) -> Guion:
    ruta = Path(ruta)
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise GuionError(f"{ruta}: el guion debe ser un mapa YAML con `titulo` y `escenas`")
    escenas_raw = datos.get("escenas")
    if not escenas_raw or not isinstance(escenas_raw, list):
        raise GuionError(f"{ruta}: falta la lista `escenas`")
    escenas = []
    for i, e in enumerate(escenas_raw, 1):
        if isinstance(e, str):  # atajo: una escena es solo texto
            e = {"texto": e}
        texto = (e.get("texto") or "").strip()
        if not texto:
            raise GuionError(f"{ruta}: la escena {i} no tiene `texto`")
        tarjeta = e.get("tarjeta")
        if tarjeta is not None:
            if isinstance(tarjeta, str):
                tarjeta = {"tipo": "titulo", "texto": tarjeta}
            if tarjeta.get("tipo") not in TIPOS_ANIMADOS:
                raise GuionError(
                    f"{ruta}: escena {i}: tarjeta.tipo debe ser uno de {sorted(TIPOS_ANIMADOS)}"
                )
        if "[REVISAR]" in texto or "[REVISAR]" in str(tarjeta):
            raise GuionError(f"{ruta}: la escena {i} aún tiene la marca [REVISAR]: reescríbela antes de crear el video")
        audio = Path(e["audio"]) if e.get("audio") else None
        if audio and not audio.is_absolute():
            audio = ruta.parent / audio
        escenas.append(Escena(texto, tarjeta, audio, e.get("avatar")))
    return Guion(
        titulo=str(datos.get("titulo", ruta.stem)),
        escenas=escenas,
        config=datos.get("config") or {},
        ruta=ruta,
        fuente=_fuente(datos.get("fuente"), ruta),
    )


def _fuente(f, ruta: Path) -> dict | None:
    if f is None:
        return None
    if not isinstance(f, dict) or not all(f.get(k) for k in ("nombre", "url", "fecha")):
        raise GuionError(f"{ruta}: `fuente` debe tener nombre, url y fecha")
    return {k: str(f[k]) for k in ("nombre", "url", "fecha")}
