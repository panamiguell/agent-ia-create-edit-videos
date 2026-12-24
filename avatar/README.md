# Avatar 3D en Python

Un personaje 3D de bloques (estilo vóxel) que se parece a una persona real, se genera **solo con Python**
y habla moviendo la boca según un audio. Sin GPU, sin servicios externos y sin descargar código de terceros.

- **Barato de renderizar:** todo el banco de poses (15 bocas/giros + 3 parpadeos) sale en ~5 min en una laptop
  sin GPU y queda en caché; cada video después solo pega imágenes (segundos).
- **Barato de mantener (tokens):** una persona = un archivo `profiles/<nombre>.yaml`. Hacer un video nuevo = un
  comando con un audio. No hace falta que ningún modelo "dibuje" nada.
- **Seguro:** dependencias mínimas y con versión fija (`requirements.txt`: numpy, Pillow, PyYAML) + `ffmpeg`
  del sistema. Las fotos nunca se suben ni se guardan en el repo.

## Uso rápido

```bash
pip install -r avatar/requirements.txt      # una vez (ffmpeg se instala aparte)
python -m avatar sheet                      # hoja de poses para revisar el parecido
python -m avatar render --mouth 0.6 --yaw 15
python -m avatar talk --audio voz.wav       # video del avatar hablando (WebM con fondo transparente)
python -m avatar talk --audio voz.mp3 --bg "#1B2340"   # MP4 con fondo de color
python -m avatar talk --seconds 6           # demo sin audio (habla sintética)
python -m avatar overlay salidas/video.mp4  # avatar hablando sobre un video (de videoia crear/editar)
```

Los resultados caen en `avatar/out/` (ignorado por git). `--size 1080x1280 --ss 2` para calidad final,
`--ss 1` para borrador rápido.

## Cómo funciona (en corto)

1. `profile.py` lee el YAML (proporciones, colores, rasgos) y valida claves/colores.
2. `scene.py` convierte el perfil en formas 3D (campos de distancia, SDF): cabeza, ojos, pelo, cejas, ropa, aro…
3. `voxel.py` las "voxeliza" a cubitos de `render.voxel_size` y los renderiza con rayos en numpy
   (cabeza y cuerpo rígidos: al girar la cabeza giran los cubos). `render.py` es el modo `smooth` opcional.
4. `animate.py` arma el banco de sprites (5 formas de boca × 3 giros de cabeza + parpadeo), lo guarda en
   `avatar/cache/` y compone los cuadros: la boca sale de la energía del audio, con parpadeos y balanceo
   deterministas. `ffmpeg` codifica el video.
5. `photo.py` + `cli.py`: sugerir un perfil desde una foto y la línea de comandos.

## Usarlo en un video del editor

Ver [docs/usar-en-videos.md](docs/usar-en-videos.md) (pasos desde cero en Windows).

## Digitalizar a otra persona

Ver [docs/digitalizar-a-otra-persona.md](docs/digitalizar-a-otra-persona.md).

## Documentación

- [docs/usar-en-videos.md](docs/usar-en-videos.md): conectar el avatar al editor, primera prueba en Windows.
- [docs/digitalizar-a-otra-persona.md](docs/digitalizar-a-otra-persona.md): crear un perfil nuevo (con o sin foto).
- [docs/perfil-referencia.md](docs/perfil-referencia.md): todos los campos del YAML.
- [docs/arquitectura-y-roadmap.md](docs/arquitectura-y-roadmap.md): decisiones, costos y próximas mejoras.

## Pruebas

```bash
python -m unittest discover -s avatar/tests -t .
```

## Privacidad

Las fotos de referencia son personales: se guardan fuera del repo (`avatar/_private/` está en `.gitignore`).
El perfil solo contiene números y colores.
