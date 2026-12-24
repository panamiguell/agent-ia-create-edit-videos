"""Pruebas con ffmpeg real (se saltan si no está instalado)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from videoia import ffutil
from videoia.config import RAIZ

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="sin ffmpeg")


def test_crear_y_editar(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from videoia.crear import crear_video
    from videoia.editar import editar_video

    salida = crear_video(RAIZ / "guiones" / "primer-empleo-datos.yml")
    assert ffutil.dimensiones(salida) == (1080, 1920)
    assert 20 < ffutil.duracion(salida) < 60

    muestra = tmp_path / "muestra.mp4"
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "generar_muestra.py"), str(muestra)], check=True)
    editado = editar_video(muestra)
    assert ffutil.dimensiones(editado) == (1080, 1920)
    assert ffutil.duracion(editado) < ffutil.duracion(muestra) - 3  # se quitaron pausas
