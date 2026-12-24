# Instrucciones para Claude en este repo

- **Autoría:** commits y PRs van a nombre de Miguel (`panamiguell`), sin menciones a Claude:
  sin `Co-Authored-By`, sin `Claude-Session`, sin "Generated with Claude Code" ni "Requested by".
  `.claude/settings.json` ya desactiva la atribución automática. Git identity del repo:
  `panamiguell` / `301902070+panamiguell@users.noreply.github.com`.
- **Seguridad:** no descargar ni ejecutar repos, scripts o modelos de terceros salvo librerías
  conocidas con versión fija en `requirements*.txt`. Ver `docs/seguridad.md`.
- **Todo en Python dentro del repo,** reutilizable y documentado en `docs/*.md`. Hacer un video
  nuevo debe costar los mínimos tokens: un guion YAML corto + un comando. No generes código nuevo
  por video; si falta una capacidad, agrégala al paquete `src/videoia` y documéntala.
- **Noticias:** los temas salen de `python -m videoia noticias …` (sin tokens, ver `docs/noticias.md`). Toda noticia usada en un video conserva fuente, enlace y fecha; no afirmes nada que el enlace no respalde.
- **Español** en código visible al usuario, docs y mensajes.
- **Fotos y datos personales** de Miguel o de terceros no van al repo (`privado/` está en .gitignore).
- **Probar:** `python -m pytest -q` (las pruebas con ffmpeg se saltan si no está instalado).
- Primero MVP que saque videos; mejorar por iteraciones (ver `docs/ROADMAP.md`).
- El avatar 3D vive en su propia carpeta (`avatar/`), a cargo de otro hilo.
