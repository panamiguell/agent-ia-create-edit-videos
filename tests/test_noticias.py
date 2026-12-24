"""Pruebas del extractor de noticias: todo offline, con feeds de ejemplo y un descargador falso."""
from datetime import datetime, timezone

import pytest
import yaml

from videoia import noticias as nt
from videoia.guion import GuionError, cargar_guion

AHORA = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)

RSS = b"""<?xml version="1.0"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
<item><title>OpenAI launches new model</title>
 <link>https://example.com/a/?utm_source=x&amp;id=7#frag</link>
 <pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate>
 <description>&lt;p&gt;A &lt;b&gt;new&lt;/b&gt; model &amp;amp; more.&lt;/p&gt;&lt;script&gt;bad()&lt;/script&gt;</description></item>
<item><title>Old story</title><link>https://example.com/old</link>
 <pubDate>Mon, 01 Jan 2026 10:00:00 GMT</pubDate></item>
<item><title>Sin enlace</title></item>
<item><title>Enlace raro</title><link>javascript:alert(1)</link></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>New OpenAI model launches today</title>
 <link rel="alternate" href="https://press.example.org/openai-model"/>
 <updated>2026-12-22T15:30:00Z</updated><summary>Cobertura independiente.</summary></entry>
<entry><title>Cooking tips</title><link href="https://press.example.org/cook"/>
 <updated>2026-12-22T15:30:00Z</updated></entry></feed>"""


def fuente(id="f1", **kw):
    return nt.Fuente(id=id, nombre=f"Fuente {id}", url=f"https://{id}.example/feed", **kw)


def test_parsea_rss_limpia_html_y_canoniza_url():
    ns = nt.parsear_feed(RSS, fuente(), AHORA)
    assert [n["titulo"] for n in ns] == ["OpenAI launches new model", "Old story"]
    n = ns[0]
    assert n["url"] == "https://example.com/a?id=7"  # sin utm ni fragmento
    assert n["fecha"] == "2026-12-22T10:00:00Z" and not n["fecha_aprox"]
    assert n["resumen"] == "A new model & more."  # sin etiquetas ni script
    assert n["fuente"] == "Fuente f1" and len(n["id"]) == 8


def test_parsea_atom():
    ns = nt.parsear_feed(ATOM, fuente("f2", tipo="prensa"), AHORA)
    assert ns[0]["url"] == "https://press.example.org/openai-model"
    assert ns[0]["fecha"] == "2026-12-22T15:30:00Z" and ns[0]["tipo"] == "prensa"


def test_rechaza_entidades_xml():
    malo = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss><channel/></rss>'
    with pytest.raises(nt.NoticiasError, match="DOCTYPE"):
        nt.parsear_feed(malo, fuente(), AHORA)
    with pytest.raises(nt.NoticiasError, match="XML inválido"):
        nt.parsear_feed(b"<rss><oops>", fuente(), AHORA)


def test_actualizar_deduplica_filtra_edad_y_aisla_errores():
    fs = [fuente("f1"), fuente("f2", tipo="prensa", filtrar=True), fuente("f3")]
    feeds = {"https://f1.example/feed": RSS, "https://f2.example/feed": ATOM}

    def falso(url, etag, mod, espera, maximo):
        if url not in feeds:
            raise nt.NoticiasError(f"{url}: HTTP 500")
        return 200, feeds[url], {"ETag": "abc"}

    banco = nt.cargar_banco("/no/existe.json")
    palabras = {"fuertes": ["openai"]}
    r = nt.actualizar(fs, banco, {"max_edad_dias": 7}, palabras, falso, AHORA)
    assert r["nuevas"] == 2 and r["filtradas"] == 1 and "f3" in r["errores"]
    assert banco["fuentes"]["f1"]["etag"] == "abc"
    # segunda pasada: nada nuevo
    assert nt.actualizar(fs, banco, {"max_edad_dias": 7}, palabras, falso, AHORA)["nuevas"] == 0


def test_actualizar_usa_304_sin_tocar_el_banco():
    banco = {"noticias": {}, "fuentes": {"f1": {"etag": "abc"}}}
    vistos = {}

    def falso(url, etag, mod, espera, maximo):
        vistos["etag"] = etag
        return 304, b"", {}

    r = nt.actualizar([fuente()], banco, {}, {}, falso, AHORA)
    assert vistos["etag"] == "abc" and r["sin_cambios"] == 1 and not banco["noticias"]


def _banco_con_historia():
    fs = [fuente("f1"), fuente("f2", tipo="prensa")]
    banco = {"noticias": {}, "fuentes": {}}
    for f, feed in zip(fs, (RSS, ATOM)):
        for n in nt.parsear_feed(feed, f, AHORA):
            n["aciertos"] = nt.aciertos(n, {"fuertes": ["openai"]})
            banco["noticias"][n["id"]] = n
    return fs, banco


def test_ranking_premia_cobertura_en_varias_fuentes_y_frescura():
    fs, banco = _banco_con_historia()
    filas = nt.ranking(banco, fs, {}, AHORA)
    top = filas[0]
    assert "OpenAI" in top[1]["titulo"] and top[2] == 1  # la cubre otra fuente
    assert filas[-1][1]["titulo"] in ("Old story", "Cooking tips")
    assert [p for p, *_ in filas] == sorted((p for p, *_ in filas), reverse=True)


