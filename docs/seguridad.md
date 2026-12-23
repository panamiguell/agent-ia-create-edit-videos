# Seguridad

Objetivo: que producir videos no ponga en riesgo tus cuentas ni tus archivos.

- **Cero código de terceros ejecutado:** el repo no clona ni corre otros repos de video/IA.
  Todo el código es de este repo y se puede leer entero (menos de 900 líneas).
- **Dependencias mínimas y con versión fija:** `PyYAML`, `Pillow`, `numpy` (ver `requirements.txt`).
  Opcionales (`pyttsx3`, `faster-whisper`) en un archivo aparte; instálalas solo si las usas.
- **ffmpeg:** instala el oficial (`winget install Gyan.FFmpeg`); se invoca siempre con lista de
  argumentos, nunca con `shell=True`.
- **Noticias:** `noticias actualizar` solo hace GET a los feeds de `config/fuentes.yml` (https, tope de 3 MB, XML con DOCTYPE/ENTITY rechazado) y no envía ningún dato tuyo. No ejecuta nada de lo descargado.
- **Nada sale de tu PC:** el modo base (`silencio`/`pyttsx3`) y la edición son 100 % locales.
  Si un día usas una API de voz o de video, solo se envía el texto del guion, nunca tus grabaciones ni fotos.
- **Tus archivos personales** (`entrada/`, `privado/`, fotos) están en `.gitignore`. Antes de subir algo,
  revisa `git status`.
- **Claves de API (si algún día hay):** variables de entorno, nunca en el repo.
- Regla para futuros cambios: no agregar una librería sin revisar mantenedor, descargas y fijar versión.
