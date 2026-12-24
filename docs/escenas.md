# Escenas animadas (motor `animado`)

Videos con movimiento al estilo TikTok: títulos en bloques, chat que se escribe solo, gráficos que
crecen, código que se teclea, transiciones con desenfoque y subtítulos palabra por palabra.
Todo es Python (Pillow + numpy + ffmpeg): **no gasta tokens por video** y corre en un PC sin GPU
(un video de ~1 min tarda ~30 s de render en 4 núcleos).

## Cómo se activa

En el guion, una línea:

```yaml
config:
  motor: animado
```

Los guiones que no la ponen siguen saliendo con el motor estático (imágenes fijas). Para que todos
salgan animados, cambia `motor: animado` en `config/default.yml`. Los tipos `titulo`, `stat`, `lista`,
`codigo` e `imagen` tienen los **mismos campos** en los dos motores, así que un guion viejo solo necesita
esa línea. Ejemplo completo: `guiones/muestra-animada.yml`.

```powershell
python -m videoia crear guiones/muestra-animada.yml --previa   # un PNG por escena, en segundos
python -m videoia crear guiones/muestra-animada.yml            # el video
```

## Texto con énfasis (en cualquier título)

| Escribes | Se ve |
|---|---|
| `*PROYECTO*` | bloque oscuro con letras blancas |
| `_MUÉSTRALO_` | subrayado de color |

La puntuación va **dentro** de la marca: `*¿MITO O REALIDAD?*`. Los títulos se ponen en mayúsculas solos
y se achican hasta caber (máximo 4 líneas).

## Escenas

Todas aceptan además `etiqueta: "Texto corto"` (cartelito rojo sobre el área de objetos, como "Copia este
mensaje" o "Datos de ejemplo"). Cada escena dura lo que dura su narración y su animación se reparte en ese tiempo.

| `tipo` | Campos | Qué hace |
|---|---|---|
| `titulo` | `texto`, `cubos` (`escalera`/`piramide`/`torre`/`ninguno`) | Gancho o cierre: título enorme y cubos que se arman |
| `stat` | `valor`, `texto` | Número que cuenta hacia arriba (`"85%"`, `"1.200"`, `"$3,5M"`); con `%` dibuja una barra de medida |
| `lista` | `texto`, `items`, `marcas` (opcional: `si`/`no` por ítem) | Tarjetas que entran una a una, numeradas o con ✓/✗ |
| `chat` | `texto`, `mensaje`, `resaltar` (frases), `modelo` | Cuadro de chat; el mensaje se escribe solo y se marcan las frases |
| `codigo` | `titulo`, `texto` (bloque `\|`) | Ventana de código que se teclea, con colores para SQL y Python |
| `barras` | `titulo`, `datos` (`{nombre: valor}`), `unidad` | Barras horizontales que crecen; la mayor se resalta |
| `mito` | `texto`, `mito`, `realidad` | Dos tarjetas: MITO (rojo) y, a media escena, REALIDAD (verde) |
| `imagen` | `texto`, `ruta` | Captura o gráfico tuyo en un marco con zoom lento |
| *(sin tarjeta)* | — | Banda de color y cubos flotando (la primera escena usa el título del video) |

## Lo que pone el motor solo

Rejilla de fondo con la cámara deslizándose, banda de color que rota por escena, transición con
desenfoque de movimiento, subtítulos en cajitas (la palabra que se dice en el color de la escena),
marca `@tu_canal` y barra de progreso. Todo se ajusta en `config/default.yml` → `animado:` (colores, velocidad
de cámara, duración de la transición); las fuentes están en `assets/fuentes/`.

## Avatar

El avatar de bloques (carpeta `avatar/`) puede salir como capa dentro del video: abajo, debajo de los
subtítulos, con la boca siguiendo la voz del propio video, parpadeo y giros suaves.

```yaml
config:
  avatar: {activo: true}      # opcional: perfil, pos (abajo-centro|abajo-izquierda|abajo-derecha), ancho
escenas:
  - texto: "Esta escena necesita todo el espacio."
    avatar: false             # el avatar baja y vuelve en la escena siguiente
```

Los valores por defecto están en `config/default.yml` → `avatar:`. La primera vez se preparan los sprites
(unos minutos, una sola vez; quedan en `avatar/cache`, que no va a git). Ejemplo: `guiones/muestra-avatar.yml`.
`--previa` no dibuja el avatar (no hay audio todavía). Un perfil nuevo = un `.yaml` (ver avatar/docs).

## Agregar una escena nueva (una vez, no por video)

1. En `src/videoia/animado/escenas.py`, crea una clase que herede de `Escena`: `preparar()` dibuja lo
   caro una sola vez (sprites cacheados) y `dibujar(img, t)` solo pega según el tiempo `t`.
2. Regístrala en `REGISTRO` y agrega su nombre en `TIPOS_ANIMADOS` de `guion.py`.
3. Documenta sus campos en la tabla de arriba y prueba con `--previa`.

Reglas para que siga siendo liviano: sprites con `lru_cache`, nada de recalcular texto por cuadro,
y usar `E.salida`/`E.rebote` (en `estilo.py`) para el movimiento.

## Pedirle un guion a una IA (pocos tokens)

> Escribe un guion de TikTok de 45 s en español sobre **<TEMA>** como YAML (sin explicación). Empieza con
> `config: {motor: animado}`. 8–10 escenas con `texto` (1–2 frases, gancho primero, cierre con una acción) y
> `tarjeta` con `tipo` entre `titulo|mito|chat|codigo|barras|stat|lista` (campos en docs/escenas.md; usa
> `*palabra*` para resaltar). Solo datos verificables; si una cifra es de ejemplo, ponle `etiqueta: "Datos de ejemplo"`.

Cada guion cuesta unos cientos de tokens; los más caros (objetos nuevos y muy específicos, como un mueble
en 3D) se programan **una vez** como escena y se reutilizan.

## Limitaciones actuales

- Los tiempos de cada palabra en los subtítulos siguen siendo estimados (ver ROADMAP: tiempos reales de Edge).
- Solo vertical 1080×1920.
- Objetos 3D: por ahora solo cubos isométricos (mismo estilo "bloque" del avatar).
- El avatar va fijo abajo (no se mueve por la pantalla ni señala objetos).
