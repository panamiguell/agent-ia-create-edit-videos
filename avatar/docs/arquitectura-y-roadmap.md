# Arquitectura, costos y roadmap del avatar

## Decisiones

- **Estilo vóxel:** pedido por Miguel para que sea fácil y barato de renderizar en un PC de 12 GB de RAM sin GPU.
  Una imagen de 540x640 tarda ~17 s en CPU con cubos de 0.022 (~7 s con 0.036); el banco de poses se hace una vez y se cachea.
- **Todo en Python con numpy:** sin Blender, sin motores 3D, sin modelos de IA ni descargas de terceros.
- **Perfil = datos, no código:** digitalizar a alguien es editar un YAML; el motor no cambia.
- **Habla por energía del audio:** sin reconocimiento de fonemas (no depende de binarios externos). La boca
  alterna 5 formas según el volumen; suficiente para estilo bloques.
- **La voz** viene de fuera (voz sintética, otro hilo del proyecto): el avatar solo consume un audio.

## Costos (CPU de laptop, 4 núcleos)

| Tarea | Tiempo aprox. |
|---|---|
| Banco de poses 540x640 (una vez por perfil/tamaño), cubos 0.022 | ~5 min |
| Video de 60 s a 30 fps (composición + ffmpeg) | ~30–60 s |
| Hoja de poses para revisar el parecido (360x440) | ~30 s |

## Roadmap

1. **MVP (hecho):** perfil YAML, avatar vóxel de Miguel, boca por audio, parpadeo, giro de cabeza, WebM con
   alfa, `from-photo` básico, pruebas.
2. Parecido: afinar con las fotos de referencia (peinado degradado, nariz, mandíbula); variante con gafas.
3. Integración con el editor: `python -m avatar overlay` (hecho, paso aparte). Falta `videoia crear --avatar` y evitar choques con subtítulos.
4. Fonemas reales (p. ej. alineación forzada con una librería conocida y fijada) para una boca más precisa.
5. Más expresiones (cejas, sorpresa, énfasis) disparadas por marcas en el guion.
6. Cuerpo con brazos/gestos simples y cambio de ropa por perfil.
