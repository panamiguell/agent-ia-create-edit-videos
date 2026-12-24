"""Iconos de pixeles (cuadritos) dibujados por código: sin imágenes que descargar ni que diseñar por video.

Cada icono es una lista de formas sobre una rejilla de 16x16. Se pintan en orden (la última manda;
el color "." borra). Para agregar uno nuevo: una entrada en FORMAS y, si quieres que salga solo, palabras
en CLAVES.
"""
from __future__ import annotations

import math
import unicodedata
from functools import lru_cache

from PIL import Image, ImageDraw

from . import estilo as E

N = 16


def _estrella(cx, cy, R, r, col):
    pts = []
    for k in range(10):
        rad = R if k % 2 == 0 else r
        a = -math.pi / 2 + k * math.pi / 5
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return ("p", pts, col)


# colores: a banda de la escena, b lila, c cian, r rojo, w blanco, g verde, o durazno, d tinta, . borra
FORMAS: dict[str, list[tuple]] = {
    "robot": [("c", 8, 1.3, 1.2, "r"), ("r", 7.4, 2, 8.6, 4.2, "d"), ("r", 2.5, 4, 13.5, 12, "b"),
              ("r", 1, 6, 2.5, 10, "d"), ("r", 13.5, 6, 15, 10, "d"), ("c", 5.6, 7.3, 1.6, "w"),
              ("c", 10.4, 7.3, 1.6, "w"), ("c", 5.7, 7.4, 0.7, "d"), ("c", 10.5, 7.4, 0.7, "d"),
              ("r", 5, 10, 11, 11.1, "d"), ("r", 4, 12, 12, 15.5, "c")],
    "candado": [("c", 8, 5.5, 4.4, "d"), ("c", 8, 5.5, 2.5, "."), ("r", 3, 7.5, 13, 15, "o"),
                ("c", 8, 10.6, 1.4, "d"), ("r", 7.4, 10.6, 8.6, 13, "d")],
    "lupa": [("l", 10, 10, 14, 14, 2.6, "d"), ("c", 6.5, 6.5, 5.3, "d"), ("c", 6.5, 6.5, 3.8, "c"),
             ("c", 5, 5, 1.0, "w")],
    "escudo": [("p", [(2, 2), (8, 0.8), (14, 2), (14, 8), (8, 15.2), (2, 8)], "b"),
               ("l", 4.8, 7.8, 7, 10.2, 1.9, "w"), ("l", 7, 10.2, 11.4, 5.2, 1.9, "w")],
    "bombilla": [("l", 1.5, 2.5, 2.8, 3.6, 0.9, "a"), ("l", 14.5, 2.5, 13.2, 3.6, 0.9, "a"),
                 ("c", 8, 6.2, 5.2, "o"), ("r", 5.8, 10.5, 10.2, 13, "o"), ("r", 6, 13, 10, 15, "d"),
                 ("c", 6, 4.6, 1.2, "w"), ("l", 6.5, 9, 9.5, 9, 0.9, "d")],
    "nube": [("c", 5.5, 9, 3.5, "w"), ("c", 10.3, 8, 4.3, "w"), ("c", 7.8, 6.3, 3.4, "w"),
             ("r", 3, 9, 13.5, 12.5, "w"), ("r", 3, 11.2, 13.5, 12.5, "c")],
    "grafico": [("r", 1.5, 1, 2.6, 14.6, "d"), ("r", 1.5, 13.5, 15, 14.6, "d"), ("r", 4, 9, 6.5, 13.5, "b"),
                ("r", 7.5, 6, 10, 13.5, "c"), ("r", 11, 2.5, 13.5, 13.5, "a")],
    "engranaje": [*[("l", 8 + 4.6 * math.cos(k * math.pi / 4), 8 + 4.6 * math.sin(k * math.pi / 4),
                     8 + 7 * math.cos(k * math.pi / 4), 8 + 7 * math.sin(k * math.pi / 4), 2.3, "b")
                    for k in range(8)], ("c", 8, 8, 5.6, "b"), ("c", 8, 8, 2.3, ".")],
    "cohete": [("p", [(5, 9), (2.4, 13.2), (5.8, 12)], "r"), ("p", [(11, 9), (13.6, 13.2), (10.2, 12)], "r"),
               ("p", [(6.4, 13), (8, 16), (9.6, 13)], "o"), ("e", 8, 7.5, 3.2, 6, "w"),
               ("p", [(4.8, 4.8), (8, 0.3), (11.2, 4.8)], "r"), ("c", 8, 6.8, 1.5, "c")],
    "alerta": [("p", [(8, 1), (15, 14), (1, 14)], "o"), ("r", 7.2, 5.2, 8.8, 10, "d"), ("r", 7.2, 11, 8.8, 12.6, "d")],
    "base_datos": [*[s for y in (11, 7, 3) for s in (("r", 2.5, y, 13.5, y + 2.5, "b"), ("e", 8, y + 2.5, 5.5, 2, "b"),
                                                       ("e", 8, y, 5.5, 2, "w"))]],
    "chat": [("r", 1.5, 2, 14.5, 11.5, "a"), ("p", [(4, 11), (4, 15.2), (8.5, 11)], "a"), ("c", 5, 6.8, 1, "d"),
             ("c", 8, 6.8, 1, "d"), ("c", 11, 6.8, 1, "d")],
    "ojo": [("e", 8, 8, 7.2, 4.6, "w"), ("c", 8, 8, 3.3, "b"), ("c", 8, 8, 1.6, "d"), ("c", 9.3, 6.7, 0.8, "w")],
    "estrella": [_estrella(8, 8.5, 7.4, 3.2, "o")],
    "corazon": [("c", 5, 5.5, 3.6, "r"), ("c", 11, 5.5, 3.6, "r"), ("p", [(1.6, 7), (14.4, 7), (8, 14.6)], "r"),
                ("c", 4.2, 4.4, 1, "w")],
    "reloj": [("c", 8, 8, 7.2, "d"), ("c", 8, 8, 5.9, "w"), ("l", 8, 8, 8, 4, 1.2, "d"), ("l", 8, 8, 11, 9.6, 1.2, "d"),
              ("c", 8, 8, 1, "r")],
    "rayo": [("p", [(9, 0.5), (3, 9), (7, 9), (5.5, 15.5), (13, 6), (8.8, 6), (11, 0.5)], "o")],
    "documento": [("r", 3, 1, 13, 15, "w"), ("r", 5, 3.6, 11, 4.8, "d"), ("r", 5, 6.6, 11, 7.8, "d"),
                  ("r", 5, 9.6, 11, 10.8, "d"), ("r", 5, 12.2, 8.5, 13.2, "c")],
}

