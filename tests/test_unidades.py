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


def test_alinear_a_cuadros_son_cuadros_enteros_y_no_se_solapan():
    from videoia.editar import alinear_a_cuadros

    segs = alinear_a_cuadros([(0.013, 1.0), (0.99, 2.0), (3.0, 3.01)], 30)
    for a, b in segs:
        assert round(a * 30) == pytest.approx(a * 30) and round((b - a) * 30) == pytest.approx((b - a) * 30)
    assert all(x[1] <= y[0] + 1e-9 for x, y in zip(segs, segs[1:]))
    assert all(b > a for a, b in segs)


def test_filtro_audio_concatena_todos_los_trozos():
    from videoia.editar import filtro_audio

    f = filtro_audio([(0, 1), (2, 3)], loudnorm=True)
    assert "concat=n=2:v=0:a=1" in f and "loudnorm" in f


def test_filtro_video_vertical_no_recorta_de_mas():
    from videoia.editar import filtro_video

    f = filtro_video(1.0, 1080, 1920, 1080, 1920, 30, 0.0, False)
    assert f.startswith("crop=1080:1920,crop=1080:1920")
    assert "ass=" not in f
    assert "setpts=PTS+2.500000/TB,ass=sub.ass" in filtro_video(1.1, 1280, 720, 1080, 1920, 30, 2.5, True)


def test_proveedor_auto_sin_voz_cae_a_silencio(monkeypatch, tmp_path):
    from videoia import tts

    monkeypatch.setattr(tts, "VOCES", tmp_path)
    monkeypatch.setitem(__import__("sys").modules, "edge_tts", None)  # simula no instalado
    monkeypatch.setitem(__import__("sys").modules, "piper_tts", None)
    r = tts.resolver_proveedor({"proveedor": "auto", "voz": None})
    assert r["proveedor"] == "silencio"


def test_proveedor_auto_prefiere_edge(monkeypatch):
    import sys
    import types

    from videoia import tts

    monkeypatch.setitem(sys.modules, "edge_tts", types.ModuleType("edge_tts"))
    assert tts.resolver_proveedor({"proveedor": "auto"})["proveedor"] == "edge"
    assert tts.resolver_proveedor({"proveedor": "piper"})["proveedor"] == "piper"


def test_filtro_complejo_corto_va_en_la_linea_de_comandos(tmp_path):
    from videoia import ffutil

    assert ffutil.filtro_complejo("[0:v]null[a];\n[a]null[b]", tmp_path) == ["-filter_complex", "[0:v]null[a];[a]null[b]"]


@pytest.mark.parametrize("ayuda,esperada", [("... -filter_complex_script ...", "-filter_complex_script"),
                                            ("... -/filter_complex ...", "-/filter_complex")])
def test_filtro_complejo_largo_usa_la_opcion_que_entiende_ffmpeg(tmp_path, monkeypatch, ayuda, esperada):
    import subprocess
    from types import SimpleNamespace

    from videoia import ffutil

    monkeypatch.setattr(ffutil, "_opcion_archivo", None)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=ayuda))
    args = ffutil.filtro_complejo("x" * 20000, tmp_path, "f.txt")
    assert args == [esperada, "f.txt"] and (tmp_path / "f.txt").read_text() == "x" * 20000
