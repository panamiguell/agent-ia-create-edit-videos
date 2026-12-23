# Referencia del perfil YAML

Todo lo que no pongas toma el valor por defecto (`avatar/profile.py → DEFAULTS`). Una clave desconocida da error.
`1.0` = promedio. Colores `"#RRGGBB"`.

| Bloque | Campos |
|---|---|
| (raíz) | `name`, `seed` (semilla de los mechones de pelo) |
| `head` | `width`, `height`, `depth`, `jaw_width`, `chin` (-1 corto..+1 largo), `cheeks` |
| `skin` | `tone`, `blush` (rubor 0..1), `shadow_tint` |
| `eyes` | `size`, `spacing`, `height`, `tilt` (grados), `openness` (0..1), `iris_color`, `iris_size` |
| `brows` | `color`, `thickness`, `length`, `height`, `tilt` |
| `nose` | `size`, `width`, `length` |
| `mouth` | `width`, `height`, `lip_color`, `default_smile`, `teeth` |
| `ears` | `size`, `earring` (`none`/`left`/`right`/`both`) |
| `hair` | `style` (`short_messy`/`buzz`/`bald`), `color`, `height`, `tufts`, `sideburns` |
| `facial_hair` | `stubble` (0..1), `color` |
| `glasses` | `enabled`, `color`, `width`, `height` |
| `render` | `style` (`voxel`/`smooth`), `voxel_size`, `outline_color` (contorno de la silueta), `outline_width` (px) |
| `body` | `shoulder_width`, `neck`, `shirt_color`, `shirt_style` (`hoodie`/`tshirt`), `print` (`none`/`robot`/`bars`, estampado de pixel-art en el pecho), `print_color` |

"Izquierda" en `earring` es la izquierda de la persona (a la derecha de la imagen de frente).
