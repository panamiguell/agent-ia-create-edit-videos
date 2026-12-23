# Voces

Configura `voz.proveedor` en `config/default.yml` o en el `config:` de un guion.

| Proveedor | Costo | Calidad | Estado |
|---|---|---|---|
| `silencio` | 0 | sin voz (pista muda de duración estimada) | probado; sirve para revisar ritmo y subtítulos |
| `pyttsx3` | 0 | voces del sistema (Windows SAPI5), robóticas | implementado, **sin probar en Windows** |
| `espeak` | 0 | muy robótica (Linux/mac) | implementado, sin probar |
| `audio:` por escena | 0 | la tuya | probado; grabas tú o usas una voz generada fuera |

`python -m videoia voces` lista las voces de Windows. Para español necesitas instalar una voz en
Configuración → Hora e idioma → Voz. Pon parte del nombre en `voz.voz` (ej. `"Sabina"`).

La narración se cachea en `.cache/tts/` por texto+voz: si solo cambias una escena, solo esa se vuelve a sintetizar.

## Para algo realmente bueno (siguiente iteración)

Pendiente de que Miguel decida entre: voz suya grabada, voz clonada de la suya, o sintética de calidad.
Candidatas, todas detrás de la misma interfaz (`tts.py`): Piper (offline y gratis), una API de pago
(ElevenLabs, OpenAI TTS) o un modelo local de clonación. Cualquier clonación solo con la voz de Miguel
o de alguien que lo autorice por escrito.
