"""Subtítulos estilo TikTok: pocas palabras por bloque y la palabra actual resaltada.

Genera un archivo ASS (libass lo dibuja dentro de ffmpeg, sin dependencias extra).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Palabra:
    texto: str
    ini: float
    fin: float


def estimar_palabras(texto: str, ini: float, fin: float) -> list[Palabra]:
    """Reparte el tiempo [ini, fin] entre las palabras según su longitud.

    La puntuación (. , ; ? !) añade un pequeño peso extra, que imita la pausa al hablar.
    """
    palabras = texto.split()
    if not palabras:
        return []
    pesos = []
    for p in palabras:
        w = len(re.sub(r"\W", "", p)) + 1.0
        if p[-1] in ".?!:":
            w += 3.0
        elif p[-1] in ",;":
            w += 1.5
        pesos.append(w)
    total = sum(pesos)
    t = ini
    out = []
    for p, w in zip(palabras, pesos):
        d = (fin - ini) * w / total
        out.append(Palabra(p, t, t + d))
        t += d
    return out


def leer_srt(ruta: Path) -> list[Palabra]:
    """Lee un .srt y estima el tiempo de cada palabra dentro de su bloque."""
    texto = Path(ruta).read_text(encoding="utf-8-sig")
    patron = re.compile(
        r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)\s*\n(.*?)(?:\n\s*\n|\Z)", re.S
    )
    out: list[Palabra] = []
    for m in patron.finditer(texto.replace("\r\n", "\n")):
        g = m.groups()
        ini = int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3].ljust(3, "0")[:3]) / 1000
        fin = int(g[4]) * 3600 + int(g[5]) * 60 + int(g[6]) + int(g[7].ljust(3, "0")[:3]) / 1000
        out += estimar_palabras(re.sub(r"<[^>]+>", "", g[8]).replace("\n", " "), ini, fin)
    return out


def _color_ass(hexa: str) -> str:
    h = hexa.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}".upper()


def _tiempo(t: float) -> str:
    t = max(0.0, t)
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _limpiar(p: str, mayus: bool) -> str:
    p = p.replace("{", "(").replace("}", ")").replace("\\", "")
    return p.upper() if mayus else p


def generar_ass(palabras: list[Palabra], ancho: int, alto: int, cfg: dict) -> str:
    """Un evento por palabra: el bloque completo visible y la palabra activa en color de acento."""
    sub = cfg["subtitulos"]
    est = cfg["estilo"]
    n = max(1, int(sub["palabras_por_bloque"]))
    blanco, acento = _color_ass(est["texto"]), _color_ass(est["acento"])
    cab = (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {ancho}\nPlayResY: {alto}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,"
        "MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Tik,{est['fuente_ass']},{sub['tamano']},{blanco},{blanco},&H00000000,&H00000000,"
        f"-1,0,0,0,100,100,0,0,1,9,2,2,60,60,{sub['margen_inferior']},1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    lineas = []
    for i in range(0, len(palabras), n):
        bloque = palabras[i : i + n]
        fin_bloque = bloque[-1].fin
        for j, activa in enumerate(bloque):
            ini = activa.ini
            fin = bloque[j + 1].ini if j + 1 < len(bloque) else fin_bloque
            if fin <= ini:
                continue
            partes = []
            for k, p in enumerate(bloque):
                t = _limpiar(p.texto, sub["mayusculas"])
                if k == j:
                    partes.append(f"{{\\c{acento}\\fscx112\\fscy112}}{t}{{\\c{blanco}\\fscx100\\fscy100}}")
                else:
                    partes.append(t)
            lineas.append(f"Dialogue: 0,{_tiempo(ini)},{_tiempo(fin)},Tik,,0,0,0,,{' '.join(partes)}")
    return cab + "\n".join(lineas) + "\n"