def test_buscar_por_prefijo_y_errores():
    _, banco = _banco_con_historia()
    n = next(iter(banco["noticias"].values()))
    assert nt.buscar(banco, n["id"][:6])["id"] == n["id"]
    with pytest.raises(nt.NoticiasError):
        nt.buscar(banco, "zzzz")


def test_borrador_exige_revisar_y_conserva_la_fuente(tmp_path):
    n = nt.parsear_feed(RSS, fuente(), AHORA)[0]
    ruta = tmp_path / "b.yml"
    ruta.write_text(nt.borrador_guion(n), encoding="utf-8")
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))  # es YAML válido aunque haya comillas
    assert datos["fuente"] == {"nombre": "Fuente f1", "url": n["url"], "fecha": "2026-12-22"}
    with pytest.raises(GuionError, match="REVISAR"):
        cargar_guion(ruta)
    # al reescribir lo marcado, carga y la fuente queda en el guion
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("[REVISAR] ", ""), encoding="utf-8")
    g = cargar_guion(ruta)
    assert g.fuente["nombre"] == "Fuente f1" and "Fuente f1" in g.escenas[-1].texto


def test_fuentes_de_ejemplo_son_validas():
    fuentes, ajustes, palabras = nt.cargar_fuentes()
    assert len(fuentes) >= 5 and all(f.url.startswith("https://") for f in fuentes)
    assert ajustes["max_edad_dias"] > 0 and palabras["fuertes"] and palabras["debiles"]


def test_fuente_http_se_rechaza(tmp_path):
    p = tmp_path / "f.yml"
    p.write_text("fuentes:\n  - {id: x, nombre: X, url: 'http://x.com/feed'}\n", encoding="utf-8")
    with pytest.raises(nt.NoticiasError, match="https"):
        nt.cargar_fuentes(p)


@pytest.mark.parametrize("motor", ["animado", "estatico"])
def test_borrador_se_dibuja_con_ambos_motores(tmp_path, monkeypatch, motor):
    n = nt.parsear_feed(RSS, fuente(), AHORA)[0]
    n["fuente"] = "Fuente *rara*"  # el énfasis del motor no debe romperse con texto externo
    monkeypatch.chdir(tmp_path)
    ruta = tmp_path / "b.yml"
    borrador = nt.borrador_guion(n, motor)
    assert ("motor: animado" in borrador) == (motor == "animado")
    ruta.write_text(borrador, encoding="utf-8")
    with pytest.raises(GuionError, match="REVISAR"):  # también si la marca está solo en la tarjeta
        cargar_guion(ruta)
    ruta.write_text(borrador.replace("[REVISAR] ", ""), encoding="utf-8")
    from videoia.crear import crear_video
    crear_video(ruta, previa=True)
    assert len(list((tmp_path / "salidas").glob("*.png"))) >= 4


def test_marca_revisar_solo_en_tarjeta_se_rechaza(tmp_path):
    ruta = tmp_path / "g.yml"
    ruta.write_text('titulo: x\nescenas:\n  - texto: "hola"\n    tarjeta: {tipo: titulo, texto: "[REVISAR] x"}\n', encoding="utf-8")
    with pytest.raises(GuionError, match="REVISAR"):
        cargar_guion(ruta)


PALABRAS = {"fuertes": ["ai", "sql", "openai"], "debiles": ["data", "model", "chip"]}


def _n(titulo, resumen=""):
    return {"titulo": titulo, "resumen": resumen}


def test_filtro_de_tema_exige_palabra_fuerte_o_dos_debiles():
    assert nt.es_relevante(_n("AI is giving people future shock"), PALABRAS)
    assert nt.es_relevante(_n("Learn SQL joins"), PALABRAS)
    assert nt.es_relevante(_n("A new chip", "trained on data"), PALABRAS)  # dos débiles
    # reportaje que solo menciona datos de pasada: una débil no basta
    assert not nt.es_relevante(_n("See the data behind our investigation of deaths at the border"), PALABRAS)
    assert not nt.es_relevante(_n("Federal surveillance video could reveal the truth"), PALABRAS)
    # palabras completas: "said" o "maid" no cuentan como "ai"
    assert not nt.es_relevante(_n("The maid said so", "again and again"), PALABRAS)


def test_actualizar_descarta_lo_guardado_que_ya_no_pasa_el_filtro():
    f = fuente("f1")  # filtrar=True por defecto
    n = nt.parsear_feed(RSS, f, AHORA)[1]  # "Old story": sin palabras de tema
    banco = {"noticias": {n["id"]: {**n, "aciertos": 0}}, "fuentes": {}}
    nt.actualizar([f], banco, {}, PALABRAS, lambda *a: (304, b"", {}), AHORA)
    assert banco["noticias"][n["id"]]["estado"] == "descartada"
    assert nt.ranking(banco, [f], {}, AHORA) == []


def test_fuente_sin_filtro_guarda_todo():
    f = fuente("f1", filtrar=False)
    banco = {"noticias": {}, "fuentes": {}}
    r = nt.actualizar([f], banco, {"max_edad_dias": 1000}, PALABRAS, lambda *a: (200, RSS, {}), AHORA)
    assert r["nuevas"] == 2 and r["filtradas"] == 0


def test_fuente_inactiva_no_se_descarga():
    llamadas = []
    f = fuente("f1", activa=False)
    nt.actualizar([f], {"noticias": {}, "fuentes": {}}, {}, PALABRAS, lambda *a: llamadas.append(a), AHORA)
    assert not llamadas
