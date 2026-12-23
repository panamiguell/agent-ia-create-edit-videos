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


def alinear_a_cuadros(segmentos: list[Segmento], fps: int) -> list[Segmento]:
    """Ajusta cada trozo a cuadros enteros del video de salida.

    Así el video (cuadros) y el audio (segundos) miden exactamente lo mismo en cada corte
    y no se desfasan aunque haya cientos de cortes.
    """
    out: list[Segmento] = []
    previo = 0.0
    for a, b in segmentos:
        a = max(previo, round(a * fps) / fps)
        n = max(1, round((b - a) * fps))
        out.append((a, a + n / fps))
        previo = a + n / fps
    return out


def filtro_video(zoom: float, src_w: int, src_h: int, W: int, H: int, fps: int,
                 offset: float, con_ass: bool) -> str:
    """Filtro de UN trozo: reencuadre 9:16, zoom y (opcional) subtítulos en su posición del final."""
    cw, ch = (src_h * W // H, src_h) if src_w * H > src_h * W else (src_w, src_w * H // W)
    cw, ch = cw - cw % 2, ch - ch % 2
    zw, zh = int(cw / zoom) // 2 * 2, int(ch / zoom) // 2 * 2
    f = f"crop={cw}:{ch},crop={zw}:{zh},scale={W}:{H}:flags=lanczos,setsar=1,fps={fps}"
    if con_ass:  # los tiempos del .ass son los del video final: se desplaza y se vuelve a cero
        f += f",setpts=PTS+{offset:.6f}/TB,ass=sub.ass,setpts=PTS-STARTPTS"
    return f


def filtro_audio(segmentos: list[Segmento], loudnorm: bool) -> str:
    n = len(segmentos)
    partes = [f"[0:a]atrim=start={a:.5f}:end={b:.5f},asetpts=PTS-STARTPTS[a{i}]" for i, (a, b) in enumerate(segmentos)]
    partes.append("".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[ac]")
    partes.append("[ac]highpass=f=80," + ("loudnorm=I=-16:TP=-1.5:LRA=11" if loudnorm else "anull") + "[aout]")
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
    segs = alinear_a_cuadros(segs, v["fps"])
    palabras = remapear_palabras(palabras, segs)
    Path("salidas").mkdir(exist_ok=True)
    salida = (Path(salida) if salida else Path("salidas") / f"{entrada.stem}-editado.mp4").resolve()
    with tempfile.TemporaryDirectory(prefix="videoia-") as tmp:
        tmp = Path(tmp)
        (tmp / "sub.ass").write_text(
            generar_ass(palabras, v["ancho"], v["alto"], cfg) if palabras else "", encoding="utf-8"
        )
        # Cada trozo se codifica por separado: la memoria no crece con el número de cortes
        # (un solo filtro con 50 trim de un video 1080p de 2 min agota 12 GB de RAM).
        lista, offset = [], 0.0
        for i, (a, b) in enumerate(segs):
            clip = tmp / f"v{i:04d}.mp4"
            vf = filtro_video(ed["zooms"][i % len(ed["zooms"])], src_w, src_h, v["ancho"], v["alto"],
                              v["fps"], offset, bool(palabras))
            ffutil.ffmpeg(
                ["-ss", f"{a:.5f}", "-i", str(entrada), "-frames:v", str(round((b - a) * v["fps"])),
                 "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                 "-pix_fmt", "yuv420p", "-r", str(v["fps"]), str(clip)],
                cwd=tmp,
            )
            lista.append(f"file '{clip.name}'")
            offset += b - a
        (tmp / "lista.txt").write_text("\n".join(lista), encoding="utf-8")
        ffutil.ffmpeg(["-f", "concat", "-safe", "0", "-i", "lista.txt", "-c", "copy", "video.mp4"], cwd=tmp)
        if audio:
            (tmp / "filtro_a.txt").write_text(filtro_audio(segs, ed["loudnorm"]), encoding="utf-8")
            ffutil.ffmpeg(["-i", str(entrada), "-vn", "-filter_complex_script", "filtro_a.txt", "-map", "[aout]",
                           "-c:a", "aac", "-b:a", "160k", "audio.m4a"], cwd=tmp)
            ffutil.ffmpeg(["-i", "video.mp4", "-i", "audio.m4a", "-map", "0:v", "-map", "1:a", "-c", "copy",
                           "-movflags", "+faststart", str(salida)], cwd=tmp)
        else:
            ffutil.ffmpeg(["-i", "video.mp4", "-c", "copy", "-movflags", "+faststart", str(salida)], cwd=tmp)
    total = sum(b - a for a, b in segs)
    print(f"{len(segs)} cortes; se quitaron {dur - total:.1f}s de pausas ({dur:.1f}s -> {total:.1f}s)")
    return salida