# palabras (sin tildes, mayúsculas) que eligen un icono solas; el primero que coincida gana
CLAVES: list[tuple[str, tuple[str, ...]]] = [
    ("candado", ("SEGURIDAD", "SEGURO", "PRIVAC", "HACK", "ATAQUE", "CONTRASEN", "PERMISO", "ACCESO")),
    ("alerta", ("ALERTA", "RIESGO", "INCIDENTE", "ERROR", "PELIGRO", "FALLA", "CUIDADO")),
    ("escudo", ("PROTEG", "DEFENS", "RESTRICC", "CONTROL")),
    ("base_datos", ("BASE DE DATOS", "SQL", "TABLA", "DATASET", "ALMACEN")),
    ("grafico", ("GRAFICO", "ESTADIST", "CRECE", "CRECIMIENTO", "METRICA", "MEDIR", "PORCENTAJE")),
    ("bombilla", ("IDEA", "APRENDE", "CONSEJO", "TRUCO", "INNOVA")),
    ("lupa", ("BUSCA", "ANALIZ", "REVISA", "INVESTIG", "FUENTE")),
    ("cohete", ("LANZA", "ARRANCA", "EMPIEZA", "NUEVO", "ESTRENA")),
    ("engranaje", ("PRUEBA", "CONFIGUR", "HERRAMIENTA", "AJUSTE", "AUTOMAT", "PROCESO")),
    ("chat", ("CHAT", "MENSAJE", "POESIA", "PREGUNTA", "HABLA", "CONVERS")),
    ("corazon", ("BODA", "MATRIMONIO", "AMOR", "FAVORIT")),
    ("reloj", ("TIEMPO", "AHORA", "HOY", "MINUTO", "RAPIDO")),
    ("rayo", ("ENERGIA", "VELOCIDAD", "POTENCIA")),
    ("estrella", ("MEJOR", "TOP", "DESTACA", "PREMIO")),
    ("ojo", ("MIRA", "OBSERV", "VIGILA")),
    ("nube", ("NUBE", "SERVIDOR", "ONLINE", "INTERNET", "RED")),
    ("documento", ("NOTICIA", "REPORTE", "ARTICULO", "INFORME", "DOCUMENTO")),
    ("robot", ("IA", "MODELO", "AGENTE", "INTELIGENCIA", "ROBOT", "OPENAI", "CHATGPT")),
]
GENERICOS = ("robot", "grafico", "bombilla", "lupa", "engranaje", "base_datos", "cohete", "nube", "estrella", "ojo")


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.upper()) if unicodedata.category(c) != "Mn")


