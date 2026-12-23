# Editar una grabación

```
python -m videoia editar entrada/grabacion.mp4 [--srt subtitulos.srt | --transcribir] [-o salidas/final.mp4]
```

Qué hace, en una sola pasada de ffmpeg:

1. **Cortes de salto:** detecta silencios (`umbral_silencio_db`, `pausa_minima`) y los elimina,
   conservando `relleno` segundos alrededor para que no se coman las consonantes.
2. **Reencuadre 9:16:** si grabaste horizontal, recorta el centro; si ya es vertical, no toca nada.
3. **Zoom alterno:** cada corte alterna entre `zooms` (por defecto 1.0 y 1.14). Así cada frase se siente
   como un plano nuevo, sin editar a mano.
4. **Audio:** filtro de graves y normalización de volumen (loudnorm, -16 LUFS).
5. **Subtítulos** (opcional) con el mismo estilo que `crear`. Los tiempos se **reajustan** a los cortes.

Todo se ajusta en `config/default.yml` → `edicion`. Si corta demasiado, sube `relleno` o baja
`umbral_silencio_db` a -40; si deja pausas, súbelo a -30.

## Subtítulos

- `--srt`: cualquier .srt (CapCut, YouTube, Whisper...). Los tiempos por palabra se estiman dentro de cada bloque.
- `--transcribir`: usa `faster-whisper` si lo instalaste (modelo `small`, español, en CPU).
  **Aún no probado en este repo** (el entorno de desarrollo no podía descargar el modelo).

## Consejos al grabar

Vertical, buena luz frontal, micrófono cerca, y haz una pausa de medio segundo entre ideas:
los cortes quedan solos. Si te equivocas, repite la frase tras una pausa: el silencio la separa
y borrar el trozo malo es trivial (siguiente iteración: marcar tomas malas).
