"""guion YAML -> video vertical MP4 (voz + tarjetas + subtítulos), con un solo ffmpeg."""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import ffutil, tts
from .config import cargar_config
from .guion import Guion, cargar_guion
from .noticias import descripcion_publicacion
from .subtitulos import Palabra, estimar_palabras, generar_ass
from .tarjetas import render_escena


def _cuadros(seg: float, fps: int) -> float:
    """Redondea a cuadros enteros para que audio, video y subtítulos no se desfasen."""
    return max(1, round(seg * fps)) / fps


def planificar(guion: Guion, cfg: dict) -> tuple[list[dict], list[Palabra]]:
    """Calcula audio, duración y palabras de cada escena (sin renderizar nada)."""
    fps = cfg["video"]["fps"]
    pausa = cfg["voz"]["pausa_entre_escenas"]
    plan, palabras, t = [], [], 0.0
    for e in guion.escenas:
        audio = e.audio or tts.sintetizar(e.texto, cfg["voz"])
        dur_audio = ffutil.duracion(audio)
        dur = _cuadros(dur_audio + pausa, fps)
        plan.append({"audio": audio, "dur": dur, "inicio": t, "escena": e})
        palabras += estimar_palabras(e.texto, t, t + dur_audio)
        t += dur
    return plan, palabras


def _audio_wav(plan: list[dict], destino: Path, tmp: Path) -> None:
    """Une las narraciones (cada una rellena hasta la duración de su escena) y normaliza el volumen."""
    args, af = [], []
    for p in plan:
        args += ["-i", str(p["audio"])]
    for i, p in enumerate(plan):
        af.append(
            f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,"
            f"apad=whole_dur={p['dur']:.4f},atrim=0:{p['dur']:.4f}[a{i}]"
        )
    union = "".join(f"[a{i}]" for i in range(len(plan)))
    af.append(f"{union}concat=n={len(plan)}:v=0:a=1[c];[c]loudnorm=I=-16:TP=-1.5:LRA=11[ac]")
    ffutil.ffmpeg([*args, *ffutil.filtro_complejo(";\n".join(af), tmp), "-map", "[ac]",
                   "-c:a", "pcm_s16le", "-ar", "48000", str(destino)], cwd=tmp)


def crear_video(ruta_guion: Path, salida: Path | None = None, previa: bool = False) -> Path:
    guion = cargar_guion(ruta_guion)
    cfg = cargar_config(guion.config)
    v = cfg["video"]
    W, H, fps = v["ancho"], v["alto"], v["fps"]
    salida_dir = Path("salidas")
    salida_dir.mkdir(exist_ok=True)

    animado = cfg.get("motor") == "animado"
    if previa and animado:
        from .animado.motor import previa as previa_animada
        previa_animada(guion, cfg, salida_dir)
        return salida_dir
    if previa:  # solo las imágenes de las escenas: rápido para revisar el diseño
        for i, e in enumerate(guion.escenas):
            p = salida_dir / f"{guion.slug}-previa-{i + 1:02d}.png"
            render_escena(e.tarjeta, i, guion.titulo, cfg, guion.ruta.parent).save(p)
        return salida_dir

    ffutil.requerir_ffmpeg()
    plan, palabras = planificar(guion, cfg)
    total = sum(p["dur"] for p in plan)
    salida = Path(salida) if salida else salida_dir / f"{guion.slug}.mp4"
    salida = salida.resolve()

    if animado:
        with tempfile.TemporaryDirectory(prefix="videoia-") as tmp:
            wav = Path(tmp) / "audio.wav"
            _audio_wav(plan, wav, Path(tmp))
            from .animado.motor import renderizar
            renderizar(guion, cfg, plan, palabras, wav, salida)
        _escribir_descripcion(guion, salida)
        return salida

    with tempfile.TemporaryDirectory(prefix="videoia-") as tmp:
        tmp = Path(tmp)
        (tmp / "sub.ass").write_text(generar_ass(palabras, W, H, cfg), encoding="utf-8")
        args, vf, af = [], [], []
        for i, p in enumerate(plan):
            png = tmp / f"escena{i}.png"
            render_escena(p["escena"].tarjeta, i, guion.titulo, cfg, guion.ruta.parent).save(png)
            args += ["-loop", "1", "-framerate", str(fps), "-t", f"{p['dur']:.4f}", "-i", str(png)]
        for p in plan:
            args += ["-i", str(p["audio"])]
        n = len(plan)
        for i, p in enumerate(plan):
            vf.append(f"[{i}:v]setsar=1,format=yuv420p[v{i}]")
            af.append(
                f"[{n + i}:a]aresample=48000,aformat=channel_layouts=mono,"
                f"apad=whole_dur={p['dur']:.4f},atrim=0:{p['dur']:.4f}[a{i}]"
            )
        pares = "".join(f"[v{i}][a{i}]" for i in range(n))
        fc = vf + af + [f"{pares}concat=n={n}:v=1:a=1[vc][ac0]", "[ac0]loudnorm=I=-16:TP=-1.5:LRA=11[ac]"]
        if cfg["estilo"]["barra_progreso"]:
            col = cfg["estilo"]["acento"].lstrip("#")
            fc += [
                f"color=c=0x{col}:s={W}x14:r={fps}:d={total:.3f}[barra]",
                f"[vc][barra]overlay=x='-W+W*t/{total:.3f}':y=0:shortest=1[vb]",
                "[vb]ass=sub.ass[vout]",
            ]
        else:
            fc += ["[vc]ass=sub.ass[vout]"]
        ffutil.ffmpeg(
            [*args, *ffutil.filtro_complejo(";\n".join(fc), tmp), "-map", "[vout]", "-map", "[ac]",
             "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(salida)],
            cwd=tmp,
        )
        render_escena(plan[0]["escena"].tarjeta, 0, guion.titulo, cfg, guion.ruta.parent).save(
            salida.with_name(f"{salida.stem}-portada.png")
        )
    _escribir_descripcion(guion, salida)
    return salida


def _escribir_descripcion(guion, salida: Path) -> None:
    """Texto con la fuente, listo para pegar en la descripción de la publicación (si el guion viene de una noticia)."""
    if guion.fuente:
        salida.with_name(f"{salida.stem}-descripcion.txt").write_text(
            descripcion_publicacion(guion.fuente), encoding="utf-8")


def main_crear(ruta: str, salida: str | None, previa: bool) -> None:
    out = crear_video(Path(ruta), Path(salida) if salida else None, previa)
    print(f"Listo: {out}")
