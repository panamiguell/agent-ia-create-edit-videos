# Voces

Configura `voz.proveedor` en `config/default.yml` o en el `config:` de un guion.
Por defecto es `auto`: Edge si está instalado; si no, Piper; si no, video mudo con un aviso.

## Por defecto: Edge, voz `es-MX-JorgeNeural` (elegida por Miguel)

Voz neuronal natural de Microsoft Edge, gratis y sin cuenta. Se usa con la librería `edge-tts` (versión fija).

```
pip install -r requirements-opcional.txt     # instala edge-tts y piper-tts
```

**Compromisos que hay que conocer:**
- **Envía el texto de cada escena a Microsoft** (solo el texto del guion, que se va a publicar; nunca tus grabaciones).
- **Necesita internet.** Sin conexión da un error claro con la alternativa.
- **Es un servicio no oficial:** Microsoft podría cambiarlo o bloquearlo. Por eso Piper queda como respaldo.
- La narración se cachea en `.cache/tts/`: una escena que no cambia no vuelve a enviarse.

Cambiar de voz: `voz.edge` en `config/default.yml` (o en el `config:` de un guion). Voces en español para probar:
`es-CO-GonzaloNeural`, `es-CO-SalomeNeural`, `es-MX-DaliaNeural`, `es-MX-JorgeNeural`. Ritmo: `voz.ritmo_edge` (por defecto `"+25%"`, o sea 1,25x, porque a 1,0x se sentía lenta; `"+0%"` es el normal, `"-10%"` más lenta). Se puede cambiar solo en un guion con `config: {voz: {ritmo_edge: "+15%"}}`.

## Respaldo offline: Piper

Más robótica, pero 100 % local y sin internet. Elige con `voz.proveedor: piper`.

```
python -m videoia instalar-voz               # descarga es_MX-ald-medium (~63 MB, una vez)
```

La descarga viene de `huggingface.co/rhasspy/piper-voices` y se **verifica con SHA-256 fijado
en el código** (`tts.py`). Ajustes: `voz.ritmo` (1.1 por defecto) y `voz.piper`.
Para otra voz de Piper: añade su ruta y sus SHA-256 en `VOCES_PIPER` de `tts.py`.

## Candidata offline si se quiere algo más natural sin internet: Kokoro

Modelo de 92 MB (`kokoro-onnx==0.6.1`, voces `ef_dora`, `em_alex`, `em_santa`), ~2 s por cada 11 s de audio sin GPU.
Probado como muestra pero **no integrado** como proveedor.

## Otros proveedores

| Proveedor | Costo | Calidad | Estado |
|---|---|---|---|
| `edge` | 0 | muy natural; envía el texto a Microsoft | probado (Linux), por defecto |
| `piper` | 0 | robótica, offline | probado (Linux) |
| `silencio` | 0 | pista muda de duración estimada; sirve para revisar ritmo | probado |
| `pyttsx3` | 0 | voces de Windows, robóticas | sin probar en Windows |
| `espeak` | 0 | muy robótica | sin probar |
| `audio:` por escena | 0 | un .wav tuyo o generado fuera | probado |

La narración se cachea en `.cache/tts/` por texto+voz+ritmo: si solo cambias una escena, solo esa se vuelve a sintetizar.

## Decisión de Miguel

Voz **sintética** (él, pero virtual). Piper le sonó muy robótica; de 11 muestras eligió **Jorge (Edge, mexicano)**
sabiendo que envía el texto a Microsoft y no es un servicio oficial. Una voz clonada queda descartada por ahora.
Regla: clonar únicamente la voz de Miguel o la de alguien que lo autorice por escrito.
