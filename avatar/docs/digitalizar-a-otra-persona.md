# Digitalizar a otra persona

Cuesta ~10 minutos y ningún token si sigues esta receta. Pide permiso a la persona antes de crear su avatar.

## 1. Fotos (quedan en tu computador)

Ideal: 1 de frente, 2 de perfil y 1 a tres cuartos, con luz pareja, sin gorra ni gafas y cara neutra.
Guárdalas en `avatar/_private/<nombre>/` (carpeta ignorada por git). No las subas al repo ni a servicios externos.

## 2. Perfil inicial automático (opcional)

```bash
python -m avatar from-photo --photo avatar/_private/ana/frente.jpg --name ana
# si no tienes OpenCV, indica la cara en píxeles: --face x,y,w,h
```

Estima tono de piel, color de pelo y ancho de cara y escribe `avatar/profiles/ana.yaml`.
(Detección automática de cara: `pip install opencv-python-headless==4.10.0.84`, opcional.)

Sin foto: copia `profiles/_template.yaml` a `profiles/ana.yaml`.

## 3. Afinar a mano (el 80 % del parecido)

Abre el YAML y mira las fotos. Cambia solo lo que difiera (ver [perfil-referencia.md](perfil-referencia.md)):
forma de cabeza (`head`), color de ojos, grosor/inclinación de cejas, nariz, estilo de pelo (`short_messy`,
`buzz`, `bald`), barba (`facial_hair.stubble`), gafas (`glasses.enabled`), aretes (`ears.earring`), color de ropa.

```bash
python -m avatar sheet --profile ana --ss 1 --size 270x320   # borrador en ~5 s
```

Itera hasta que se parezca; luego `python -m avatar talk --profile ana --audio voz.wav`.

## Trucos

- Los colores se leen mejor con luz pareja; si la foto salió muy clara/oscura, corrige `skin.tone` a ojo.
- `render.voxel_size` (por defecto 0.022): más pequeño (0.018) = más detalle y más costo; más grande (0.036) = bloques grandes.
- Si algo no se parece, cambia un valor a la vez y vuelve a correr `sheet`.
