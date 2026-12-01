# App de Monitoreo — Video Analyzer (carpeta limpia)

Esta carpeta es **autosuficiente**: no depende de `Desktop\grabaciones`.

## Arranque

- Acceso Escritorio: **App Monitoreo** / `EJECUTAR_APP_MONITOREO.bat`
- O doble clic en `EJECUTAR_VIDEO_ANALYZER4.bat`

URL: http://localhost:8501

## Qué hay aquí

| Elemento | Rol |
|----------|-----|
| `appMonitoreo.py` | App Streamlit |
| `proteger_integridad.py` + `backups\` | Blindaje si Cursor vacía archivos |
| `.env`, `clientes_config.json`, `terminos_guardados.json` | Credenciales y términos |
| `r2_storage.py`, `clip_intro.py`, `coincidencias_logger.py`, … | Módulos locales |
| `venv_new`, `ffmpeg-8.0-essentials_build`, `models` | Copias reales (no junctions) |

## Videos / audios

Entrada y salida: **`D:\videos procesados`**

## Importante

- Puedes borrar `Desktop\grabaciones` cuando quieras: esta carpeta ya tiene venv, ffmpeg y configs.
- Al borrar `grabaciones` pierdes el repo git, tests e historial de ese directorio.
- Edita y ejecuta solo desde **esta** carpeta.
