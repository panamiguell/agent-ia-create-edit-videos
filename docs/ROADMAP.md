# Roadmap

Primero un MVP que saque videos, luego mejoras por iteraciones pequeñas.

## Hecho — MVP (v0.1)

- [x] `crear`: guion YAML → video 1080×1920, voz, 5 tipos de tarjeta, subtítulos con palabra resaltada, barra de progreso.
- [x] `editar`: corte de silencios, reencuadre 9:16, zoom alterno, audio normalizado, subtítulos remapeados.
- [x] `noticias`: extractor de noticias de IA y datos (RSS/Atom, sin tokens) → borrador de guion con fuente y fecha.
- [x] Caché de voz, `--previa`, `doctor`, pruebas automáticas, configuración en YAML.
- [x] Voz sintética gratuita: Edge (Jorge) por defecto y Piper offline de respaldo (SHA-256 fijado).
- [x] `editar` probado con una grabación real de Miguel (1080×1920, 59 fps, 2:22): memoria constante.
- Limitación conocida: los tiempos de las palabras en los subtítulos de `crear` se estiman, no se miden.

## Siguiente (v0.2) — que suene y se vea bien

- [ ] Subtítulos con tiempos reales de palabra (Edge `WordBoundary` / Piper `include_alignments`) en lugar de estimados.
- [ ] Kokoro como proveedor offline más natural (muestras ya probadas).
- [ ] Acelerar `editar` (hoy ~2× la duración del video en CPU).
- [ ] Extractor de noticias de IA y datos desde fuentes confiables (hilo aparte, parte de la rama del PR #1).
- [ ] Transcripción probada en la PC de Miguel (`--transcribir`) y tiempos por palabra reales.
- [ ] Música de fondo con bajada automática bajo la voz (ducking).
- [x] Movimiento en las escenas sin encarecer el render: motor `animado` (docs/escenas.md), ~0,5 s de render por segundo de video.
- [x] Más escenas: flujo, línea de tiempo, comparación, cita, tabla y capas 3D; 18 iconos de pixeles y 8 figuras de cubos; el fondo, la banda y las transiciones varían según el título del video.
- [ ] Más escenas: mapa de ideas, ranking, antes/después con imagen, objetos 3D propios (reutilizables).
- [x] Avatar como capa dentro del motor animado (`config: {avatar: {activo: true}}`, docs/escenas.md#avatar).
- [ ] Plantillas de guion por tipo de video: tutorial, mito vs realidad, "aprende X en 60 s".

## Después (v0.3+)

- [ ] **Avatar 3D de Miguel** acompañando los videos (hilo aparte, carpeta `avatar/`): se integra como
      una capa (clip con transparencia) sobre las escenas de `crear` y sobre `editar`.
- [ ] Cortes por muletillas ("eh", "mmm") y marcar tomas repetidas usando la transcripción.
- [ ] B-roll: imágenes/clips de IA por escena, con presupuesto mensual explícito.
- [ ] Noticias: correr `actualizar` a diario (tarea programada de Windows), probar y ajustar las URLs de los feeds, fuentes en español.
- [ ] Lote: varios guiones de una vez; calendario de publicación; plantilla de descripción y hashtags.
- [ ] Medir qué funciona (retención por video) y retroalimentar los guiones.

## Decisiones de Miguel (2026-12-23)

1. **Equipo:** 12 GB de RAM, sin GPU. Pronto un Mac (M, 24 o 32 GB): todo debe funcionar igual en Windows y Mac.
2. **Presupuesto:** lo mínimo posible mientras el proyecto no genere ingresos → solo herramientas gratis y locales.
3. **Voz:** sintética (él, pero virtual). Piper le sonó robótica; eligió Edge `es-MX-JorgeNeural` (envía el texto a Microsoft). Piper queda de respaldo offline.
4. **Avatar:** lo más fácil de renderizar, estilo cuadrícula/cuadritos (voxel o pixel art). Va en `avatar/`.
5. **Primer video:** principiantes, consejos para empezar en datos; iterar sobre ese video.
   Idea futura: un Python que extraiga noticias de IA y datos de fuentes confiables para tener siempre temas.
6. Video de prueba recibido (vertical, 2:22): usado para afinar `editar`. Es personal y no está en el repo.
