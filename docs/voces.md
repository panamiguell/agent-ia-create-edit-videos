# Voces

Configura `voz.proveedor` en `config/default.yml` o en el `config:` de un guion.
Por defecto es `auto`: usa Piper si está instalado y, si no, deja el video mudo con un aviso.

## Recomendada: Piper (gratis, offline, Windows / Mac / Linux)

Voz sintética neuronal que corre en CPU, sin GPU y sin enviar tu texto a ningún servicio.
Es la que mejor encaja con una PC de 12 GB y con un Mac futuro (funciona igual en Apple Silicon).

```
pip install -r requirements-opcional.txt     # instala piper-tts (fijo en 1.9.2)
python -m videoia instalar-voz               # descarga es_MX-ald-medium (~63 MB, una vez)
```

La descarga viene de `huggingface.co/rhasspy/piper-voices` y se **verifica con SHA-256 fijado
en el código** (`tts.py`): si el archivo cambia, se rechaza. Se guarda en `.cache/voces/`.
Un guion de ~40 s se sintetiza en menos de 2 s.

Ajustes: `voz.ritmo` (1.0 normal; 1.1 por defecto, un poco más pausada) y `voz.voz` (nombre de la voz).
Para agregar otra voz de Piper: añade su ruta y sus SHA-256 en `VOCES_PIPER` de `tts.py`.

## Otros proveedores

| Proveedor | Costo | Calidad | Estado |
|---|---|---|---|
| `piper` | 0 | buena para voz sintética | probado (Linux) |
| `silencio` | 0 | pista muda de duración estimada; sirve para revisar ritmo | probado |
| `pyttsx3` | 0 | voces de Windows, robóticas | sin probar en Windows |
| `espeak` | 0 | muy robótica | sin probar |
| `audio:` por escena | 0 | un .wav tuyo o generado fuera | probado |

La narración se cachea en `.cache/tts/` por texto+voz+ritmo: si solo cambias una escena, solo esa se vuelve a sintetizar.

## Decisión de Miguel

Voz **sintética** (él, pero virtual, sin gastar en clonar su voz). Una voz clonada queda descartada por ahora.
Si algún día cambia de idea, solo se agrega un proveedor en `tts.py`. Regla: clonar únicamente la voz de Miguel
o la de alguien que lo autorice por escrito.
