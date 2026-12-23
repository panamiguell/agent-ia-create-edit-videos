import pytest

from videoia.config import cargar_config, mezclar
from videoia.editar import mapear_tiempo, remapear_palabras, segmentos_habla
from videoia.guion import GuionError, cargar_guion
from videoia.subtitulos import Palabra, estimar_palabras, generar_ass, leer_srt


def test_segmentos_fusiona_y_descarta_cortos():
    # silencios en 2-3 y 5-5.2 (ya filtrado por pausa mínima) y cola final
    silencios = [(2.0, 3.0), (9.0, None)]
    segs = segmentos_habla(10.0, silencios, relleno=0.1, minimo=0.3)
    assert segs == [(0.0, 2.1), (2.9, 9.1)]


def test_segmentos_sin_silencios_es_todo():
    assert segmentos_habla(5.0, [], 0.1, 0.3) == [(0.0, 5.0)]


def test_mapear_tiempo():
    segs = [(0.0, 2.0), (4.0, 6.0)]
    assert mapear_tiempo(1.0, segs) == 1.0
    assert mapear_tiempo(3.0, segs) is None
    assert mapear_tiempo(5.0, segs) == 3.0


def test_remapear_descarta_palabras_cortadas():
    segs = [(0.0, 2.0), (4.0, 6.0)]
    ps = [Palabra("a", 0.5, 0.9), Palabra("b", 2.5, 3.0), Palabra("c", 4.5, 5.0)]
    out = remapear_palabras(ps, segs)
    assert [p.texto for p in out] == ["a", "c"]
    assert out[1].ini == pytest.approx(2.5, abs=0.01)


def test_estimar_palabras_cubre_el_intervalo():
    ps = estimar_palabras("hola mundo, esto es una prueba.", 1.0, 4.0)
    assert ps[0].ini == pytest.approx(1.0)
    assert ps[-1].fin == pytest.approx(4.0)
    assert all(a.fin == pytest.approx(b.ini) for a, b in zip(ps, ps[1:]))


def test_leer_srt(tmp_path):
    f = tmp_path / "a.srt"
    f.write_text("1\n00:00:01,000 --> 00:00:03,000\nhola mundo\n\n2\n00:00:04,000 --> 00:00:05,000\nadiós\n")
    ps = leer_srt(f)
    assert [p.texto for p in ps] == ["hola", "mundo", "adiós"]
    assert ps[0].ini == 1.0 and ps[-1].fin == 5.0


def test_ass_tiene_eventos_y_color_acento():
    cfg = cargar_config()
    ass = generar_ass(estimar_palabras("uno dos tres cuatro", 0, 2), 1080, 1920, cfg)
    assert ass.count("Dialogue:") == 4
    assert "&H0015CCFA" in ass  # #FACC15 en BGR


def test_mezclar_no_muta():
    base = {"a": {"b": 1, "c": 2}}
    out = mezclar(base, {"a": {"b": 9}})
    assert out == {"a": {"b": 9, "c": 2}} and base["a"]["b"] == 1


def test_guion_valida(tmp_path):
    f = tmp_path / "g.yml"
    f.write_text("titulo: t\nescenas:\n  - hola\n  - {texto: x, tarjeta: {tipo: stat, valor: 1, texto: y}}\n")
    g = cargar_guion(f)
    assert len(g.escenas) == 2 and g.slug == "g"
    f.write_text("titulo: t\nescenas:\n  - {texto: x, tarjeta: {tipo: raro}}\n")
    with pytest.raises(GuionError):
        cargar_guion(f)
