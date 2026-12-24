"""Motor animado: pruebas rápidas (sin voz de internet; con silencio sintético)."""
import shutil

import pytest
from PIL import Image

from videoia import ffutil
from videoia.animado import estilo as E
from videoia.animado.escenas import REGISTRO
from videoia.config import RAIZ, cargar_config
from videoia.guion import TIPOS_ANIMADOS


def test_registro_coincide_con_guion():
    assert set(REGISTRO) == TIPOS_ANIMADOS


def test_fuentes_incluidas():
    for n in ("Anton-Regular.ttf", "Barlow-Bold.ttf", "Barlow-SemiBold.ttf"):
        assert (E.FUENTES_DIR / n).exists()


def test_tokens_marcas():
    assert E.tokens("tu *primer proyecto* de _datos_") == [
        ("tu", "n"), ("primer", "b"), ("proyecto", "b"), ("de", "n"), ("datos", "s")]
    assert E.tokens("snake_case no se marca") == [("snake_case", "n"), ("no", "n"), ("se", "n"), ("marca", "n")]


def test_lineas_caben():
    pal = {"tinta": (0, 0, 0), "blanco": (255, 255, 255), "etiqueta": (255, 0, 0)}
    ln = E.lineas_marcadas("UN TÍTULO MUY LARGO PARA PROBAR QUE *CABE* EN LA BANDA SUPERIOR", pal, 950, 190,
                           80, 4, alto_max=470)
    assert 1 <= len(ln.sprites) <= 4
    assert all(s.width <= 960 for s in ln.sprites) and ln.alto <= 470


def test_easing_limites():
    for f in (E.salida, E.entrada_salida, E.lineal):
        assert f(0) == 0 and abs(f(1) - 1) < 1e-9
    assert E.rebote(1) == pytest.approx(1)


GUION = """
titulo: Prueba
config:
  motor: animado
  voz: {proveedor: silencio, velocidad: 400}
escenas:
  - {texto: "Hola, esto es una prueba corta.", tarjeta: {tipo: titulo, texto: "HOLA *MUNDO*"}}
  - {texto: "Cuenta hasta noventa.", tarjeta: {tipo: stat, valor: "90%", texto: "listo"}}
  - {texto: "Un mensaje escrito.", tarjeta: {tipo: chat, texto: "CHAT", mensaje: "Hola amigo", resaltar: ["amigo"]}}
  - {texto: "Barras.", tarjeta: {tipo: barras, titulo: "BARRAS", datos: {a: 3, b: 5}}}
  - {texto: "Código.", tarjeta: {tipo: codigo, titulo: "SQL", texto: "SELECT 1;"}}
  - {texto: "Lista.", tarjeta: {tipo: lista, texto: "LISTA", items: [uno, dos], marcas: [si, no]}}
  - {texto: "Mito.", tarjeta: {tipo: mito, mito: "a", realidad: "b"}}
  - "Escena sin tarjeta."
"""


def test_previa_todas_las_escenas(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    g = tmp_path / "prueba.yml"
    g.write_text(GUION, encoding="utf-8")
    from videoia.crear import crear_video
    crear_video(g, previa=True)
    pngs = sorted((tmp_path / "salidas").glob("prueba-previa-*.png"))
    assert len(pngs) == 8
    assert Image.open(pngs[0]).size == (1080, 1920)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="sin ffmpeg")
def test_video_animado(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    g = tmp_path / "prueba.yml"
    g.write_text(GUION, encoding="utf-8")
    from videoia.crear import crear_video
    out = crear_video(g)
    assert ffutil.dimensiones(out) == (1080, 1920)
    assert ffutil.tiene_audio(out) and ffutil.duracion(out) > 5
    assert (tmp_path / "salidas" / "prueba-portada.png").exists()


def test_config_por_defecto_es_valida():
    cfg = cargar_config()
    assert cfg["motor"] in ("estatico", "animado")
    assert len(cfg["animado"]["paleta"]["bandas"]) >= 2
    assert (RAIZ / "guiones" / "muestra-animada.yml").exists()


def test_guion_avatar_por_escena(tmp_path):
    from videoia.guion import cargar_guion
    g = tmp_path / "a.yml"
    g.write_text('titulo: x\nescenas:\n  - {texto: "uno"}\n  - {texto: "dos", avatar: false}\n', encoding="utf-8")
    es = cargar_guion(g).escenas
    assert es[0].avatar is None and es[1].avatar is False


def test_avatar_posicion_invalida():
    from videoia.animado.avatar_capa import AvatarError, CapaAvatar
    cfg = {"perfil": "miguel", "pos": "arriba", "ancho": 0.3}
    with pytest.raises(AvatarError):
        CapaAvatar(cfg, 30, None, 1.0, [True], [0.0], 1080, 1920)