def elegir_icono(texto: str) -> str | None:
    """Icono que mejor combina con el texto (por palabras), o None."""
    t = " " + _norm(texto.replace("*", "").replace("_", " ")) + " "
    for nombre, claves in CLAVES:
        for c in claves:
            # las claves cortas (IA, RED, TOP) deben ser palabras completas; el resto vale como raíz
            if (f" {c} " in t) if len(c) <= 3 else (c in t):
                return nombre
    return None


def celdas(nombre: str) -> dict[tuple[int, int], str]:
    out: dict[tuple[int, int], str] = {}
    formas = FORMAS[nombre]
    for j in range(N):
        for i in range(N):
            x, y, col = i + 0.5, j + 0.5, None
            for f in formas:
                op = f[0]
                if op == "r":
                    dentro = f[1] <= x <= f[3] and f[2] <= y <= f[4]
                elif op == "c":
                    dentro = (x - f[1]) ** 2 + (y - f[2]) ** 2 <= f[3] ** 2
                elif op == "e":
                    dentro = ((x - f[1]) / f[3]) ** 2 + ((y - f[2]) / f[4]) ** 2 <= 1
                elif op == "p":
                    dentro = _en_poligono(x, y, f[1])
                else:  # "l": segmento grueso
                    dentro = _dist_segmento(x, y, f[1], f[2], f[3], f[4]) <= f[5] / 2
                if dentro:
                    col = f[-1]
            if col and col != ".":
                out[(i, j)] = col
    return out


def _en_poligono(x, y, pts) -> bool:
    dentro, n = False, len(pts)
    for k in range(n):
        x1, y1 = pts[k]
        x2, y2 = pts[(k + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dentro = not dentro
    return dentro


def _dist_segmento(px, py, x1, y1, x2, y2) -> float:
    dx, dy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


class IconoPixel:
    """Icono armado con cuadritos que aparecen en ola (rebote) y luego flota."""

    MARGEN = 10

    def __init__(self, nombre: str, lado: int, pal: dict, banda: tuple):
        self.c = lado
        colores = {"a": banda, "b": pal["lila"], "c": pal["cian"], "r": pal["etiqueta"], "w": pal["blanco"],
                   "g": pal["ok"], "o": pal["bandas"][3], "d": pal["tinta"]}
        self.tinta = pal["tinta"]
        self.celdas = [(i, j, colores[c]) for (i, j), c in sorted(celdas(nombre).items(), key=lambda kv: kv[0][0] + kv[0][1])]
        self.lado = lado * N + 2 * self.MARGEN
        self.estatico = self._dibujar_todo()

    def _rect(self, d, i, j, col, esc=1.0, borde=0):
        c, m = self.c, self.MARGEN
        cx, cy = m + (i + 0.5) * c, m + (j + 0.5) * c
        h = c * esc / 2 + borde
        d.rectangle((cx - h, cy - h, cx + h, cy + h), fill=col)

    def _dibujar_todo(self) -> Image.Image:
        im = Image.new("RGBA", (self.lado, self.lado), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, j, col in self.celdas:
            self._rect(d, i, j, self.tinta, borde=max(3, self.c // 7))
        for i, j, col in self.celdas:
            self._rect(d, i, j, col)
        return im

    def dibujar(self, img: Image.Image, t: float, cx: float, ytop: float) -> None:
        x0, y0 = cx - self.lado / 2, ytop + E.oscila(t, 2.6, 7)
        if t > 1.3:
            E.pegar(img, self.estatico, x0, y0)
            return
        d = ImageDraw.Draw(img)
        vistos = []
        for k, (i, j, col) in enumerate(self.celdas):
            p = E.rebote(E.prog(t, 0.05 + 0.016 * (i + j) + 0.004 * (k % 5), 0.3))
            if p > 0.02:
                vistos.append((i, j, col, p))
        sh = d.rectangle
        for i, j, col, p in vistos:
            self._pintar(sh, x0, y0, i, j, self.tinta, p, max(3, self.c // 7))
        for i, j, col, p in vistos:
            self._pintar(sh, x0, y0, i, j, col, p, 0)

    def _pintar(self, rect, x0, y0, i, j, col, p, borde):
        c, m = self.c, self.MARGEN
        cx, cy = x0 + m + (i + 0.5) * c, y0 + m + (j + 0.5) * c
        h = max(1.0, c * min(p, 1.25) / 2 + borde * min(1.0, p))
        rect((cx - h, cy - h, cx + h, cy + h), fill=col)
