# Roadmap

Primero un MVP que saque videos, luego mejoras por iteraciones pequeñas.

## Hecho — MVP (v0.1)

- [x] `crear`: guion YAML → video 1080×1920, voz, 5 tipos de tarjeta, subtítulos con palabra resaltada, barra de progreso.
- [x] `editar`: corte de silencios, reencuadre 9:16, zoom alterno, audio normalizado, subtítulos remapeados.
- [x] `noticias`: extractor de noticias de IA y datos (RSS/Atom, sin tokens) → borrador de guion con fuente y fecha.
- [x] Caché de voz, `--previa`, `doctor`, pruebas automáticas, configuración en YAML.
- Limitación conocida: sin voz real todavía (solo `silencio`; `pyttsx3` sin probar en Windows).

## Siguiente (v0.2) — que suene y se vea bien

- [ ] Voz buena: decidir entre voz propia, clonada o sintética (Piper u otra) y dejarla como proveedor.
- [ ] Transcripción probada en la PC de Miguel (`--transcribir`) y tiempos por palabra reales.
- [ ] Música de fondo con bajada automática bajo la voz (ducking).
- [ ] Movimiento en las escenas (entrada de texto, zoom lento) sin encarecer el render.
- [ ] Plantillas de guion por tipo de video: tutorial, mito vs realidad, "aprende X en 60 s".

## Después (v0.3+)

- [ ] **Avatar 3D de Miguel** acompañando los videos (hilo aparte, carpeta `avatar/`): se integra como
      una capa (clip con transparencia) sobre las escenas de `crear` y sobre `editar`.
- [ ] Cortes por muletillas ("eh", "mmm") y marcar tomas repetidas usando la transcripción.
- [ ] B-roll: imágenes/clips de IA por escena, con presupuesto mensual explícito.
- [ ] Noticias: correr `actualizar` a diario (tarea programada de Windows), probar y ajustar las URLs de los feeds, fuentes en español.
- [ ] Lote: varios guiones de una vez; calendario de publicación; plantilla de descripción y hashtags.
- [ ] Medir qué funciona (retención por video) y retroalimentar los guiones.

## Preguntas abiertas para Miguel

Se asumió lo de entre paréntesis hasta que responda; todo cambia con una línea de configuración.

1. Equipo/GPU y RAM (se asume: sin GPU).
2. Presupuesto mensual en voces o video con IA (se asume: 0).
3. Voz: ¿tuya, clonada o sintética? (se asume: sintética).
4. Estilo del avatar: ¿caricatura o personaje de videojuego? (se asume: caricatura).
5. Primer tema y nivel (se asume: primer empleo en datos, principiantes).
6. Un video tuyo de 1–2 min hablando a cámara, en vertical, para afinar los cortes.
