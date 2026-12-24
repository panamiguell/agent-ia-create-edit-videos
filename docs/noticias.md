# Noticias de IA y datos (sin tokens)

`python -m videoia noticias …` lee los feeds RSS/Atom de fuentes confiables, guarda lo nuevo y te
dice de qué hacer un video. **No usa IA ni gasta tokens**: solo Python estándar (cero dependencias nuevas).
Cada noticia conserva **fuente, enlace y fecha**, y el video final las muestra.

## Flujo (3 comandos + el guion)

```powershell
python -m videoia noticias actualizar      # descarga las fuentes (segundos; repetir es barato)
python -m videoia noticias listar          # top 10 por puntaje; -n 20, --categoria ia|datos
python -m videoia noticias guion 3e03fffa  # crea guiones/borradores/3e03fffa.yml
```

1. En `listar` elige una noticia por su id (8 caracteres; basta el principio).
2. `guion` crea un borrador con el motor animado ([escenas.md](escenas.md)) y la estructura para principiantes:
   gancho → qué pasó (flujo) → lo que dice la fuente (cita) → ¿hype o realidad? → qué hago yo → fuente. `--motor estatico` da tarjetas fijas.
   Lo que debes escribir está marcado `[REVISAR]`; **`crear` se niega a renderizar mientras quede la marca**,
   así no se publica un borrador por error. La escena final (fuente y fecha) ya viene lista.
3. Para el texto gastando pocos tokens: `python -m videoia noticias ficha <id>` imprime una ficha de ~60 palabras
   (título, fuente, fecha, enlace, resumen). Pégala a la IA con el prompt de [flujo-con-ia.md](flujo-con-ia.md),
   o reescribe tú los `[REVISAR]`.
4. `python -m videoia crear guiones/borradores/<id>.yml`. Además del video se crea
   `salidas/<id>-descripcion.txt` con la fuente y el enlace, listo para pegar en la descripción.

Otros: `noticias descartar <id>` (la oculta), `noticias listar --usadas`, `noticias fuentes`
y `noticias fuentes --probar` (revisa que cada feed responda y cuántas entradas trae).

## Qué es "confiable"

Las fuentes están en `config/fuentes.yml`, tú decides cuáles. Tres tipos:

- **primaria**: quien hace el anuncio (OpenAI, DeepMind, Hugging Face, Databricks…). Es la mejor fuente
  de *qué anunciaron*, pero se promociona a sí misma: no repitas sus afirmaciones de rendimiento como hechos.
- **prensa**: medios independientes (MIT Technology Review, The Verge…). Contrastan a las primarias.
- **educativa**: divulgación y tutoriales (KDnuggets).

Solo se aceptan feeds `https` y enlaces `http(s)`. El XML con `DOCTYPE`/`ENTITY` se rechaza (ataque de expansión
de entidades), la respuesta máxima es 3 MB y no se ejecuta nada del contenido descargado. Un feed que falla no
detiene a los demás; el error se muestra y queda en el banco.

## Cómo se ordena

`puntaje = peso de la fuente × frescura × (1 + 0,5 por cada OTRA fuente que cuenta lo mismo) + palabras clave`

- **Frescura**: pierde la mitad cada 48 h (`vida_media_horas`); se ignora lo más viejo de 7 días.
- **Cobertura**: si una primaria y un medio independiente cubren la misma historia (títulos parecidos), sube.
  Es la señal barata de que no es un rumor de una sola fuente. En `listar` aparece como `+N fuentes`.
- **Repetidos**: se detectan por enlace (sin `utm_*` ni rastreadores) y por título.
- Blogs generales (`filtrar: true`, p. ej. NVIDIA, Ars Technica) solo guardan lo que menciona una palabra de `palabras_clave`.

## Dónde se guarda

`noticias/banco.json` (en `.gitignore`: es tuyo y se rehace con `actualizar`). Usa `ETag`/`Last-Modified`, así que
volver a actualizar casi no descarga nada.

## Límites conocidos

- Los feeds vienen en inglés: el borrador lo avisa y hay que explicarlo en español sencillo. Agregar fuentes en
  español es añadir una línea a `fuentes.yml`.
- Anthropic no ofrece feed RSS oficial, por eso no está; si lo publica, se agrega en una línea.
- Las URLs de los feeds se escribieron de memoria y **no se pudieron probar desde el entorno de desarrollo**
  (sin salida a esos sitios). En tu PC corre primero `noticias fuentes --probar` y desactiva (`activa: false`) o
  corrige las que fallen.
- El resumen es el que publica la fuente (recortado a 500 caracteres); no hay lectura del artículo completo.
  Antes de afirmar algo en un video, abre el enlace.
- Pendiente (ver ROADMAP): ejecutarlo a diario de forma automática y generar varios borradores de una vez.
