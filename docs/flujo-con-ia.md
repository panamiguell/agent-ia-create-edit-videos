# Flujo con IA y economía de tokens

Principio: **la IA solo escribe el guion; Python hace el resto.** Un video nuevo cuesta un guion
(~400–800 tokens de salida) y un comando. Nada de "agentes" corriendo por cada video.

## Receta de un video nuevo

1. Pide el guion con el prompt de abajo (puede ser un modelo barato; no necesitas el más grande).
2. Pégalo en `guiones/<nombre>.yml`.
3. `python -m videoia crear guiones/<nombre>.yml --previa` para ver las imágenes (gratis, segundos).
4. `python -m videoia crear guiones/<nombre>.yml` para el video.
5. Si quieres tu cara: grábate y `python -m videoia editar entrada/<archivo>.mp4`.

## Prompt para el guion

> Escribe un guion de TikTok de 45 s en español para principiantes sobre: **<TEMA>**.
> Devuélvelo SOLO como YAML con este formato, sin explicación:
> `titulo`, y `escenas` (8–10) con `texto` (1–2 frases cortas, tono cercano, gancho en la
> primera, cierre con una sola acción) y `tarjeta` con `tipo` uno de `titulo|stat|lista|codigo`
> (`titulo`: texto; `stat`: valor, texto; `lista`: texto, items; `codigo`: texto en bloque `|`).
> Usa SOLO datos verificables; si no estás seguro de una cifra, no la pongas.

Ejemplo del resultado: `guiones/primer-empleo-datos.yml`. Para videos con movimiento (chat, gráficos, código)
usa el prompt de [escenas.md](escenas.md#pedirle-un-guion-a-una-ia-pocos-tokens).

## ¿Y los agentes?

Montar varios agentes (uno para ideas, otro para diálogos, otro para el video) multiplica el costo
por cada video. Aquí el "agente de video" es el código del repo, que no gasta tokens. Solo vale la
pena un agente para el **guion**, y una sola llamada alcanza. Cuando haya volumen, la siguiente
optimización es un script que pida varios guiones de una vez (lote) y los guarde en `guiones/`.

## Reglas para gastar poco

- Reutiliza la caché (`.cache/tts`): editar una escena no re-sintetiza las demás.
- Revisa con `--previa` antes de renderizar.
- Si falta una función, se agrega **una vez** al paquete y se documenta; no se regenera código por video.
- Para pedir cambios a Claude en este repo, dile el archivo y el cambio; `CLAUDE.md` ya tiene las reglas.
