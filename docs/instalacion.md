# Instalación

Requisitos: Python 3.10+ y ffmpeg. Probado con Python 3.13 y ffmpeg 6.1 (Linux).
En Windows es lo mismo, pero **aún no se ha probado en la PC de Miguel**: si algo falla, `python -m videoia doctor` dice qué falta.

## Windows

```powershell
winget install Gyan.FFmpeg          # reinicia la terminal después
git clone https://github.com/panamiguell/agent-ia-create-edit-videos
cd agent-ia-create-edit-videos
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .                    # así `python -m videoia` funciona desde cualquier carpeta
python -m videoia doctor
```

Para tener voz: `pip install -r requirements-opcional.txt` (instala todo lo siguiente; no hace falta nada más para la voz por defecto):

- `edge-tts`: **voz por defecto** (Jorge), natural y gratis; necesita internet y envía el texto a Microsoft (ver [voces.md](voces.md)).
- `piper-tts`: voz offline de respaldo; después `python -m videoia instalar-voz`.
- `pyttsx3`: voz de Windows, más robótica.
- `faster-whisper`: transcripción automática para subtítulos de tus grabaciones.
  Descarga un modelo (~500 MB) la primera vez.

**Versiones de ffmpeg:** funciona con ffmpeg 6.1 y con 9.0 (probados). Las opciones que ffmpeg retiró
(`-filter_complex_script`, quitada en la 8) se evitan: los filtros van en la línea de comandos y, si son
muy largos, el código elige solo la opción que tu versión entiende. `python -m videoia doctor` muestra tu versión.

## macOS (Apple Silicon) y Linux

`brew install ffmpeg` (o `sudo apt install ffmpeg`) y los mismos pasos de pip. El código no depende de
Windows: ni rutas, ni voces del sistema, ni GPU. Si Miguel pasa a un Mac, el repo funciona igual.
En Mac usa `python3 -m venv .venv && source .venv/bin/activate`.

## Fuente de los subtítulos

Por defecto `Arial` (viene con Windows). Cámbiala en `config/default.yml` → `estilo.fuente_ass`.
Para las tarjetas se autodetecta una fuente en negrita del sistema; fuerza una con `estilo.fuente_archivo`.
