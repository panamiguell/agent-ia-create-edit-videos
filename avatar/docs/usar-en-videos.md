# Usar el avatar en tus videos (primera prueba en Windows)

El avatar se pone **después** de crear o editar el video: `python -m avatar overlay <video>` lee la voz del
propio video, mueve la boca y pega el avatar en una esquina. No cambia el video original ni su audio.

```
guion -> python -m videoia crear  -> salidas/x.mp4 -> python -m avatar overlay -> salidas/x_avatar.mp4
tu grabación -> python -m videoia editar -> salidas/y-editado.mp4 -> python -m avatar overlay -> y-editado_avatar.mp4
```

## 0. Una sola vez: programas

En PowerShell (después de instalar, cierra y abre PowerShell):

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

## 1. Unir los 3 PR en GitHub (en este orden)

Los tres tocan carpetas distintas salvo un archivo, así que el orden importa solo para evitar un conflicto:

1. **PR 1** (editor de video): `Merge pull request` → `Confirm merge`.
2. **PR 3** (avatar): `Merge pull request` → `Confirm merge`. (Se une sin conflicto: solo agrega `avatar/`.)
3. **PR 2** (noticias): su base es la rama del PR 1, así que GitHub la pasa a `main` al unirse el PR 1.
   Tiene **un conflicto en `src/videoia/cli.py`** (los dos agregan un comando). Pulsa `Resolve conflicts` y
   **conserva las dos partes** (quita solo las líneas `<<<<<<<`, `=======`, `>>>>>>>`), `Mark as resolved`,
   `Commit merge` y luego `Merge pull request`. (Probé esta unión completa: quedan 24 pruebas del editor y 11
   del avatar en verde.) Si prefieres no resolverlo tú, pídeselo al hilo del PR 2.

## 2. Una sola vez: preparar el proyecto

```powershell
git clone https://github.com/panamiguell/agent-ia-create-edit-videos
cd agent-ia-create-edit-videos
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-opcional.txt
pip install -e .
python -m videoia doctor
```

`requirements-opcional.txt` instala la voz por defecto (Edge, voz Jorge): suena natural, **necesita internet** y envía
el texto del guion a Microsoft. Ya **no hace falta** `instalar-voz`; Piper queda como respaldo offline (ver `docs/voces.md`).

Si `Activate.ps1` dice que los scripts están deshabilitados: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
y repite. El avatar no necesita instalar nada más (usa numpy, Pillow y PyYAML, que ya vienen en `requirements.txt`).
Ejecuta siempre los comandos desde la carpeta del proyecto (`agent-ia-create-edit-videos`), con el entorno activado.

## 3. Primera prueba con el avatar

```powershell
# a) Video de prueba con la voz Jorge (el guion de ejemplo ya viene en el repo; requiere internet)
python -m videoia crear guiones/primer-empleo-datos.yml

# b) Ver el avatar (borrador, ~1 min): avatar\out\miguel_hoja.png
python -m avatar sheet --ss 1 --size 270x320

# c) Ponerlo en el video. La primera vez prepara las poses (5-10 min en tu PC; solo esa vez, queda en caché)
python -m avatar overlay salidas/primer-empleo-datos.mp4
```

Resultado: `salidas\primer-empleo-datos_avatar.mp4`. Segunda vez en adelante: ~10-30 s por video.
Para que la primera vez sea más corta usa `--size 360x440` (menos detalle) y úsalo siempre igual,
porque cada tamaño guarda su propia caché.

Ajustes: `--pos abajo-izquierda|arriba-derecha|arriba-izquierda`, `--ancho 0.4` (fracción del ancho del video),
`--margen-v 300` (subirlo para que no tape los subtítulos), `--out ruta.mp4`.

## 4. El flujo diario

```powershell
python -m videoia noticias actualizar
python -m videoia noticias listar                    # elige un id
python -m videoia noticias guion <id>                # crea guiones/borradores/<id>.yml (rellena los [REVISAR])
python -m videoia crear guiones/borradores/<id>.yml
python -m avatar overlay salidas/<id>.mp4
```

Con una grabación tuya: `python -m videoia editar entrada/grabacion.mp4` y luego
`python -m avatar overlay salidas/grabacion-editado.mp4` (tu voz real mueve la boca del avatar).

## Qué falta (para decidirlo después de la prueba)

- Hoy el avatar es un paso aparte; falta una bandera `--avatar` dentro de `videoia crear` (cambia archivos del
  editor, por eso va en otro PR cuando estén unidos).
- Subtítulos y avatar comparten la parte baja: si se pisan, sube el avatar con `--margen-v` o los subtítulos con
  `subtitulos.margen_inferior` en `config/default.yml`.
- Hoy la boca sigue el volumen, no los fonemas; con la voz Jorge se ve bien, y se puede refinar.
- El saco morado se separa de los fondos con un contorno claro (`render.outline_color` en tu perfil).
