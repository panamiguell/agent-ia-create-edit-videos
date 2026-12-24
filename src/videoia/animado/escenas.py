"""Biblioteca de escenas animadas. Cada escena es una clase pequeña: `preparar()` dibuja sprites
una vez y `dibujar(img, t)` los pega según el tiempo `t` (segundos desde que empieza la escena).

Para agregar una escena nueva: crea la clase, regístrala en REGISTRO y documéntala en
docs/escenas.md. Los guiones YAML la usan con `tarjeta: {tipo: <nombre>, ...}`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import zlib

from PIL import Image, ImageDraw

from . import estilo as E
from . import iconos

W, H = 1080, 1920
MARGEN = 64
Y_CONTENIDO = 890   # donde empieza la zona de objetos (debajo de la banda y la etiqueta)
Y_FIN = 1360        # la zona de subtítulos empieza justo después


@dataclass
class Ctx:
    pal: dict
    banda: tuple
    indice: int
    dur: float
    cfg: dict
    base_dir: Path
    titulo_video: str = ""
    rng: int = 0
    extra: dict = field(default_factory=dict)


class Escena:
    """Base: título en la banda de color (`titulo`/`texto` según el tipo) + etiqueta opcional."""
    titulo_clave = "texto"
    retraso = 0.12  # las animaciones arrancan un poco después del corte

    def __init__(self, datos: dict, ctx: Ctx):
        self.d, self.c, self.pal = datos, ctx, ctx.pal
        texto = datos.get(self.titulo_clave) if self.titulo_clave else None
        self.lineas = (E.lineas_marcadas(str(texto), self.pal, W - 2 * MARGEN, 190, 80, 4, alto_max=470)
                       if texto else None)
        et = datos.get("etiqueta")
        self.etiqueta = self._sprite_etiqueta(str(et), self.pal["etiqueta"]) if et else None
        self.preparar()

    # -- a sobrescribir
    def preparar(self) -> None: ...
    def dibujar(self, img: Image.Image, t: float) -> None: ...

    # -- comunes
    def _sprite_etiqueta(self, texto: str, color: tuple) -> Image.Image:
        txt = E.texto_sprite(texto.upper(), "texto", 44, self.pal["blanco"])
        base = E.caja(txt.width + 48, 74, color, self.pal["tinta"], 5, 12, 7)
        im = base.copy()
        im.paste(txt, (24, (74 - txt.height) // 2 + 2), txt)
        return im

    def pintar(self, img: Image.Image, t: float) -> None:
        t = t - self.retraso
        if self.lineas:
            for i, spr in enumerate(self.lineas.sprites):
                p = E.salida(E.prog(t, 0.04 + 0.12 * i, 0.38))
                rec = E.revelar(spr, p)
                if rec is not None:
                    img.paste(rec, (MARGEN - int((1 - p) * 50), 200 + i * self.lineas.paso), rec)
        if self.etiqueta:
            p = E.salida(E.prog(t, 0.25, 0.3))
            E.pegar(img, self.etiqueta, MARGEN - (1 - p) * (self.etiqueta.width + MARGEN), 806)
        self.dibujar(img, t)

    def tarjeta(self, ancho: int, alto: int, relleno: tuple | None = None, radio: int = 28) -> Image.Image:
        return E.caja(ancho, alto, relleno or self.pal["blanco"], self.pal["tinta"], 6, radio, 10)


# ====================================================================== decoración
class Deco:
    """Objeto decorativo bajo el título: cubos isométricos o un icono de pixeles (docs/escenas.md#decoracion)."""

    def __init__(self, tipo: str, nombre: str, ctx: "Ctx", ancho_max: int = 760, alto_max: int = 450):
        self.tipo, self.nombre = tipo, nombre
        pal = ctx.pal
        if tipo == "icono":
            self.icono = iconos.IconoPixel(nombre, max(8, min(ancho_max, alto_max - 20) // iconos.N), pal, ctx.banda)
            return
        self.colores = [pal["lila"], pal["cian"], ctx.banda, pal["etiqueta"]]
        self.tinta = pal["tinta"]
        lado = 150
        celdas = E.disposicion_cubos(nombre, lado)
        xs, ys = [c[0] for c in celdas], [c[1] for c in celdas]
        k = min(1.0, ancho_max / ((max(xs) - min(xs)) + 1.732 * lado), alto_max / ((max(ys) - min(ys)) + 2 * lado))
        self.lado = int(lado * k)
        self.celdas = E.disposicion_cubos(nombre, self.lado)
        xs, ys = [c[0] for c in self.celdas], [c[1] for c in self.celdas]
        self.dx = -(min(xs) + max(xs) + int(1.732 * self.lado)) // 2
        self.dy = -min(ys)

    def dibujar(self, img, t: float, cx: float, ytop: float) -> None:
        if self.tipo == "icono":
            self.icono.dibujar(img, t, cx, ytop)
            return
        oy = ytop + 20 + self.dy + E.oscila(t, 2.6, 7)
        for x, y, kk, n in self.celdas:
            p = E.rebote(E.prog(t, 0.2 + 0.1 * n, 0.4))
            spr = E.cubo(self.lado, self.colores[min(kk, 3)], self.tinta)
            E.pegar(img, spr, cx + self.dx + x - 8, oy + y - 8 - (1 - p) * 380, E.lim(p * 2))


def resolver_deco(datos: dict, ctx: "Ctx", texto: str) -> tuple[str, str] | None:
    """Decoración de una escena: la que pidas (`deco:`), o una automática que combina con el texto.

    Automática = icono si el texto lo sugiere (seguridad -> candado...), si no una figura de cubos o un icono
    elegidos por el título del video, sin repetir dentro del mismo video.
    """
    sel = str(datos.get("deco") or datos.get("cubos") or "auto").lower()
    if sel in ("ninguno", "ninguna"):
        return None
    usados: set = ctx.extra.setdefault("usados", set())
    if sel in iconos.FORMAS:
        elegido = ("icono", sel)
    elif sel in E.PRESETS_CUBOS:
        elegido = ("cubos", sel)
    else:
        ic = iconos.elegir_icono(texto)
        elegido = ("icono", ic) if ic and ("icono", ic) not in usados else None
        if elegido is None:
            opciones = [("cubos", n) for n in E.PRESETS_CUBOS] + [("icono", n) for n in iconos.GENERICOS]
            libres = [o for o in opciones if o not in usados] or opciones
            elegido = libres[zlib.crc32(f"{ctx.rng}|{ctx.indice}|{texto}".encode()) % len(libres)]
    usados.add(elegido)
    return elegido


# ====================================================================== titulo
class Titulo(Escena):
    """Gancho / cierre: título enorme en la banda y, debajo, un icono de pixeles o cubos que se arman."""

    def preparar(self) -> None:
        r = resolver_deco(self.d, self.c, str(self.d.get("texto", "")))
        self.deco = Deco(*r, self.c) if r else None

    def dibujar(self, img, t):
        if self.deco:
            self.deco.dibujar(img, t, W // 2, Y_CONTENIDO)


# ====================================================================== stat
class Stat(Escena):
    """Un número grande que cuenta hacia arriba. Si termina en % dibuja además una barra de medida."""
    titulo_clave = None

    def preparar(self) -> None:
        valor = str(self.d.get("valor", ""))
        m = re.fullmatch(r"(\D*?)(\d[\d.,]*)(\D*)", valor.strip())
        self.num = None
        if m:
            self.pre, crudo, self.suf = m.groups()
            self.decimales = len(re.split(r"[.,]", crudo)[1]) if re.search(r"[.,]\d{1,2}$", crudo) else 0
            self.num = float(crudo.replace(",", ".")) if self.decimales else float(re.sub(r"[.,]", "", crudo))
        self.valor = valor
        self.fnum = E.fuente("titulo", self._tam(valor))
        self.lbl = E.lineas_marcadas(self.d.get("texto", ""), self.pal, 880, 84, 54, 3, clase="texto", mayus=False)
        self.lbl_alto = self.lbl.alto + 70

    @staticmethod
    def _tam(valor: str) -> int:
        n = max(1, len(valor))
        return int(min(520, 950 / (0.46 * n)))

    def texto_valor(self, t) -> str:
        if self.num is None:
            return self.valor
        v = self.num * E.salida(E.prog(t, 0.1, 0.9))
        s = f"{v:.{self.decimales}f}" if self.decimales else f"{int(round(v)):,}".replace(",", ".")
        return f"{self.pre}{s}{self.suf}"

    def dibujar(self, img, t):
        d = ImageDraw.Draw(img)
        txt = self.texto_valor(t)
        p = E.rebote(E.prog(t, 0.0, 0.35))
        cy = 470 - int((1 - E.lim(p)) * 60)
        d.text((W // 2 + 6, cy + 6), self.valor if self.num is None else txt, font=self.fnum,
               fill=self.pal["blanco"], anchor="mm")
        d.text((W // 2, cy), txt, font=self.fnum, fill=self.pal["tinta"], anchor="mm")
        pc = E.salida(E.prog(t, 0.45, 0.35))
        y = Y_CONTENIDO + 10 + int((1 - pc) * 80)
        card = self.tarjeta(940, self.lbl_alto)
        E.pegar(img, card, 70, y, pc)
        for i, s in enumerate(self.lbl.sprites):
            E.pegar(img, s, W // 2 - s.width // 2, y + 36 + i * self.lbl.paso, pc)
        if self.num is not None and self.suf.strip() == "%":
            yb = y + self.lbl_alto + 50
            E.pegar(img, E.caja(940, 60, self.pal["blanco"], self.pal["tinta"], 6, 30, 8), 70, yb, pc)
            ancho = int(900 * min(1.0, self.num / 100) * E.salida(E.prog(t, 0.6, 0.8)))
            if ancho > 24:
                d.rounded_rectangle((85, yb + 11, 85 + ancho, yb + 43), 16, fill=self.c.banda, outline=self.pal["tinta"], width=4)


# ====================================================================== lista
class Lista(Escena):
    """Tarjetas que entran una a una. `marcas: [si, no, ...]` cambia el número por ✓ o ✗."""

    def preparar(self) -> None:
        self.items = [str(x) for x in self.d.get("items", [])]
        self.marcas = [str(m).lower() for m in self.d.get("marcas", [])]
        n = max(1, len(self.items))
        self.h = int(min(150, (Y_FIN - Y_CONTENIDO - 26 * (n - 1)) / n))
        tam = min(62, int(self.h * 0.5))
        self.cards, self.textos = [], []
        for it in self.items:
            f = E.fuente("texto", tam)
            lineas = E.envolver(it, f, 700)[:2]
            self.textos.append([E.texto_sprite(ln, "texto", tam, self.pal["tinta"]) for ln in lineas])
            self.cards.append(self.tarjeta(960, self.h, radio=24))

    def _insignia(self, i: int) -> Image.Image:
        d = self.h - 40
        marca = self.marcas[i] if i < len(self.marcas) else ""
        col = self.pal["ok"] if marca in ("si", "sí", "ok") else self.pal["etiqueta"] if marca in ("no", "x") else self.c.banda
        im = E.caja(d, d, col, self.pal["tinta"], 5, d // 2, 0).copy()
        dr = ImageDraw.Draw(im)
        cx = cy = d // 2
        if marca in ("si", "sí", "ok"):
            dr.line([(cx - d * .22, cy), (cx - d * .05, cy + d * .18), (cx + d * .25, cy - d * .18)],
                    fill=self.pal["blanco"], width=max(6, d // 9), joint="curve")
        elif marca in ("no", "x"):
            r = d * .2
            dr.line([(cx - r, cy - r), (cx + r, cy + r)], fill=self.pal["blanco"], width=max(6, d // 9))
            dr.line([(cx - r, cy + r), (cx + r, cy - r)], fill=self.pal["blanco"], width=max(6, d // 9))
        else:
            n = E.texto_sprite(str(i + 1), "titulo", int(d * 0.62), self.pal["tinta"])
            im.paste(n, ((d - n.width) // 2, (d - n.height) // 2 + 2), n)
        return im

    def dibujar(self, img, t):
        n = max(1, len(self.items))
        paso = max(0.2, min(0.7, (self.c.dur - 1.0) / n))
        for i, card in enumerate(self.cards):
            p = E.salida(E.prog(t, 0.3 + paso * i, 0.35))
            y = Y_CONTENIDO + i * (self.h + 26)
            x = 60 + (1 - p) * 700
            E.pegar(img, card, x, y, E.lim(p * 1.5))
            E.pegar(img, self._insignia_cache(i), x + 24, y + 20, E.lim(p * 1.5))
            for k, spr in enumerate(self.textos[i]):
                yy = y + self.h // 2 - (len(self.textos[i]) * self.h * 0.26) + k * self.h * 0.52
                E.pegar(img, spr, x + self.h + 26, yy + 4, E.lim(p * 1.5))

    def _insignia_cache(self, i):
        if not hasattr(self, "_ins"):
            self._ins = {}
        if i not in self._ins:
            self._ins[i] = self._insignia(i)
        return self._ins[i]


# ====================================================================== chat
class Chat(Escena):
    """Cuadro de chat donde un mensaje se escribe solo; `resaltar` marca frases con color."""

    def preparar(self) -> None:
        self.msg = str(self.d.get("mensaje", ""))
        self.f = E.fuente("texto", 54)
        self.lineas = E.lineas_marcadas(self.d.get("texto", ""), self.pal, W - 2 * MARGEN, 190, 80, 4, alto_max=470) \
            if self.d.get("texto") else None
        self.lin = []  # (indice_inicio, texto)
        pos = 0
        for ln in E.envolver(self.msg, self.f, 840):
            ini = self.msg.index(ln, pos)
            self.lin.append((ini, ln))
            pos = ini + len(ln)
        self.alto = int(min(Y_FIN - Y_CONTENIDO, max(360, 70 * len(self.lin) + 210)))
        self.card = self.tarjeta(960, self.alto)
        self.rangos = []
        for fr in self.d.get("resaltar", []):
            i = self.msg.find(str(fr))
            if i >= 0:
                self.rangos.append((i, i + len(str(fr))))
        modelo = str(self.d.get("modelo", "IA"))
        self.modelo = E.texto_sprite(modelo, "suave", 34, (110, 110, 140))
        self.mas = E.texto_sprite("+", "texto", 70, self.pal["tinta"])

    def dibujar(self, img, t):
        pc = E.salida(E.prog(t, 0.1, 0.3))
        y0 = Y_CONTENIDO + int((1 - pc) * 60)
        E.pegar(img, self.card, 60, y0, pc)
        d = ImageDraw.Draw(img)
        yb = y0 + self.alto - 70
        E.pegar(img, self.mas, 100, yb - 38, pc)
        E.pegar(img, self.modelo, 840 - self.modelo.width, yb - 14, pc)
        d.ellipse((880, yb - 34, 946, yb + 32), fill=self.c.banda, outline=self.pal["tinta"], width=5)
        d.polygon([(913, yb - 18), (897, yb + 4), (908, yb + 4), (908, yb + 18), (918, yb + 18), (918, yb + 4), (929, yb + 4)],
                  fill=self.pal["tinta"])
        total = len(self.msg)
        escrito = int(total * E.lineal((t - 0.5) / max(0.6, self.c.dur * 0.7 - 0.5)))
        for k, (ini, ln) in enumerate(self.lin):
            y = y0 + 52 + k * 70
            hasta = max(0, min(len(ln), escrito - ini))
            for a, b in self.rangos:
                a2, b2 = max(a, ini) - ini, min(b, ini + hasta) - ini
                if b2 > a2:
                    x1, x2 = 100 + self.f.getlength(ln[:a2]), 100 + self.f.getlength(ln[:b2])
                    d.rectangle((x1 - 4, y + 4, x2 + 4, y + 64), fill=self.c.banda)
            d.text((100, y), ln[:hasta], font=self.f, fill=self.pal["tinta"])
        if escrito < total or int(t * 2.2) % 2 == 0:  # el cursor parpadea al terminar
            k = next((n for n, (ini, ln) in enumerate(self.lin) if escrito <= ini + len(ln)), len(self.lin) - 1)
            ini, ln = self.lin[k] if self.lin else (0, "")
            cx = 100 + self.f.getlength(ln[:max(0, min(len(ln), escrito - ini))]) + 4
            d.rectangle((cx, y0 + 52 + k * 70 + 6, cx + 5, y0 + 52 + k * 70 + 62), fill=self.pal["tinta"])


# ====================================================================== codigo
_PALABRAS_CLAVE = set(
    ("select from where group by order join left right inner on as count sum avg min max and or not limit having "
     "desc asc insert into values update delete create table distinct case when then else end "
     "import def return for in if elif print lambda class with true false none").split())
_TOKEN = re.compile(r"(--.*|#.*)|('[^']*'|\"[^\"]*\")|(\b\d+(?:\.\d+)?\b)|([A-Za-zÁ-ú_][\w]*)|(\s+)|(.)")


def colorear_linea(linea: str, pal: dict) -> list[tuple[str, tuple]]:
    out = []
    for m in _TOKEN.finditer(linea):
        com, cad, num, pal_, esp, otro = m.groups()
        txt = m.group(0)
        if com:
            col = (110, 122, 150)
        elif cad:
            col = (163, 230, 53)
        elif num:
            col = (251, 191, 36)
        elif pal_ and pal_.lower() in _PALABRAS_CLAVE:
            col = (244, 114, 182)
        else:
            col = (229, 231, 235)
        out.append((txt, col))
    return out


class Codigo(Escena):
    """Ventana de código que se escribe sola, con colores de sintaxis para SQL y Python."""
    titulo_clave = "titulo"

    def preparar(self) -> None:
        self.src = str(self.d.get("texto", "")).rstrip().splitlines()
        tam = 60
        while tam > 26 and max((E.fuente("mono", tam).getlength(ln) for ln in self.src), default=0) > 830:
            tam -= 2
        self.f = E.fuente("mono", tam)
        self.lh = int(tam * 1.4)
        self.alto = int(min(Y_FIN - Y_CONTENIDO, len(self.src) * self.lh + 130))
        self.card = E.caja(960, self.alto, (16, 20, 38), self.pal["tinta"], 6, 28, 10)
        self.tokens = [colorear_linea(ln, self.pal) for ln in self.src]
        self.total = sum(len(ln) for ln in self.src)

    def dibujar(self, img, t):
        pc = E.salida(E.prog(t, 0.1, 0.3))
        y0 = Y_CONTENIDO + int((1 - pc) * 60)
        E.pegar(img, self.card, 60, y0, pc)
        d = ImageDraw.Draw(img)
        for k, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((96 + k * 46, y0 + 30, 122 + k * 46, y0 + 56), fill=col)
        escrito = int(self.total * E.lineal((t - 0.5) / max(0.6, self.c.dur * 0.7 - 0.5)))
        restante, ult = escrito, (0, 0)
        for k, toks in enumerate(self.tokens):
            x, y = 100, y0 + 90 + k * self.lh
            for txt, col in toks:
                if restante <= 0:
                    break
                parte = txt[:restante]
                d.text((x, y), parte, font=self.f, fill=col)
                x += self.f.getlength(parte)
                restante -= len(parte)
            ult = (x, y)
            if restante <= 0:
                break
        if int(t * 2.2) % 2 == 0 or escrito < self.total:
            d.rectangle((ult[0] + 3, ult[1] + 4, ult[0] + 18, ult[1] + int(self.lh * 0.8)), fill=self.c.banda)


# ====================================================================== barras
class Barras(Escena):
    """Gráfico de barras horizontal que crece. `datos: {Python: 80, Excel: 55}`; la mayor se resalta."""
    titulo_clave = "titulo"

    def preparar(self) -> None:
        datos = self.d.get("datos", {})
        self.pares = list(datos.items()) if isinstance(datos, dict) else [tuple(x) for x in datos]
        self.unidad = str(self.d.get("unidad", ""))
        self.vmax = max((float(v) for _, v in self.pares), default=1.0) or 1.0

    def dibujar(self, img, t):
        d = ImageDraw.Draw(img)
        n = max(1, len(self.pares))
        fila = min(170, (Y_FIN - Y_CONTENIDO) / n)
        ft = E.fuente("texto", int(min(50, fila * 0.32)))
        fv = E.fuente("titulo", int(min(64, fila * 0.42)))
        for i, (nombre, v) in enumerate(self.pares):
            v = float(v)
            p = E.salida(E.prog(t, 0.2 + 0.18 * i, 0.7))
            y = Y_CONTENIDO + i * fila
            d.text((MARGEN, y), str(nombre), font=ft, fill=self.pal["tinta"])
            ybar = y + fila * 0.34
            alto = fila * 0.5
            ancho_max = 780
            ancho = max(0, int(ancho_max * v / self.vmax * p))
            col = self.c.banda if v == self.vmax else self.pal["lila"]
            d.rounded_rectangle((MARGEN + 8, ybar + 8, MARGEN + 8 + max(ancho, 12), ybar + alto + 8), 14, fill=self.pal["tinta"])
            d.rounded_rectangle((MARGEN, ybar, MARGEN + max(ancho, 12), ybar + alto), 14, fill=col,
                                outline=self.pal["tinta"], width=5)
            val = f"{v * p:.0f}" if float(v).is_integer() else f"{v * p:.1f}"
            d.text((MARGEN + max(ancho, 12) + 26, ybar + alto / 2), f"{val}{self.unidad}", font=fv,
                   fill=self.pal["tinta"], anchor="lm")


# ====================================================================== mito
class Mito(Escena):
    """Mito contra realidad: dos tarjetas, la segunda entra a mitad de la escena."""

    def preparar(self) -> None:
        self.bloques = []
        for clave, etiqueta, col in (("mito", "MITO", self.pal["etiqueta"]), ("realidad", "REALIDAD", self.pal["ok"])):
            txt = str(self.d.get(clave, ""))
            lin = E.lineas_marcadas(txt, self.pal, 800, 58, 38, 3, clase="texto", mayus=False)
            self.bloques.append((self.tarjeta(960, 190), self._sprite_etiqueta(etiqueta, col), lin))

    def dibujar(self, img, t):
        inicio = [0.15, max(0.9, self.c.dur * 0.42)]
        for i, (card, tag, lin) in enumerate(self.bloques):
            p = E.salida(E.prog(t, inicio[i], 0.35))
            y = Y_CONTENIDO + 45 + i * 230 + (1 - p) * 120
            E.pegar(img, card, 60, y, p)
            for k, s in enumerate(lin.sprites):
                E.pegar(img, s, 100, y + 105 - lin.alto // 2 + k * lin.paso, p)
            E.pegar(img, tag, 80, y - 38, p)


# ====================================================================== imagen
class Imagen(Escena):
    """Captura o gráfico tuyo en un marco, con un acercamiento lento."""

    def preparar(self) -> None:
        ruta = Path(self.d["ruta"])
        if not ruta.is_absolute():
            ruta = self.c.base_dir / ruta
        foto = Image.open(ruta).convert("RGB")
        self.w, self.h = 920, 480
        esc = max(self.w / foto.width, self.h / foto.height) * 1.12
        self.foto = foto.resize((int(foto.width * esc), int(foto.height * esc)), Image.LANCZOS)
        m = Image.new("L", (self.w * 2, self.h * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, self.w * 2 - 1, self.h * 2 - 1), 56, fill=255)
        self.mask = m.resize((self.w, self.h), Image.LANCZOS)
        self.marco = E.caja(self.w + 24, self.h + 24, self.pal["blanco"], self.pal["tinta"], 6, 34, 10)

    def dibujar(self, img, t):
        pc = E.salida(E.prog(t, 0.1, 0.35))
        z = 1 - 0.1 * E.lineal(t / max(1.0, self.c.dur))  # ventana de recorte que se achica: zoom lento
        rw = min(self.foto.width, int(self.foto.width * z))
        rh = min(self.foto.height, int(rw * self.h / self.w))
        x0, y0 = (self.foto.width - rw) // 2, (self.foto.height - rh) // 2
        rec = self.foto.crop((x0, y0, x0 + rw, y0 + rh)).resize((self.w, self.h), Image.BILINEAR)
        y = Y_CONTENIDO + 20 + int((1 - pc) * 80)
        E.pegar(img, self.marco, 70, y, pc)
        if pc > 0.98:
            img.paste(rec, (82, y + 12), self.mask)
        elif pc > 0.05:
            img.paste(Image.blend(img.crop((82, y + 12, 82 + self.w, y + 12 + self.h)), rec, pc), (82, y + 12), self.mask)


# ====================================================================== vacia
class Vacia(Escena):
    """Escena sin tarjeta: solo la banda y un objeto que flota (para que no quede el cuadro vacío)."""
    titulo_clave = None

    def preparar(self) -> None:
        r = resolver_deco(self.d, self.c, str(self.c.titulo_video) + str(self.c.indice))
        self.deco = Deco(*r, self.c, 700, 400) if r else None

    def dibujar(self, img, t):
        if self.deco:
            self.deco.dibujar(img, t, W // 2, 330)


# ====================================================================== flujo
class Flujo(Escena):
    """Diagrama de pasos con flechas: `pasos: [Datos, Limpieza, Modelo]` (hasta 5). Cada paso entra y la flecha crece."""

    def preparar(self) -> None:
        self.pasos = [str(x) for x in self.d.get("pasos", [])][:5]
        n = max(1, len(self.pasos))
        self.gap = 46 if n <= 4 else 30
        self.h = int(min(132, (Y_FIN - Y_CONTENIDO - self.gap * (n - 1)) / n))
        cols = [self.pal["lila"], self.pal["cian"], self.c.banda, self.pal["bandas"][3], self.pal["lila"]]
        self.nodos = []
        for i, p in enumerate(self.pasos):
            lineas, tam = E.texto_ajustado(p, 540, self.h - 24, 54, 26, max_lineas=2)
            card = E.caja(740, self.h, cols[i % len(cols)], self.pal["tinta"], 6, 24, 9).copy()
            num = E.caja(self.h - 36, self.h - 36, self.pal["blanco"], self.pal["tinta"], 5, self.h, 0).copy()
            n_spr = E.texto_sprite(str(i + 1), "titulo", int((self.h - 36) * 0.62), self.pal["tinta"])
            num.paste(n_spr, ((num.width - n_spr.width) // 2, (num.height - n_spr.height) // 2 + 2), n_spr)
            card.paste(num, (18, 18), num)
            self.nodos.append((card, [E.texto_sprite(ln, "texto", tam, self.pal["tinta"]) for ln in lineas], tam))

    def dibujar(self, img, t):
        n = max(1, len(self.pasos))
        paso = max(0.35, min(0.9, (self.c.dur - 1.0) / n))
        d = ImageDraw.Draw(img)
        for i, (card, txts, tam) in enumerate(self.nodos):
            t0 = 0.2 + paso * i
            p = E.salida(E.prog(t, t0, 0.35))
            x = (70 if i % 2 == 0 else 270)
            y = Y_CONTENIDO + i * (self.h + self.gap)
            xs = x + (1 - p) * (-420 if i % 2 == 0 else 420)
            E.pegar(img, card, xs, y, E.lim(p * 1.6))
            for k, spr in enumerate(txts):
                lh = int(tam * 1.18)
                E.pegar(img, spr, xs + self.h + 14, y + self.h // 2 - len(txts) * lh // 2 + k * lh + 4, E.lim(p * 1.6))
            if i < len(self.nodos) - 1:
                q = E.salida(E.prog(t, t0 + 0.28, 0.25))
                if q > 0.05:
                    ax, y0 = 540, y + self.h + 2
                    y1 = y0 + (self.gap - 4) * q
                    d.line((ax, y0, ax, y1), fill=self.pal["tinta"], width=9)
                    if q > 0.8:
                        d.polygon([(ax - 17, y1 - 6), (ax + 17, y1 - 6), (ax, y1 + 9)], fill=self.pal["tinta"])


# ====================================================================== linea de tiempo
class LineaTiempo(Escena):
    """Línea de tiempo vertical: `eventos: ["24 dic | OpenAI retoma las pruebas", ...]` (hasta 4)."""

    def preparar(self) -> None:
        self.ev = []
        for e in self.d.get("eventos", [])[:4]:
            if isinstance(e, dict):
                fecha, txt = str(e.get("fecha", "")), str(e.get("texto", ""))
            else:
                e = str(e)
                sep = " | " if " | " in e else ": "
                fecha, _, txt = e.partition(sep)
                if not txt:
                    fecha, txt = "", e
            self.ev.append((fecha.strip(), txt.strip()))
        n = max(1, len(self.ev))
        self.fila = int(min(150, (Y_FIN - Y_CONTENIDO) / n))
        self.cards, self.pills = [], []
        for fecha, txt in self.ev:
            lineas, tam = E.texto_ajustado(txt, 640, self.fila - 40, 44, 26, max_lineas=3)
            card = E.caja(700, self.fila - 24, self.pal["blanco"], self.pal["tinta"], 6, 22, 8)
            card = card.copy()
            lh = int(tam * 1.18)
            for k, ln in enumerate(lineas):
                spr = E.texto_sprite(ln, "texto", tam, self.pal["tinta"])
                card.paste(spr, (24, (self.fila - 24 - len(lineas) * lh) // 2 + k * lh + 2), spr)
            self.cards.append(card)
            if fecha:
                ft, tamf = E.texto_ajustado(fecha.upper(), 190, 60, 40, 22, "titulo", 1.0, 1)
                f = E.texto_sprite(ft[0], "titulo", tamf, self.pal["blanco"])
                pill = E.caja(f.width + 30, 58, self.pal["tinta"], self.pal["tinta"], 4, 14, 0).copy()
                pill.paste(f, (15, (58 - f.height) // 2 + 2), f)
                self.pills.append(pill)
            else:
                self.pills.append(None)

    def dibujar(self, img, t):
        n = max(1, len(self.ev))
        paso = max(0.35, min(0.9, (self.c.dur - 1.0) / n))
        d = ImageDraw.Draw(img)
        xl = 300
        centros = [Y_CONTENIDO + i * self.fila + self.fila // 2 - 12 for i in range(n)]
        total = E.salida(E.prog(t, 0.1, 0.4 + paso * n))
        if len(centros) > 1:
            y1 = centros[0] + (centros[-1] - centros[0]) * total
            d.line((xl, centros[0], xl, y1), fill=self.pal["tinta"], width=9)
        for i, (card, pill) in enumerate(zip(self.cards, self.pills)):
            t0 = 0.2 + paso * i
            p = E.salida(E.prog(t, t0, 0.35))
            cy = centros[i]
            r = 22 * E.rebote(E.prog(t, t0, 0.3))
            if r > 1:
                d.ellipse((xl - r, cy - r, xl + r, cy + r), fill=self.c.banda, outline=self.pal["tinta"], width=6)
            E.pegar(img, card, 350 + (1 - p) * 500, cy - (self.fila - 24) // 2, E.lim(p * 1.6))
            if pill is not None:
                E.pegar(img, pill, xl - 34 - pill.width - (1 - p) * 200, cy - 29, E.lim(p * 1.6))


# ====================================================================== comparar
class Comparar(Escena):
    """Dos columnas lado a lado: `izq: {titulo, items}`, `der: {titulo, items}` (antes/después, A/B, mito/real)."""

    def preparar(self) -> None:
        zona = Y_FIN - Y_CONTENIDO - 10
        hh = 84
        lados = [self.d.get("izq", {}), self.d.get("der", {})]
        items = [[str(x) for x in dat.get("items", [])][:5] for dat in lados]
        tam = 46
        while tam > 22:  # un solo tamaño para las dos columnas
            f = E.fuente("texto", tam)
            bloques = [[E.envolver(it, f, 380) for it in col] for col in items]
            alto = max(sum(len(b) * int(tam * 1.16) + 20 for b in col) for col in bloques)
            if alto <= zona - hh - 30:
                break
            tam -= 2
        alto_card = int(min(zona, max(300, alto + hh + 40)))
        self.tam, self.bloques, self.cards = tam, bloques, []
        for k, dat in enumerate(lados):
            t_lineas, t_tam = E.texto_ajustado(str(dat.get("titulo", "")).upper(), 400, 60, 54, 28, "titulo", 1.0, 1)
            fondo = self.pal["tinta"] if k == 0 else self.c.banda
            letra = self.pal["blanco"] if k == 0 else self.pal["tinta"]
            card = E.caja(470, alto_card, self.pal["blanco"], self.pal["tinta"], 6, 24, 9).copy()
            ImageDraw.Draw(card).rounded_rectangle((3, 3, 467, hh), 22, fill=fondo, outline=self.pal["tinta"], width=6)
            ts = E.texto_sprite(t_lineas[0] if t_lineas else "", "titulo", t_tam, letra)
            card.paste(ts, ((470 - ts.width) // 2, (hh - ts.height) // 2 + 6), ts)
            self.cards.append(card)

    def dibujar(self, img, t):
        d = ImageDraw.Draw(img)
        tam, lh = self.tam, int(self.tam * 1.16)
        for c, card in enumerate(self.cards):
            x = 50 + c * 510
            p = E.salida(E.prog(t, 0.1 + 0.12 * c, 0.35))
            E.pegar(img, card, x + (1 - p) * (-300 if c == 0 else 300), Y_CONTENIDO - 5, p)
            y = Y_CONTENIDO - 5 + 84 + 26
            for k, lineas in enumerate(self.bloques[c]):
                t0 = 0.55 + 0.4 * k + 0.12 * c
                q = E.salida(E.prog(t, t0, 0.3))
                for j, ln in enumerate(lineas):
                    E.pegar(img, E.texto_sprite(ln, "texto", tam, self.pal["tinta"]), x + 62 + (1 - q) * 30, y + j * lh, q)
                if q > 0.1:
                    r = 11 * E.rebote(E.prog(t, t0, 0.25))
                    d.ellipse((x + 30 - r, y + lh // 2 - r + 2, x + 30 + r, y + lh // 2 + r + 2),
                              fill=self.pal["etiqueta"] if c == 0 else self.pal["ok"], outline=self.pal["tinta"], width=3)
                y += len(lineas) * lh + 20
        pv = E.rebote(E.prog(t, 0.5, 0.35))
        r = 46 * pv
        if r > 2:
            cy = Y_CONTENIDO + 38
            d.ellipse((540 - r, cy - r, 540 + r, cy + r), fill=self.pal["etiqueta"], outline=self.pal["tinta"], width=6)
            vs = E.texto_sprite("VS", "titulo", 46, self.pal["blanco"])
            if pv > 0.9:
                E.pegar(img, vs, 540 - vs.width // 2, cy - vs.height // 2 + 2)


# ====================================================================== cita
class Cita(Escena):
    """Una frase textual con su autor: `texto` (título), `cita`, `autor`. Las palabras aparecen al ritmo de la voz."""

    def preparar(self) -> None:
        cita = str(self.d.get("cita", "")).strip().strip('"“”«»')
        self.ln, self.tam = E.texto_ajustado(cita, 800, 330, 60, 30, max_lineas=8)
        f = E.fuente("texto", self.tam)
        self.lh = int(self.tam * 1.22)
        self.palabras = []  # (x, y, palabra)
        for j, ln in enumerate(self.ln):
            x = 0.0
            for w in ln.split():
                self.palabras.append((x, j * self.lh, w))
                x += f.getlength(w + " ")
        self.alto = int(min(Y_FIN - Y_CONTENIDO - 30, len(self.ln) * self.lh + 120))
        self.card = self.tarjeta(960, self.alto)
        self.comillas = E.texto_sprite("\u201c", "titulo", 230, self.c.banda, self.pal["tinta"], 7)
        autor = str(self.d.get("autor", "")).upper()
        self.autor = None
        if autor:
            a = E.texto_sprite("— " + autor, "titulo", 40, self.pal["blanco"])
            self.autor = E.caja(a.width + 44, 66, self.pal["tinta"], self.pal["tinta"], 4, 14, 0).copy()
            self.autor.paste(a, (22, (66 - a.height) // 2 + 4), a)

    def dibujar(self, img, t):
        pc = E.salida(E.prog(t, 0.1, 0.35))
        y0 = Y_CONTENIDO + 40 + int((1 - pc) * 70)
        E.pegar(img, self.card, 60, y0, pc)
        E.pegar(img, self.comillas, 80, y0 - 70 + (1 - pc) * 70, pc)
        d = ImageDraw.Draw(img)
        f = E.fuente("texto", self.tam)
        n = len(self.palabras)
        vistas = int(n * E.lineal((t - 0.45) / max(0.6, self.c.dur * 0.7 - 0.45)))
        base = (self.alto - len(self.ln) * self.lh) // 2 + 20
        for k, (x, y, w) in enumerate(self.palabras[:vistas + 1]):
            if k <= vistas:
                d.text((100 + x, y0 + base + y), w, font=f, fill=self.pal["tinta"])
        if self.autor is not None:
            pa = E.rebote(E.prog(t, 0.6, 0.35))
            E.pegar(img, self.autor, 1020 - self.autor.width - 20, y0 + self.alto - 22 + (1 - E.lim(pa)) * 40, E.lim(pa))


# ====================================================================== tabla
class Tabla(Escena):
    """Tabla que se llena fila por fila: `columnas: [Herramienta, Para qué]`, `filas: [[SQL, Consultar], ...]`, `resaltar: [0]`."""

    def preparar(self) -> None:
        self.cols = [str(c) for c in self.d.get("columnas", [])][:4]
        self.filas = [[str(c) for c in f] for f in self.d.get("filas", [])][:5]
        self.res = {int(i) for i in self.d.get("resaltar", [])}
        nc = max(1, len(self.cols))
        self.ancho = 960
        cw = self.ancho // nc
        self.hh = 84
        self.rh = int(min(110, (Y_FIN - Y_CONTENIDO - self.hh - 14) / max(1, len(self.filas))))
        self.cw = cw
        self.cab = self._fila(self.cols, self.hh, self.pal["tinta"], self.pal["blanco"], "titulo", 40, True)
        self.rows = []
        claro = E.aclarar(self.pal["lila"], 0.55)
        for i, f in enumerate(self.filas):
            fondo = self.c.banda if i in self.res else (self.pal["blanco"] if i % 2 == 0 else claro)
            self.rows.append(self._fila(f, self.rh, fondo, self.pal["tinta"], "texto", 44, False))

    def _fila(self, celdas, alto, fondo, color, clase, tam_max, cab) -> Image.Image:
        im = Image.new("RGBA", (self.ancho + 12, alto + 6), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, self.ancho + 5, alto + 2), fill=self.pal["tinta"])
        d.rectangle((6, 3, self.ancho - 1 + 0, alto - 1), fill=fondo)
        for k, c in enumerate(celdas):
            lineas, tam = E.texto_ajustado(c.upper() if cab else c, self.cw - 40, alto - 16, tam_max, 22, clase,
                                           1.0 if cab else 1.12, 2)
            f = E.fuente(clase, tam)
            lh = int(tam * (1.0 if cab else 1.12))
            for j, ln in enumerate(lineas):
                spr = E.texto_sprite(ln, clase, tam, color)
                im.paste(spr, (k * self.cw + (self.cw - spr.width) // 2 + 3,
                               (alto - len(lineas) * lh) // 2 + j * lh + (4 if cab else 2)), spr)
            if k:
                d.line((k * self.cw + 3, 0, k * self.cw + 3, alto), fill=self.pal["tinta"], width=4)
        return im

    def dibujar(self, img, t):
        p = E.salida(E.prog(t, 0.1, 0.3))
        x, y = 60, Y_CONTENIDO + 10
        E.pegar(img, self.cab, x, y - (1 - p) * 60, p)
        paso = max(0.3, min(0.8, (self.c.dur - 1.0) / max(1, len(self.rows))))
        for i, r in enumerate(self.rows):
            q = E.salida(E.prog(t, 0.45 + paso * i, 0.3))
            E.pegar(img, r, x, y + self.hh + i * self.rh + (1 - q) * 70, q)


# ====================================================================== capas
class Capas(Escena):
    """Diagrama de capas 3D: `capas: [Datos, Modelo, App]` (de abajo hacia arriba, hasta 4). Cada placa cae y se etiqueta."""

    def preparar(self) -> None:
        self.nombres = [str(c) for c in self.d.get("capas", [])][:4]
        n = max(1, len(self.nombres))
        zona = Y_FIN - Y_CONTENIDO
        self.lado = int(max(110, min(210, (zona - 16) / (1.3 + 0.75 * (n - 1)))))  # menos capas = placas más grandes
        self.grosor = int(self.lado * 0.3)
        self.alto_losa = self.lado + self.grosor + 16
        self.sp = int(self.lado * 0.75) if n > 1 else 0
        cols = [self.pal["lila"], self.pal["cian"], self.c.banda, self.pal["bandas"][3]]
        self.losas = [E.losa(self.lado, self.grosor, cols[i % 4], self.pal["tinta"]) for i in range(n)]
        self.etq = []
        for i, nom in enumerate(self.nombres):
            lineas, tam = E.texto_ajustado(nom.upper(), 330, 100, 56, 28, "titulo", 1.05, 2)
            lh = int(tam * 1.08)
            spr = [E.texto_sprite(ln, "titulo", tam, self.pal["tinta"]) for ln in lineas]
            ancho = max(s.width for s in spr) + 40
            alto = len(spr) * lh + 26
            caja = E.caja(ancho, alto, self.pal["blanco"], self.pal["tinta"], 5, 16, 6).copy()
            for k, sp_ in enumerate(spr):
                caja.paste(sp_, (20, 14 + k * lh + 4), sp_)
            self.etq.append(caja)

    def dibujar(self, img, t):
        n = len(self.losas)
        d = ImageDraw.Draw(img)
        paso = max(0.35, min(0.8, (self.c.dur - 1.0) / max(1, n)))
        cx = 340
        base = Y_FIN - self.alto_losa - 6
        for i, losa in enumerate(self.losas):  # la primera es la base
            t0 = 0.2 + paso * i
            p = E.rebote(E.prog(t, t0, 0.5))
            y = base - i * self.sp + E.oscila(t, 2.4, 4, i * 0.8)
            E.pegar(img, losa, cx - losa.width // 2, y - (1 - p) * 420, E.lim(p * 2.2))
            q = E.salida(E.prog(t, t0 + 0.3, 0.3))
            if q > 0.05:
                yc = int(y + self.alto_losa * 0.42)
                xs = cx + int(self.lado * 0.866) + 6
                xe = 610
                d.line((xs, yc, xs + (xe - xs) * q, yc), fill=self.pal["tinta"], width=6)
                et = self.etq[i]
                E.pegar(img, et, xe - 4 + (1 - q) * 120, yc - et.height // 2, q)


REGISTRO: dict[str, type[Escena]] = {
    "titulo": Titulo, "stat": Stat, "lista": Lista, "chat": Chat, "codigo": Codigo,
    "barras": Barras, "mito": Mito, "imagen": Imagen, "vacia": Vacia,
    "flujo": Flujo, "linea_tiempo": LineaTiempo, "comparar": Comparar, "cita": Cita, "tabla": Tabla, "capas": Capas,
}
