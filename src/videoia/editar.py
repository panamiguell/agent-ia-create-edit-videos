"""Grabación (mp4/mov) -> video vertical editado estilo TikTok.

Pasos (todo local, sin IA ni tokens):
  1. Detecta silencios con ffmpeg y los corta (cortes de "salto" ajustados).
  2. Reencuadra a 9:16 y alterna un zoom en cada corte para dar ritmo.
  3. Normaliza el volumen.
  4. Quema subtítulos de palabra resaltada si hay .srt o transcripción.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import ffutil
from .config import cargar_config
from .subtitulos import Palabra, generar_ass, leer_srt

Segmento = tuple[float, float]


def segmentos_habla(
    duracion: float, silencios: list[tuple[float, float | None]], relleno: float, minimo: float
) -> list[Segmento]:
    """Convierte la lista de silencios en los trozos que se conservan.

    Cada trozo se amplía `relleno` segundos por lado (para no comerse las consonantes),
    se fusionan los que se solapan y se descartan los más cortos que `minimo`.
    """
    habla, cursor = [], 0.0
    for ini, fin in silencios:
        if ini > cursor:
            habla.append((cursor, ini))
        cursor = duracion if fin is None else fin
    if cursor < duracion:
        habla.append((cursor, duracion))
    ampliados: list[list[float]] = []
    for a, b in habla:
        a, b = max(0.0, a - relleno), min(duracion, b + relleno)
        if ampliados and a <= ampliados[-1][1]:
            ampliados[-1][1] = max(ampliados[-1][1], b)
        else:
            ampliados.append([a, b])
    return [(a, b) for a, b in ampliados if b - a >= minimo]


def mapear_tiempo(t: float, segmentos: list[Segmento]) -> float | None:
    """Tiempo original -> tiempo en el video editado (None si cae en un trozo cortado)."""
    acumulado = 0.0
    for a, b in segmentos:
        if a <= t < b:
            return acumulado + (t - a)
        acumulado += b - a
    return None


def remapear_palabras(palabras: list[Palabra], segmentos: list[Segmento]) -> list[Palabra]:
    out = []
    for p in palabras:
        ini = mapear_tiempo(p.ini + 1e-3, segmentos)
        if ini is None:
            continue
        fin = mapear_tiempo(max(p.ini + 1e-3, p.fin - 1e-3), segmentos)
        out.append(Palabra(p.texto, ini, fin if fin is not None and fin > ini else ini + 0.2))
    return out


def construir_filtro(segmentos: list[Segmento], zooms: list[float], src_w: int, src_h: int,
                     W: int, H: int, fps: int, loudnorm: bool, con_ass: bool, tiene_audio: bool) -> str:
    """Un único filter_complex: recorta, reencuadra, hace zoom y concatena."""
    n = len(segmentos)
    # recorte base 9:16 centrado (si ya es vertical no cambia nada)
    cw, ch = (src_h * W // H, src_h) if src_w * H > src_h * W else (src_w, src_w * H // W)
    cw, ch = cw - cw % 2, ch - ch % 2
    partes = []
    for i, (a, b) in enumerate(segmentos):
        z = zooms[i % len(zooms)]
        zw, zh = int(cw / z) // 2 * 2, int(ch / z) // 2 * 2
        partes.append(
            f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS,"
            f"crop={cw}:{ch},crop={zw}:{zh},scale={W}:{H}:flags=lanczos,setsar=1,fps={fps}[v{i}]"
        )
        if tiene_audio:
            partes.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[a{i}]")
    if tiene_audio:
        ent = "".join(f"[v{i}][a{i}]" for i in range(n))
        partes.append(f"{ent}concat=n={n}:v=1:a=1[vc][ac0]")
        cadena = "highpass=f=80," + ("loudnorm=I=-16:TP=-1.5:LRA=11" if loudnorm else "anull")
        partes.append(f"[ac0]{cadena}[aout]")
    else:
        ent = "".join(f"[v{i}]" for i in range(n))
        partes.append(f"{ent}concat=n={n}:v=1:a=0[vc]")
    partes.append("[vc]ass=sub.ass[vout]" if con_ass else "[vc]null[vout]")
    return ";\n".join(partes)


def _transcribir(ruta: Path) -> list[Palabra]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise SystemExit(
            "Para --transcribir instala: pip install -r requirements-opcional.txt\n"
            "(o pasa tus subtítulos con --srt)"
        ) from e
    modelo = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = modelo.transcribe(str(ruta), language="es", word_timestamps=True)
    return [Palabra(w.word.strip(), w.start, w.end) for s in segs for w in s.words]


def editar_video(entrada: Path, salida: Path | None = None, srt: Path | None = None,
                 transcribir: bool = False, extra_cfg: dict | None = None) -> Path:
    ffutil.requerir_ffmpeg()
    cfg = cargar_config(extra_cfg)
    ed, v = cfg["edicion"], cfg["video"]
    entrada = Path(entrada).resolve()
    dur = ffutil.duracion(entrada)
    src_w, src_h = ffutil.dimensiones(entrada)
    audio = ffutil.tiene_audio(entrada)

    if audio:
        silencios = ffutil.detectar_silencios(entrada, ed["umbral_silencio_db"], ed["pausa_minima"])
        segs = segmentos_habla(dur, silencios, ed["relleno"], ed["segmento_minimo"])
    else:
        segs = [(0.0, dur)]
    if not segs:
        raise SystemExit("No encontré habla en la grabación (revisa `umbral_silencio_db`).")

    palabras: list[Palabra] = []
    if srt:
        palabras = leer_srt(Path(srt))
    elif transcribir:
        palabras = _transcribir(entrada)
    palabras = remapear_palabras(palabras, segs)

    Path("salidas").mkdir(exist_ok=True)
    salida = (Path(salida) if salida else Path("salidas") / f"{entrada.stem}-editado.mp4").resolve()
    with tempfile.TemporaryDirectory(prefix="videoia-") as tmp:
        tmp = Path(tmp)
        (tmp / "sub.ass").write_text(
            generar_ass(palabras, v["ancho"], v["alto"], cfg) if palabras else "", encoding="utf-8"
        )
        filtro = construir_filtro(segs, ed["zooms"], src_w, src_h, v["ancho"], v["alto"],
                                  v["fps"], ed["loudnorm"], bool(palabras), audio)
        (tmp / "filtro.txt").write_text(filtro, encoding="utf-8")
        mapas = ["-map", "[vout]"] + (["-map", "[aout]"] if audio else [])
        ffutil.ffmpeg(
            ["-i", str(entrada), "-filter_complex_script", "filtro.txt", *mapas,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
             *(["-c:a", "aac", "-b:a", "160k"] if audio else []),
             "-movflags", "+faststart", str(salida)],
            cwd=tmp,
        )
    ahorro = dur - sum(b - a for a, b in segs)
    print(f"{len(segs)} cortes; se quitaron {ahorro:.1f}s de pausas ({dur:.1f}s -> {dur - ahorro:.1f}s)")
    return salida
