# Proyecto grabaciones — Video Analyzer

## 📌 Cambios automáticos

- [2026-09-07 09:35] FEAT: Video Analyzer v6.8
  - Informes MD solo coincidencias y tangenciales (con transcripción, fuente y R2); sin cierres de ciclo ni reportes de sesión.

---

- [2026-09-07 09:30] MOD: informes MD solo coincidencias y tangenciales
  - Analisishoy / informe_general: sin cierres de ciclo ni reportes de sesión. Cada coincidencia lleva tipo, fuente, enlace R2, resumen y transcripción.

---

- [2026-09-04 08:35] MOD: informes MD indican Audio o Video
  - Analisishoy e `informe_general.md` marcan cada coincidencia con **Tipo de medio: Audio/Video**.

---

- [2026-09-04 07:50] FEAT: Video Analyzer v6.3
  - Carpeta `D:\videos procesados`; prioridad TV (Color Vision→…→Telecentro) y audio (Zol→Z101→Panorama); MCP Supabase en proyecto.

---

- [2026-09-04 07:45] MOD: prioridad de audio Zol → Z101 → Panorama
  - En audio: primero Zol, Z101, Panorama; luego el resto. Videos mantienen Color Vision→…→Telecentro.

---

- [2026-09-04 07:40] MOD: prioridad de procesamiento por canal
  - Primero: Color Vision → Telesistema → Telemicro → Digital 15 → Teleantillas → Antena Latina → Telecentro; luego el resto.

---

- [2026-08-29 00:10] FEAT: MCP Supabase en el proyecto
  - Añadido `.cursor/mcp.json` con el servidor HTTP de Supabase (docs, account, database, debugging, development, functions, branching).

---

- [2026-08-28 23:05] MOD: carpeta de trabajo → `D:\videos procesados`
  - Entrada (grabaciones) y salida (clips/procesados) usan `D:\videos procesados` por defecto (`CARPETA_VIDEOS` / `CARPETA_PROCESADOS`).

---

- [2026-08-28 13:45] FEAT: Video Analyzer v6.1
  - Soporte de audio (mp3, wav, m4a, aac, flac): misma lógica que video — transcripción, coincidencias, clip mp3, R2, correo, Telegram, Supabase, Sheets y Drive.

---

- [2026-08-28 13:30] FEAT: Video Analyzer v6.0
  - Correo solo R2, UI confirma enlace R2 por destino, checklist READY/DOWN al inicio, término juan manuel mendez.

---

- [2026-08-17 00:12] MOD: término de búsqueda «juan manuel mendez»
  - Añadido a Intrant (`TERMINOS_INTRANT_CANONICOS` + `terminos_guardados.json`).

---

- [2026-08-12 09:05] FEAT: checklist inicio con endpoints READY
  - Al iniciar sesión recarga `.env` y prueba en vivo R2, Cloudinary, Supabase, Telegram, Brevo, Drive, Sheets y Bunny; UI muestra READY/DOWN. R2 pasa a crítico.

---

- [2026-08-12 09:00] MOD: UI confirma envío del enlace R2 por destino
  - Antes/después de Telegram, Brevo, Webhook, Supabase y Sheets se muestra y confirma la URL Cloudflare R2 que se está enviando.

---

- [2026-08-12 08:55] MOD: correo de coincidencia solo R2
  - Plantilla Brevo/HTML y texto plano: se quitan Cloudinary y Bunny; solo se muestra y valida el enlace Cloudflare R2.

---

- [2026-08-12 08:35] FEAT: Video Analyzer v5.9
  - R2 primario + Cloudinary también (fallback): clips suben a Cloudflare R2 primero y también a Cloudinary. Supabase/Telegram/Sheets priorizan R2 → Cloudinary → Bunny. Restaura vars R2_ENDPOINT/BUCKET si faltan en `.env`.

---

- [2026-08-12 08:30] MOD: R2 primario + Cloudinary también → Supabase
  - Clips: sube primero a Cloudflare R2 y también a Cloudinary (fallback si R2 falla). Supabase `url_video`/`enlace_directo` priorizan R2 → Cloudinary → Bunny. Telegram/Sheets usan el mismo orden.

