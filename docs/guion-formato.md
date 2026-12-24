# Formato del guion

Un guion es un `.yml` en `guiones/`. Crea uno con `python -m videoia nuevo mi-video`.

```yaml
titulo: "3 cosas para tu primer empleo en datos"
config:                      # opcional: sobrescribe config/default.yml solo aquí
  marca: "@mi_canal"
  voz: {proveedor: pyttsx3, voz: "Sabina"}
escenas:
  - texto: "Lo que dice la voz en esta escena."
    tarjeta: {tipo: titulo, texto: "LO QUE SE VE"}
  - "Atajo: una escena que es solo texto (sin tarjeta)."
  - texto: "Con una narración ya grabada."
    audio: audios/escena3.wav        # sustituye a la voz sintética
```

Cada escena dura lo que dura su voz (+ una pausa corta). Cambia de fondo en cada escena:
eso da el ritmo de "corte" típico de TikTok. Recomendación: 2–5 s por escena, 6–12 escenas,
gancho en la primera.

`fuente: {nombre, url, fecha}` (opcional, la llena `noticias guion`): si existe, `crear` escribe
`salidas/<nombre>-descripcion.txt` con la fuente y el enlace. Una escena con la marca `[REVISAR]` impide crear el video.

## Tarjetas

| `tipo` | Campos | Uso |
|---|---|---|
| `titulo` | `texto` | gancho, cierre, frase clave |
| `stat` | `valor`, `texto` | un número grande con su etiqueta |
| `lista` | `texto` (título), `items` | pasos o puntos numerados |
| `codigo` | `texto` (bloque) | SQL/Python en una ventana de código |
| `imagen` | `ruta`, `texto` (opcional) | captura o gráfico tuyo (ruta relativa al guion) |

La primera escena sin tarjeta muestra el título del video; las demás, solo el fondo y los subtítulos.

## Escenas animadas

Con `config: {motor: animado}` las mismas tarjetas se mueven y hay tipos nuevos (`chat`, `barras`, `mito`).
Guía completa: [escenas.md](escenas.md).

## Salidas

`salidas/<nombre>.mp4` y `salidas/<nombre>-portada.png`. Con `--previa` solo se generan las
imágenes de las escenas (segundos), útil para revisar el diseño antes de renderizar.

Los subtítulos tienen 3 palabras por bloque con la palabra activa resaltada. Los tiempos por palabra
se **estiman** según la longitud de cada palabra; es suficiente para el MVP. Más precisión: ver ROADMAP.
