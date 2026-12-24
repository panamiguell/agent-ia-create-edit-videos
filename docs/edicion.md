# Editar una grabación

```
python -m videoia editar entrada/grabacion.mp4 [--srt subtitulos.srt | --transcribir] [-o salidas/final.mp4]
```

Qué hace:

1. **Cortes de salto:** detecta silencios (`umbral_silencio_db`, `pausa_minima`) y los elimina,
   conservando `relleno` segundos alrededor para que no se coman las consonantes.
2. **Reencuadre 9:16:** si grabaste horizontal, recorta el centro; si ya es vertical, no toca nada.
3. **Zoom alterno:** cada corte alterna entre `zooms` (por defecto 1.0 y 1.14). Así cada frase se siente
   como un plano nuevo, sin editar a mano.
4. **Audio:** filtro de graves y normalización de volumen (loudnorm, -16 LUFS).
5. **Subtítulos** (opcional) con el mismo estilo que `crear`. Los tiempos se **reajustan** a los cortes.

## Rendimiento y memoria

Cada trozo se codifica por separado y luego se unen sin recodificar. No es casualidad: la versión
inicial (un solo filtro con todos los cortes) agotaba la memoria con un video de 2 min en 1080p,
y la PC de Miguel tiene 12 GB. Ahora la memoria es constante, sin importar cuántos cortes haya.
Prueba real (4 CPU, sin GPU): video vertical 1080×1920 a 59 fps, HEVC, 2 min 22 s → 28 cortes,
129 s de salida, unos 5 min de proceso (≈2× la duración). La velocidad es lo siguiente a mejorar (ver ROADMAP).

El audio y el video se alinean a cuadros enteros en cada corte, así no se desfasan.

Todo se ajusta en `config/default.yml` → `edicion`. Si corta demasiado, sube `relleno` o baja
`umbral_silencio_db` a -40; si deja pausas, súbelo a -30.

## Subtítulos

- `--srt`: cualquier .srt (CapCut, YouTube, Whisper...). Los tiempos por palabra se estiman dentro de cada bloque.
- `--transcribir`: usa `faster-whisper` si lo instalaste (modelo `small`, español, en CPU).
  **Aún no probado en este repo** (el entorno de desarrollo no podía descargar el modelo).

## Importante: no subtitular dos veces

Si el video que le pasas ya tiene subtítulos quemados (por ejemplo, exportado de CapCut), **no uses
`--srt` ni `--transcribir`**: saldrían dos capas. Para este flujo graba sin subtítulos y deja que
`editar` los ponga.

## Consejos al grabar

Vertical, buena luz frontal, micrófono cerca, y haz una pausa de medio segundo entre ideas:
los cortes quedan solos. Si te equivocas, repite la frase tras una pausa: el silencio la separa
y borrar el trozo malo es trivial (siguiente iteración: marcar tomas malas).
