"""Biblioteca de escenas animadas. Cada escena es una clase pequeña: `preparar()` dibuja sprites
una vez y `dibujar(img, t)` los pega según el tiempo `t` (segundos desde que empieza la escena).

Para agregar una escena nueva: crea la clase, regístrala en REGISTRO y documéntala en
docs/escenas.md. Los guiones YAML la usan con `tarjeta: {tipo: <nombre>, ...}`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw

from . import estilo as E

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


# ====================================================================== titulo
class Titulo(Escena):
    """Gancho / cierre: título enorme en la banda y un montón de cubos que se arma abajo."""

    def preparar(self) -> None:
        nombre = self.d.get("cubos") or ("escalera", "piramide", "torre")[self.c.indice % 3]
        self.cubos = None if nombre == "ninguno" else nombre

    def dibujar(self, img, t):
        if not self.cubos:
            return
        lado = 150
        celdas = E.disposicion_cubos(self.cubos, lado)
        xs, ys = [c[0] for c in celdas], [c[1] for c in celdas]
        ancho_c = (max(xs) - min(xs)) + int(1.732 * lado)
        alto_c = (max(ys) - min(ys)) + 2 * lado
        k = min(1.0, 760 / ancho_c, 450 / alto_c)
        lado = int(lado * k)
        celdas = E.disposicion_cubos(self.cubos, lado)
        xs, ys = [c[0] for c in celdas], [c[1] for c in celdas]
        ox = W // 2 - (min(xs) + max(xs) + int(1.732 * lado)) // 2
        oy = Y_CONTENIDO + 20 - min(ys) + E.oscila(t, 2.6, 7)
        colores = [self.pal["lila"], self.pal["cian"], self.pal["banda_a"], self.pal["etiqueta"]]
        for x, y, kk, n in celdas:
            p = E.rebote(E.prog(t, 0.2 + 0.1 * n, 0.4))
            spr = E.cubo(lado, colores[min(kk, 3)] if kk < 3 else colores[3], self.pal["tinta"])
            E.pegar(img, spr, ox + x - 8, oy + y - 8 - (1 - p) * 380, E.lim(p * 2))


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
        self.cubos = ("torre", "piramide", "escalera")[self.c.indice % 3]

    def dibujar(self, img, t):
        lado = 100
        celdas = E.disposicion_cubos(self.cubos, lado)
        xs, ys = [c[0] for c in celdas], [c[1] for c in celdas]
        ox = W // 2 - (min(xs) + max(xs) + int(1.732 * lado)) // 2
        oy = 300 - min(ys) + E.oscila(t, 2.6, 9)
        colores = [self.pal["lila"], self.pal["cian"], self.c.banda, self.pal["etiqueta"]]
        for x, y, k, n in celdas:
            p = E.rebote(E.prog(t, 0.1 + 0.08 * n, 0.4))
            E.pegar(img, E.cubo(lado, colores[min(k, 3)], self.pal["tinta"]), ox + x - 8, oy + y - 8 - (1 - p) * 300, E.lim(p * 2))


REGISTRO: dict[str, type[Escena]] = {
    "titulo": Titulo, "stat": Stat, "lista": Lista, "chat": Chat, "codigo": Codigo,
    "barras": Barras, "mito": Mito, "imagen": Imagen, "vacia": Vacia,
}
