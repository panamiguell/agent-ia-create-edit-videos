# Fuentes incluidas

Se guardan en el repo para que el video se vea **igual en Windows, Mac y Linux** (no dependen de lo
que tengas instalado). Son datos (archivos `.ttf`), no código, con licencia SIL OFL 1.1 (uso libre,
también comercial; las licencias están en esta carpeta).

| Archivo | Uso | Origen | SHA-256 |
|---|---|---|---|
| `Anton-Regular.ttf` | títulos y subtítulos (condensada, muy gruesa) | github.com/google/fonts `ofl/anton` | `a4ba3a92350ebb031da0cb47630ac49eb265082ca1bc0450442f4a83ab947cab` |
| `Barlow-Bold.ttf` | textos de tarjetas y chat | github.com/google/fonts `ofl/barlow` | `84e6a4d61e7c3e21f3c50ea6a4f7e5303a3467864c038be6ea3759bab8d547f9` |
| `Barlow-SemiBold.ttf` | textos secundarios | github.com/google/fonts `ofl/barlow` | `86577cb32f8abe3673db53ca0f4221e6856751a4f6730c867e00f720f8bb1fc5` |

Verifica con `sha256sum assets/fuentes/*.ttf` (en PowerShell: `Get-FileHash assets\fuentes\*.ttf`).
Para cambiar de fuente: reemplaza el archivo manteniendo el nombre, o edita `_ARCHIVOS` en
`src/videoia/animado/estilo.py`.
