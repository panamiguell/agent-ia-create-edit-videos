# agent-ia-create-edit-videos

Videos verticales para TikTok/Reels/Shorts sobre **datos e IA**, hechos con Python.
Dos entradas, un mismo repo, casi cero tokens por video:

| Quiero… | Comando | Qué hace |
|---|---|---|
| Un video hecho con IA desde un guion | `python -m videoia crear guiones/mi-video.yml` | voz + tarjetas animadas por escena + subtítulos con palabra resaltada + barra de progreso |
| Temas de video siempre a mano | `python -m videoia noticias actualizar` y luego `listar` | noticias de IA y datos de fuentes confiables, con fuente, enlace y fecha, sin gastar tokens; `noticias guion <id>` deja un borrador |
| Editar un video que grabé yo | `python -m videoia editar entrada/grabacion.mp4` | corta silencios, reencuadra a 9:16, alterna zoom en cada corte, normaliza volumen y (opcional) subtítulos |

El guion es un archivo YAML pequeño. Una IA lo escribe una vez (unos cientos de tokens);
Python hace todo lo demás, localmente y gratis. Ver [docs/flujo-con-ia.md](docs/flujo-con-ia.md).

## Empezar (Windows, PowerShell)

```powershell
winget install Gyan.FFmpeg
py -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-opcional.txt   # voz (Edge, por defecto) y respaldo offline (Piper)
pip install -e .
python -m videoia doctor         # revisa que todo esté listo
python -m videoia crear guiones/primer-empleo-datos.yml
```

El video queda en `salidas/`. Más detalle en [docs/instalacion.md](docs/instalacion.md).
Para probar `editar` sin grabarte: `python scripts/generar_muestra.py` y luego
`python -m videoia editar entrada/muestra.mp4`.

## Documentación

- [ROADMAP](docs/ROADMAP.md): qué hay, qué sigue y qué falta decidir.
- [Formato del guion](docs/guion-formato.md) y [tipos de tarjeta](docs/guion-formato.md#tarjetas).
- [Escenas animadas](docs/escenas.md): motor con movimiento (chat que se escribe, gráficos, código, transiciones).
- [Noticias de IA y datos](docs/noticias.md): de dónde salen los temas y cómo llegar a un guion.
- [Editar una grabación](docs/edicion.md).
- [Voces](docs/voces.md): cómo pasar de voz de prueba a voz real.
- [Flujo con IA y economía de tokens](docs/flujo-con-ia.md).
- [Seguridad](docs/seguridad.md): por qué no se descarga ni ejecuta código de terceros.

## Estructura

```
src/videoia/     código (crear.py, editar.py, subtitulos.py, tarjetas.py, tts.py, ...)
src/videoia/animado/  motor animado y biblioteca de escenas (ver docs/escenas.md)
assets/fuentes/  fuentes con licencia libre (Anton, Barlow)
config/          estilo y parámetros (default.yml) y fuentes de noticias (fuentes.yml)
guiones/         un .yml por video
docs/            guías en español
scripts/         utilidades (muestra de prueba)
tests/           pytest (unidades + una prueba real con ffmpeg)
```

`entrada/` (tus grabaciones), `salidas/`, `privado/` y `.cache/` no se suben a git.
