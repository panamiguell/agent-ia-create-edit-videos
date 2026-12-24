"""Extractor de noticias de IA y datos desde feeds RSS/Atom de fuentes confiables.

No gasta tokens ni usa librerías externas: solo la biblioteca estándar. Cada noticia conserva
fuente, enlace y fecha. El banco local (`noticias/banco.json`) evita repetidos y recuerda
qué noticias ya se usaron. Ver docs/noticias.md.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import yaml

from .config import RAIZ

FUENTES = RAIZ / "config" / "fuentes.yml"
BANCO = Path("noticias") / "banco.json"
AGENTE = "videoia-noticias/0.1 (lector RSS personal)"
PARAMS_RASTREO = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "ref_src", "igshid"}
TIPOS_FUENTE = {"primaria", "prensa", "educativa"}
PALABRAS_VACIAS = {
    "the", "a", "an", "of", "to", "in", "for", "and", "on", "with", "is", "are", "how", "what",
    "new", "from", "at", "by", "your", "you", "its", "de", "la", "el", "los", "las", "en", "y",
    "para", "con", "un", "una", "que", "por",
}


class NoticiasError(ValueError):
    pass


@dataclass
class Fuente:
    id: str
    nombre: str
    url: str
    tipo: str = "primaria"
    categoria: str = "ia"
    idioma: str = "en"
    peso: float = 1.0
    filtrar: bool = True  # False solo para fuentes 100 % de IA/datos
    activa: bool = True


def cargar_fuentes(ruta: Path | None = None) -> tuple[list[Fuente], dict, dict]:
    """Devuelve (fuentes, ajustes, palabras_clave) validando el YAML."""
    ruta = Path(ruta or FUENTES)
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    fuentes, vistos = [], set()
    for f in datos.get("fuentes") or []:
        try:
            fu = Fuente(**f)
        except TypeError as exc:
            raise NoticiasError(f"{ruta}: fuente mal formada {f!r}: {exc}") from exc
        if urllib.parse.urlsplit(fu.url).scheme != "https":
            raise NoticiasError(f"{ruta}: la fuente {fu.id} debe usar https")
        if fu.tipo not in TIPOS_FUENTE:
            raise NoticiasError(f"{ruta}: {fu.id}: tipo debe ser uno de {sorted(TIPOS_FUENTE)}")
        if fu.id in vistos:
            raise NoticiasError(f"{ruta}: id de fuente repetido: {fu.id}")
        vistos.add(fu.id)
        fuentes.append(fu)
    if not fuentes:
        raise NoticiasError(f"{ruta}: no hay fuentes")
    return fuentes, datos.get("ajustes") or {}, datos.get("palabras_clave") or {}


# ---------- descarga ----------

def descargar(url: str, etag: str | None = None, modificado: str | None = None,
              espera: float = 20, max_bytes: int = 3_000_000) -> tuple[int, bytes, dict]:
    """GET condicional. Devuelve (estado, cuerpo, cabeceras). 304 = sin cambios."""
    cab = {"User-Agent": AGENTE, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.5"}
    if etag:
        cab["If-None-Match"] = etag
    if modificado:
        cab["If-Modified-Since"] = modificado
    req = urllib.request.Request(url, headers=cab)
    try:
        with urllib.request.urlopen(req, timeout=espera) as r:  # noqa: S310 (https validado)
            cuerpo = r.read(max_bytes + 1)
            if len(cuerpo) > max_bytes:
                raise NoticiasError(f"{url}: respuesta mayor que {max_bytes} bytes")
            return r.status, cuerpo, dict(r.headers)
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return 304, b"", dict(exc.headers)
        raise NoticiasError(f"{url}: HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise NoticiasError(f"{url}: {getattr(exc, 'reason', exc)}") from exc


# ---------- lectura de feeds ----------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _texto(el: ET.Element, *nombres: str) -> str:
    for hijo in el:
        if _local(hijo.tag) in nombres and (hijo.text or "").strip():
            return hijo.text.strip()
    return ""


def limpiar_html(texto: str, maximo: int = 500) -> str:
    texto = re.sub(r"(?is)<(script|style).*?</\1>", " ", texto)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", texto))
    texto = re.sub(r"\s+", " ", texto).strip()
    if len(texto) > maximo:
        texto = texto[:maximo].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    return texto


def url_canonica(url: str) -> str:
    """Quita rastreadores y fragmentos para detectar repetidos. Solo http(s)."""
    p = urllib.parse.urlsplit(url.strip())
    if p.scheme not in ("http", "https") or not p.netloc:
        raise NoticiasError(f"enlace no válido: {url!r}")
    consulta = [(k, v) for k, v in urllib.parse.parse_qsl(p.query)
                if not k.lower().startswith("utm_") and k.lower() not in PARAMS_RASTREO]
    ruta = p.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme, p.netloc.lower(), ruta, urllib.parse.urlencode(consulta), ""))


def _fecha(texto: str) -> datetime | None:
    texto = texto.strip()
    if not texto:
        return None
    try:
        d = parsedate_to_datetime(texto)  # RSS (RFC 822)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(texto.replace("Z", "+00:00"))  # Atom (ISO 8601)
        except ValueError:
            return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _enlace(item: ET.Element) -> str:
    for hijo in item:
        if _local(hijo.tag) != "link":
            continue
        if hijo.get("href") and hijo.get("rel", "alternate") == "alternate":  # Atom
            return hijo.get("href", "").strip()
        if (hijo.text or "").strip():  # RSS
            return hijo.text.strip()
    return ""


def parsear_feed(contenido: bytes, fuente: Fuente, ahora: datetime, resumen_max: int = 500) -> list[dict]:
    # Un feed legítimo no necesita DOCTYPE/ENTITY; rechazarlos evita ataques de expansión de entidades.
    if re.search(rb"<!(DOCTYPE|ENTITY)", contenido[:4096] + contenido, re.I):
        raise NoticiasError(f"{fuente.id}: el XML trae DOCTYPE/ENTITY; se rechaza por seguridad")
    try:
        raiz = ET.fromstring(contenido)
    except ET.ParseError as exc:
        raise NoticiasError(f"{fuente.id}: XML inválido ({exc})") from exc
    items = [e for e in raiz.iter() if _local(e.tag) in ("item", "entry")]
    salida = []
    for it in items:
        titulo = limpiar_html(_texto(it, "title"), 300)
        try:
            url = url_canonica(_enlace(it) or _texto(it, "guid", "id"))
        except NoticiasError:
            continue  # sin enlace válido no es citable: se descarta
        if not titulo:
            continue
        fecha = _fecha(_texto(it, "pubdate", "published", "updated", "date"))
        salida.append({
            "id": hashlib.sha1(url.encode()).hexdigest()[:8],
            "titulo": titulo,
            "resumen": limpiar_html(_texto(it, "description", "summary", "encoded", "content"), resumen_max),
            "url": url,
            "fecha": (fecha or ahora).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fecha_aprox": fecha is None,
            "fuente_id": fuente.id,
            "fuente": fuente.nombre,
            "tipo": fuente.tipo,
            "categoria": fuente.categoria,
            "idioma": fuente.idioma,
            "estado": "nueva",
        })
    return salida


# ---------- filtro, banco y puntaje ----------

def _normal(texto: str) -> str:
    return " " + re.sub(r"[^\w]+", " ", texto.lower()).strip() + " "


def _hallados(texto: str, lista: list[str]) -> int:
    base = _normal(texto)
    return sum(1 for p in lista if _normal(p) in base)


def aciertos(noticia: dict, palabras: dict) -> int:
    """Puntos de tema: cada palabra fuerte vale 2 y cada débil 1 (título + resumen)."""
    texto = noticia["titulo"] + " " + noticia["resumen"]
    return 2 * _hallados(texto, palabras.get("fuertes", [])) + _hallados(texto, palabras.get("debiles", []))


def es_relevante(noticia: dict, palabras: dict) -> bool:
    """Es de IA/datos si trae una palabra fuerte, o al menos dos palabras débiles distintas.

    Una sola palabra genérica ("data", "agent") no basta: así no entran reportajes que solo
    mencionan "datos" de pasada.
    """
    texto = noticia["titulo"] + " " + noticia["resumen"]
    return _hallados(texto, palabras.get("fuertes", [])) >= 1 or _hallados(texto, palabras.get("debiles", [])) >= 2


def cargar_banco(ruta: Path | None = None) -> dict:
    ruta = Path(ruta or BANCO)
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    return {"noticias": {}, "fuentes": {}}


def guardar_banco(banco: dict, ruta: Path | None = None) -> None:
    ruta = Path(ruta or BANCO)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(banco, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ruta)  # escritura atómica: un corte no deja el banco a medias


def actualizar(fuentes: list[Fuente], banco: dict, ajustes: dict, palabras: dict,
               descargador=descargar, ahora: datetime | None = None) -> dict:
    """Descarga cada fuente activa y agrega lo nuevo al banco. Un fallo no detiene a las demás."""
    ahora = ahora or datetime.now(timezone.utc)
    limite = ahora - timedelta(days=ajustes.get("max_edad_dias", 7))
    resumen = {"nuevas": 0, "sin_cambios": 0, "errores": {}, "filtradas": 0}
    titulos = {_normal(n["titulo"]) for n in banco["noticias"].values()}
    for fu in (f for f in fuentes if f.activa):
        est = banco["fuentes"].setdefault(fu.id, {})
        try:
            codigo, cuerpo, cab = descargador(
                fu.url, est.get("etag"), est.get("modificado"),
                ajustes.get("tiempo_espera_s", 20), ajustes.get("max_bytes_feed", 3_000_000))
            if codigo == 304:
                resumen["sin_cambios"] += 1
                continue
            cab = {k.lower(): v for k, v in cab.items()}
            nuevas = parsear_feed(cuerpo, fu, ahora, ajustes.get("resumen_max", 500))
        except NoticiasError as exc:
            est["error"] = str(exc)
            resumen["errores"][fu.id] = str(exc)
            continue
        est.update(etag=cab.get("etag"), modificado=cab.get("last-modified"),
                   ultimo_ok=ahora.strftime("%Y-%m-%dT%H:%M:%SZ"), error=None)
        for n in nuevas:
            if n["id"] in banco["noticias"] or _normal(n["titulo"]) in titulos:
                continue
            if datetime.strptime(n["fecha"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) < limite:
                continue
            n["aciertos"] = aciertos(n, palabras)
            if fu.filtrar and not es_relevante(n, palabras):
                resumen["filtradas"] += 1
                continue
            banco["noticias"][n["id"]] = n
            titulos.add(_normal(n["titulo"]))
            resumen["nuevas"] += 1
    # el filtro cambia con el tiempo: lo ya guardado que ya no pasa se descarta (no se borra)
    por_id = {f.id: f for f in fuentes}
    for n in banco["noticias"].values():
        f = por_id.get(n["fuente_id"])
        if f and f.filtrar and n["estado"] == "nueva" and not es_relevante(n, palabras):
            n["estado"] = "descartada"
            resumen["filtradas"] += 1
    # poda: lo viejo y no usado no hace falta guardarlo
    for i in [i for i, n in banco["noticias"].items()
              if n["estado"] == "nueva" and _dt(n) < limite - timedelta(days=30)]:
        del banco["noticias"][i]
    return resumen


def _dt(n: dict) -> datetime:
    return datetime.strptime(n["fecha"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _tokens(titulo: str) -> set[str]:
    return {t for t in _normal(titulo).split() if len(t) > 2 and t not in PALABRAS_VACIAS}


def cobertura(noticias: list[dict]) -> dict[str, int]:
    """Cuántas OTRAS fuentes distintas cubren la misma historia (títulos parecidos)."""
    toks = {n["id"]: _tokens(n["titulo"]) for n in noticias}
    out = {}
    for a in noticias:
        otras = set()
        for b in noticias:
            if a["fuente_id"] == b["fuente_id"]:
                continue
            ta, tb = toks[a["id"]], toks[b["id"]]
            if ta and tb and len(ta & tb) / len(ta | tb) >= 0.4:
                otras.add(b["fuente_id"])
        out[a["id"]] = len(otras)
    return out


def ranking(banco: dict, fuentes: list[Fuente], ajustes: dict, ahora: datetime | None = None,
            categoria: str | None = None, estado: str = "nueva") -> list[tuple[float, dict, int]]:
    """Ordena por: peso de la fuente x frescura x (1 + 0.5 por cada otra fuente que lo cubre) + palabras clave."""
    ahora = ahora or datetime.now(timezone.utc)
    pesos = {f.id: f.peso for f in fuentes}
    vida = ajustes.get("vida_media_horas", 48)
    todas = list(banco["noticias"].values())
    cob = cobertura(todas)
    out = []
    for n in todas:
        if n["estado"] != estado or (categoria and n["categoria"] != categoria):
            continue
        horas = max(0.0, (ahora - _dt(n)).total_seconds() / 3600)
        p = pesos.get(n["fuente_id"], 1.0) * 0.5 ** (horas / vida) * (1 + 0.5 * min(cob[n["id"]], 3))
        p += 0.05 * min(n.get("aciertos", 0), 4)
        out.append((round(p, 3), n, cob[n["id"]]))
    return sorted(out, key=lambda t: t[0], reverse=True)


def buscar(banco: dict, prefijo: str) -> dict:
    prefijo = prefijo.lower().strip()
    hallados = [n for i, n in banco["noticias"].items() if i.startswith(prefijo)]
    if len(hallados) != 1:
        raise NoticiasError(f"id {prefijo!r}: {'no existe' if not hallados else 'es ambiguo'}")
    return hallados[0]


# ---------- salidas: ficha y borrador de guion ----------

def ficha(n: dict) -> str:
    """Texto compacto con todo lo necesario para escribir el guion (para pegarlo a una IA gastando pocos tokens)."""
    return (
        f"Título: {n['titulo']}\nFuente: {n['fuente']} ({n['tipo']}) · {n['fecha'][:10]}\n"
        f"Enlace: {n['url']}\nIdioma original: {n['idioma']}\nResumen: {n['resumen'] or '(sin resumen)'}\n"
    )


def _sin_marcas(texto: str) -> str:
    """Quita `*` y `_` (énfasis del motor animado) de un texto que viene de una fuente externa."""
    return texto.replace("*", "").replace("_", " ")


def borrador_guion(n: dict, motor: str = "animado") -> str:
    """Esqueleto de guion YAML para principiantes. Lo marcado [REVISAR] debe reescribirse antes de crear el video.

    Con `motor="animado"` usa las escenas de docs/escenas.md (títulos con cubos, mito/realidad, lista);
    con `"estatico"`, las tarjetas sencillas.
    """
    q = lambda s: json.dumps(s, ensure_ascii=False)  # JSON es YAML válido y escapa bien las comillas
    if motor not in ("animado", "estatico"):
        raise NoticiasError("motor debe ser animado o estatico")
    animado = motor == "animado"
    dominio = urllib.parse.urlsplit(n["url"]).netloc.removeprefix("www.")
    fecha = n["fecha"][:10]
    aviso = "" if n["idioma"] == "es" else f"# El texto original está en '{n['idioma']}': explícalo en español sencillo.\n"
    tema = "IA" if n["categoria"] == "ia" else "DATOS"
    marcador = "[REVISAR] "
    base = n["resumen"] or n["titulo"]
    cabecera = (
        f"# Borrador generado desde una noticia (id {n['id']}). Reescribe lo marcado [REVISAR] y borra la marca.\n"
        f"# Fuente: {n['fuente']} · {fecha} · {n['url']}\n{aviso}"
        f"titulo: {q(n['titulo'][:90])}\n"
        f"fuente: {{nombre: {q(n['fuente'])}, url: {q(n['url'])}, fecha: {q(fecha)}}}\n"
    )
    cierre = f"Fuente: {n['fuente']}, {fecha}. El enlace está en la descripción. Sígueme para más."
    if animado:
        nombre = _sin_marcas(n["fuente"]).upper()
        escenas = [
            (f"{marcador}Gancho: por qué esto le importa a quien empieza en IA o datos.",
             f"{{tipo: titulo, texto: {q(f'*NOTICIA* DE {tema}')}, cubos: escalera}}"),
            (f"{marcador}Qué pasó, en dos frases simples. Base: {base}",
             f"{{tipo: titulo, texto: {q('QUÉ *PASÓ*')}, cubos: torre}}"),
            (f"{marcador}Qué es exageración y qué es real en esta noticia.",
             f"{{tipo: mito, texto: {q('*¿HYPE O REALIDAD?*')}, mito: {q(marcador + 'Lo que se exagera')}, "
             f"realidad: {q(marcador + 'Lo que sí es verdad')}}}"),
            (f"{marcador}Qué puedes hacer tú con esto, en tres pasos para principiantes.",
             f"{{tipo: lista, texto: {q('QUÉ *HAGO* YO')}, items: "
             f"[{q(marcador + 'Paso 1')}, {q(marcador + 'Paso 2')}, {q(marcador + 'Paso 3')}]}}"),
            (cierre,
             f"{{tipo: titulo, texto: {q('FUENTE: *' + nombre + '*')}, cubos: piramide, "
             f"etiqueta: {q(fecha + ' · ' + dominio)}}}"),
        ]
        cab = "config:\n  motor: animado\n"
    else:
        escenas = [
            (f"{marcador}Gancho: por qué esto le importa a quien empieza en IA o datos.",
             f"{{tipo: titulo, texto: {q(f'NOTICIA DE {tema}')}}}"),
            (f"{marcador}Qué pasó, en dos frases simples. Base: {base}", f"{{tipo: titulo, texto: {q('QUÉ PASÓ')}}}"),
            (f"{marcador}Qué significa para ti: un ejemplo concreto y un consejo para principiantes.",
             f"{{tipo: titulo, texto: {q('QUÉ HAGO YO')}}}"),
            (cierre, f"{{tipo: lista, texto: {q('FUENTE')}, items: [{q(n['fuente'])}, {q(fecha)}, {q(dominio)}]}}"),
        ]
        cab = ""
    cuerpo = "".join(f"  - texto: {q(t)}\n    tarjeta: {tj}\n" for t, tj in escenas)
    return cabecera + cab + "escenas:\n" + cuerpo


def descripcion_publicacion(fuente: dict) -> str:
    return f"Fuente: {fuente['nombre']} · {fuente['fecha']}\n{fuente['url']}\n"


# ---------- línea de comandos ----------

def registrar_cli(sub) -> None:
    n = sub.add_parser("noticias", help="extrae noticias de IA y datos de fuentes confiables (sin tokens)")
    s = n.add_subparsers(dest="accion", required=True)
    s.add_parser("actualizar", help="descarga las fuentes y guarda lo nuevo")
    li = s.add_parser("listar", help="las mejores noticias, ordenadas por puntaje")
    li.add_argument("-n", type=int, default=10)
    li.add_argument("--categoria", choices=["ia", "datos"])
    li.add_argument("--usadas", action="store_true", help="muestra las ya usadas")
    f = s.add_parser("ficha", help="imprime la ficha compacta de una noticia")
    f.add_argument("id")
    g = s.add_parser("guion", help="crea guiones/borradores/<id>.yml desde una noticia")
    g.add_argument("id")
    g.add_argument("--motor", choices=["animado", "estatico"], default="animado",
                   help="animado (por defecto, docs/escenas.md) o estatico (tarjetas fijas)")
    d = s.add_parser("descartar", help="oculta una noticia")
    d.add_argument("id")
    fu = s.add_parser("fuentes", help="lista las fuentes")
    fu.add_argument("--probar", action="store_true", help="revisa que cada feed responda")


def ejecutar(a) -> int:
    fuentes, ajustes, palabras = cargar_fuentes()
    banco = cargar_banco()
    if a.accion == "actualizar":
        r = actualizar(fuentes, banco, ajustes, palabras)
        guardar_banco(banco)
        print(f"{r['nuevas']} noticias nuevas · {r['sin_cambios']} fuentes sin cambios · {r['filtradas']} fuera de tema")
        for fid, err in r["errores"].items():
            print(f"  ! {fid}: {err}")
        return 0 if len(r["errores"]) < len([f for f in fuentes if f.activa]) else 1
    if a.accion == "listar":
        filas = ranking(banco, fuentes, ajustes, categoria=a.categoria, estado="usada" if a.usadas else "nueva")[: a.n]
        if not filas:
            print("No hay noticias. Corre: python -m videoia noticias actualizar")
        for p, n, c in filas:
            extra = f" · +{c} fuentes" if c else ""
            print(f"{n['id']}  {p:5.2f}  [{n['categoria']}] {n['titulo']}\n          {n['fuente']} · {n['fecha'][:10]}{extra}\n          {n['url']}")
        return 0
    if a.accion == "fuentes":
        for fu in fuentes:
            estado = banco["fuentes"].get(fu.id, {})
            marca = "" if fu.activa else " (inactiva)"
            if a.probar and fu.activa:
                try:
                    cod, cuerpo, _ = descargar(fu.url, espera=ajustes.get("tiempo_espera_s", 20))
                    cant = len(parsear_feed(cuerpo, fu, datetime.now(timezone.utc)))
                    marca = f"  OK, {cant} entradas"
                except NoticiasError as exc:
                    marca = f"  ERROR: {exc}"
            elif estado.get("error"):
                marca += f"  último error: {estado['error']}"
            print(f"{fu.id:13} {fu.tipo:9} {fu.categoria:5} {fu.url}{marca}")
        return 0
    noticia = buscar(banco, a.id)
    if a.accion == "ficha":
        print(ficha(noticia))
    elif a.accion == "descartar":
        noticia["estado"] = "descartada"
        guardar_banco(banco)
        print(f"Descartada: {noticia['titulo']}")
    elif a.accion == "guion":
        destino = Path("guiones") / "borradores" / f"{noticia['id']}.yml"
        if destino.exists():
            print(f"{destino} ya existe", file=sys.stderr)
            return 1
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(borrador_guion(noticia, a.motor), encoding="utf-8")
        noticia["estado"] = "usada"
        guardar_banco(banco)
        print(f"Creado {destino}. Reescribe lo marcado [REVISAR] y corre: python -m videoia crear {destino}")
    return 0