---

- [2026-08-12 08:25] FEAT: Video Analyzer v5.8
  - Clips por idea (30–90s): cadena Kimi→DeepSeek→Gemini→GPT; UI muestra idea_central/texto_idea antes del corte; sin expansión ciega a 90s; mínimo de envío 30s. Arrancador con blindaje si `appMonitoreo.py` queda vacío. Next: bootstrap solo en instrumentation.

---

- [2026-08-05 09:17] FEAT: Video Analyzer v5.7
  - Misma base v5.6 + corrección ortográfica en transcripciones (avinader→abinader) y `abinader` fuera de la lista de búsqueda.

---

- [2026-08-05 08:20] FEAT: Video Analyzer v5.6
  - Normalización abinader/digesett, espera vacía 6 min, Analisishoy obligatorio, checklist de canales, blindaje Intrant, enlaces Cloudinary+R2 en correo.

---

- [2026-08-05 08:05] MOD: normalizar términos abinader / digesett
  - Canónicos: `abinader` (aliases avinader, aminader) y `digesett` (aliases zed, DGC, digest, digeset). Reemplaza digest/digeset en la lista Intrant.

---

- [2026-08-05 01:12] MOD: espera sin videos nuevos → 6 min
  - El re-escaneo en vacío (`intervalo_loop_vacio`) queda en 360 s; migra solos los defaults previos de 120 s o 600 s.

---

- [2026-08-04 07:35] FEAT: Analisishoy obligatorio al cerrar ciclo
  - Ahora se crea o actualiza `Analisishoy_YYYYMMDD.md` aunque no haya coincidencias ni tangenciales, y se copia a `Desktop\informes`.

---

- [2026-08-04 07:40] FEAT: alerta correo + UI si Analisishoy no se crea
  - Si falla el Analisishoy obligatorio al cerrar ciclo, la UI muestra error rojo y se envía correo Brevo (destinatarios Intrant).

---

- [2026-08-04 07:40] FEAT: alerta correo + UI si Analisishoy no se crea
  - Si falla el Analisishoy obligatorio al cerrar ciclo, la UI muestra error rojo y se envía correo Brevo (destinatarios Intrant).

---

- [2026-08-04 08:05] MOD: restaurar canales Intrant (Brevo/Telegram/Drive/Sheets)
  - clientes_config.json tenía Brevo/Telegram/Drive apagados (por eso la coincidencia Intrant no envió nada). Se restauraron desde backup pre-v5.5.

---

- [2026-08-04 08:10] MOD: forzar canales Intrant activos
  - Si Brevo/Telegram/Drive/Sheets/Cloudinary tienen credenciales, se reactivan solos (ya no quedan en Omitido).

---

- [2026-08-04 08:06] FIX: recargar Intrant fresco en cada envío + reinicio Streamlit
  - El proceso viejo (desde anoche) seguía con canales apagados. Ahora cada envío lee clientes_config.json actual y fuerza Telegram/Brevo/Drive/Sheets/Supabase ON.

---

- [2026-08-04 08:10] FIX: blindaje ya no envenena backups Intrant
  - clientes_config con canales apagados deja de contar como sano; se usa golden backup; log en logs/integridad_causas.log. Ver CAUSAS_FALLOS_ENVIOS.md.

---

- [2026-08-04 08:15] FEAT: checklist de canales al iniciar sesión
  - Al abrir la app se listan Telegram/Brevo/Drive/Sheets/Supabase/etc. Si falta un crítico, no deja iniciar la búsqueda continua.

---

- [2026-08-04 08:20] FEAT: aviso Telegram + autosemana al verificar sesión
  - Si el checklist de canales está OK (o falla), se informa en la UI y se envía mensaje a Telegram Intrant y correo a autosemana@gmail.com (una vez por sesión).

---

- [2026-08-04 08:35] MOD: correo coincidencia — enlaces Cloudinary + R2 siempre visibles
  - Sección obligatoria en HTML/texto plano; si falta alguno, warning en UI y log.

---
