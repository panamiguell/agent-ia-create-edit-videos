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

Opcionales (`pip install -r requirements-opcional.txt`):

- `pyttsx3`: voz sintética offline con las voces de Windows (ver [voces.md](voces.md)).
- `faster-whisper`: transcripción automática para subtítulos de tus grabaciones.
  Descarga un modelo (~500 MB) la primera vez.

## Linux / macOS

`sudo apt install ffmpeg` (o `brew install ffmpeg`) y los mismos pasos de pip.

## Fuente de los subtítulos

Por defecto `Arial` (viene con Windows). Cámbiala en `config/default.yml` → `estilo.fuente_ass`.
Para las tarjetas se autodetecta una fuente en negrita del sistema; fuerza una con `estilo.fuente_archivo`.
