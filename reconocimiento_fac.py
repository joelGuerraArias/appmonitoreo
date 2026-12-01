# -*- coding: utf-8 -*-
"""
reconocimiento_fac.py — Identificación de una persona por fotos en video (CPU).
================================================================================
Pipeline 100% en CPU (OpenCV + RapidOCR), pensado para Python 3.14 y para no
pelear VRAM con faster-whisper. No depende de insightface (no compila en 3.14).

Señales complementarias para "buscar a un funcionario":
  1) FACIAL (quién APARECE en pantalla): YuNet detecta caras + landmarks,
     SFace (cv2.FaceRecognizerSF) genera embedding de 128-d. Se compara contra
     las 5 fotos de referencia (máximo de similitud coseno).
  2) OCR DEL RÓTILLO (nombre en pantalla): RapidOCR lee la franja inferior del
     video (chyron / lower-third) dentro de cada ventana de presencia.

API pública:
  - inscribir_de_fotos(list_bytes_o_rutas) -> embeddings (np.ndarray Nx128) | None
  - buscar_persona_en_video(video, embeddings, ...) -> dict con ventanas
  - analizar_video_persona(video, fotos, ...) -> conveniencia todo-en-uno

Modelos esperados en <carpeta_del_modulo>/modelos_fac/:
  face_detection_yunet_2023mar.onnx
  face_recognition_sface_2021dec.onnx
"""
from __future__ import annotations

import os
import json
import time
import threading
from typing import Iterable, Optional

import cv2
import numpy as np

_DIR_MODULO = os.path.dirname(os.path.abspath(__file__))
_DIR_MODELOS = os.path.join(_DIR_MODULO, "modelos_fac")
DET_PATH = os.path.join(_DIR_MODELOS, "face_detection_yunet_2023mar.onnx")
REC_PATH = os.path.join(_DIR_MODELOS, "face_recognition_sface_2021dec.onnx")

# Defaults (configurables por parámetro)
UMBRAL_SIM = 0.45        # similitud coseno mínima para considerar coincidencia
PASA_SEG = 10.0          # segundos entre muestras en el barrido grueso (los funcionarios hablan mucho)
PAD_SEG = 5.0            # segundos de holgura antes/después de cada ventana
GAP_MERGE_SEG = 6.0      # hueco máximo para unir hits consecutivos en una ventana
MAX_CARAS = 5            # top-N caras por frame a evaluar
CONF_DET = 0.6           # confianza mínima del detector

_lock = threading.Lock()
_det = None
_rec = None
_ocr = None


# ---------------------------------------------------------------------------
# Carga perezosa de modelos (una sola vez)
# ---------------------------------------------------------------------------
def modelos_listos() -> tuple[bool, str]:
    if not os.path.exists(DET_PATH):
        return False, f"Falta modelo de detección: {DET_PATH}"
    if not os.path.exists(REC_PATH):
        return False, f"Falta modelo de reconocimiento: {REC_PATH}"
    return True, "ok"


def _get_detector():
    global _det
    with _lock:
        if _det is None:
            _det = cv2.FaceDetectorYN.create(DET_PATH, "", (320, 320),
                                             CONF_DET, 0.3, 5000)
    return _det


def _get_recognizer():
    global _rec
    if _rec is None:
        _rec = cv2.FaceRecognizerSF.create(REC_PATH, "")
    return _rec


def _get_ocr():
    global _ocr
    if _ocr is None:
        from rapidocr import RapidOCR  # modelos bundled, sin descarga
        _ocr = RapidOCR()
    return _ocr


# ---------------------------------------------------------------------------
# Utilidades de imagen
# ---------------------------------------------------------------------------
def _decodificar(fuente) -> Optional[np.ndarray]:
    """Acepta bytes (Streamlit UploadedFile), ndarray BGR o ruta a archivo."""
    try:
        if isinstance(fuente, np.ndarray):
            return fuente
        if isinstance(fuente, (bytes, bytearray)):
            arr = np.frombuffer(fuente, dtype=np.uint8)
            return cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if isinstance(fuente, str) and os.path.exists(fuente):
            return cv2.imread(fuente)
    except Exception:
        return None
    return None


def _embeddings_de_frame(frame: np.ndarray):
    """Devuelve (embeddings Nx128 normalizados, scores) para las caras del frame."""
    det, rec = _get_detector(), _get_recognizer()
    h, w = frame.shape[:2]
    det.setInputSize((w, h))
    _, faces = det.detect(frame)
    if faces is None or len(faces) == 0:
        return np.empty((0, 128), dtype=np.float32), []
    orden = np.argsort(-(faces[:, 2] * faces[:, 3]))[:MAX_CARAS]
    embs, scores = [], []
    for idx in orden:
        try:
            crop = rec.alignCrop(frame, faces[idx])
            feat = rec.feature(crop).reshape(-1).astype(np.float32)
            n = np.linalg.norm(feat)
            if n > 0:
                feat = feat / n
            embs.append(feat)
            scores.append(float(faces[idx, 14]))
        except Exception:
            continue
    if not embs:
        return np.empty((0, 128), dtype=np.float32), []
    return np.vstack(embs), scores


# ---------------------------------------------------------------------------
# INSCRIPCIÓN (5 fotos del funcionario -> embeddings de referencia)
# ---------------------------------------------------------------------------
def inscribir_de_fotos(fotos: Iterable, log=None) -> Optional[np.ndarray]:
    """
    fotos: iterable de bytes / rutas / ndarrays (idealmente 3-5 con la cara clara).
    Devuelve ndarray (M, 128) con una fila por cara válida, o None si ninguna.
    """
    def _log(msg):
        if log:
            try:
                log(msg)
            except Exception:
                pass

    filas = []
    for i, f in enumerate(fotos, 1):
        img = _decodificar(f)
        if img is None:
            _log(f"foto {i}: no se pudo leer la imagen")
            continue
        embs, _ = _embeddings_de_frame(img)
        if len(embs) == 0:
            _log(f"foto {i}: no se detectó ninguna cara")
            continue
        filas.append(embs[0])  # cara más grande
        _log(f"foto {i}: cara detectada (ok)")
    if not filas:
        return None
    return np.vstack(filas).astype(np.float32)


# ---------------------------------------------------------------------------
# OCR del rótillo (franja inferior) en un frame
# ---------------------------------------------------------------------------
def ocr_franja_inferior(frame: np.ndarray, fraccio: float = 0.42,
                        min_score: float = 0.5) -> list[str]:
    try:
        eng = _get_ocr()
        h, w = frame.shape[:2]
        banda = frame[int(h * (1.0 - fraccio)):, :]
        res = eng(banda)
        txts = list(getattr(res, "txts", None) or [])
        scores = list(getattr(res, "scores", None) or [])
        lineas = []
        for j, t in enumerate(txts):
            sc = float(scores[j]) if j < len(scores) else 1.0
            s = (t or "").strip()
            if s and sc >= min_score:
                lineas.append(s)
        return lineas
    except Exception:
        return []


# ---------------------------------------------------------------------------
# BARRIDO de un video -> ventanas de presencia + OCR
# ---------------------------------------------------------------------------
def _lectura_por_stride(video_path: str, paso_seg: float):
    """Genera (t_seg, frame) cada `paso_seg` segundos leyendo secuencial (estable)."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        cap.release()
        return
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    stride = max(1, int(round(fps * paso_seg)))
    i = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if i % stride == 0:
            ret, frame = cap.retrieve()
            if ret and frame is not None:
                yield i / fps, frame
        i += 1
    cap.release()


def buscar_persona_en_video(video_path: str, ref_embeddings: np.ndarray,
                            umbral: float = UMBRAL_SIM, paso_seg: float = PASA_SEG,
                            pad: float = PAD_SEG, gap_merge: float = GAP_MERGE_SEG,
                            con_ocr: bool = True, max_ocr_por_ventana: int = 3,
                            progreso=None, cancel=None, log=None) -> dict:
    """
    Devuelve {"video", "duracion", "n_frames_muestreados", "ventanas":[...]}
    ventana: {"inicio","fin","sim_max","sim_media","n_hits","ocr":[...]}
    """
    t0 = time.time()
    if ref_embeddings is None or len(ref_embeddings) == 0:
        return {"video": video_path, "error": "sin embeddings de referencia"}

    dur = None
    cap = cv2.VideoCapture(video_path)
    if cap.isOpened():
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        nf = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        dur = nf / fps if fps > 0 else None
    cap.release()

    hits = []          # (t, sim_max de ese frame)
    n_muestras = 0
    for t, frame in _lectura_por_stride(video_path, paso_seg):
        if cancel and cancel():
            break
        n_muestras += 1
        embs, _ = _embeddings_de_frame(frame)
        if len(embs):
            sims = ref_embeddings @ embs.T            # (M, F)
            best = float(sims.max())
            if best >= umbral:
                hits.append((t, best))
        if progreso and n_muestras % 10 == 0:
            frac = min(1.0, t / dur) if dur else 0.0
            try:
                progreso(frac, t, dur)
            except Exception:
                pass

    # Agrupar hits en ventanas
    ventanas = []
    if hits:
        hits.sort(key=lambda x: x[0])
        cur = [hits[0]]
        for h_ in hits[1:]:
            if h_[0] - cur[-1][0] <= gap_merge:
                cur.append(h_)
            else:
                ventanas.append(cur)
                cur = [h_]
        ventanas.append(cur)

    resultado = []
    for g in ventanas:
        ini = max(0.0, g[0][0] - pad)
        fin = min(dur, g[-1][0] + pad) if dur else g[-1][0] + pad
        sims = [s for _, s in g]
        resultado.append({
            "inicio": round(ini, 1), "fin": round(fin, 1),
            "sim_max": round(max(sims), 3), "sim_media": round(sum(sims) / len(sims), 3),
            "n_hits": len(g), "ocr": [],
        })

    # OCR del rótillo por ventana
    if con_ocr and resultado:
        for v in resultado:
            textos = []
            for k in range(max_ocr_por_ventana):
                tt = v["inicio"] + (k + 0.5) * (v["fin"] - v["inicio"]) / max_ocr_por_ventana
                cap = cv2.VideoCapture(video_path)
                cap.set(cv2.CAP_PROP_POS_MSEC, tt * 1000)
                ok, frame = cap.read()
                cap.release()
                if ok and frame is not None:
                    textos += ocr_franja_inferior(frame)
            # dedupe preservando orden
            vistos, limpias = set(), []
            for s in textos:
                if s not in vistos:
                    vistos.add(s); limpias.append(s)
            v["ocr"] = limpias

    return {
        "video": video_path,
        "nombre": os.path.basename(video_path),
        "duracion": round(dur, 1) if dur else None,
        "n_frames_muestreados": n_muestras,
        "n_hits": len(hits),
        "ventanas": resultado,
        "segundo_costo": round(time.time() - t0, 1),
    }


def _agrupar_ventanas(hits, pad, gap_merge, dur):
    """Convierte una lista [(t, sim)] en ventanas [{inicio,fin,sim_max,sim_media,n_hits,ocr}] ."""
    ventanas = []
    if hits:
        hs = sorted(hits, key=lambda x: x[0])
        cur = [hs[0]]
        for h_ in hs[1:]:
            if h_[0] - cur[-1][0] <= gap_merge:
                cur.append(h_)
            else:
                ventanas.append(cur)
                cur = [h_]
        ventanas.append(cur)
    out = []
    for g in ventanas:
        ini = max(0.0, g[0][0] - pad)
        fin = min(dur, g[-1][0] + pad) if dur else g[-1][0] + pad
        sims = [s for _, s in g]
        out.append({"inicio": round(ini, 1), "fin": round(fin, 1),
                    "sim_max": round(max(sims), 3), "sim_media": round(sum(sims) / len(sims), 3),
                    "n_hits": len(g), "ocr": []})
    return out


def buscar_varias_personas_en_video(video_path: str, refs: dict,
                                    umbral: float = UMBRAL_SIM, paso_seg: float = PASA_SEG,
                                    pad: float = PAD_SEG, gap_merge: float = GAP_MERGE_SEG,
                                    progreso=None, cancel=None) -> dict:
    """
    Escanea el video UNA sola vez (por stride) y evalúa cada cara detectada contra
    TODOS los funcionarios de `refs` = {nombre: embeddings(M,128)}.
    Devuelve {nombre: {ventanas:[...], n_hits, duracion, ...}} para cada persona
    (incluye las que no aparecieron, con ventanas vacías).
    Pensado para el pase facial automático tras el escaneo de audio.
    """
    t0 = time.time()
    refs = {k: np.asarray(v, dtype=np.float32) for k, v in (refs or {}).items()
            if v is not None and len(np.asarray(v)) > 0}
    if not refs:
        return {}

    dur = None
    cap = cv2.VideoCapture(video_path)
    if cap.isOpened():
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        nf = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        dur = nf / fps if fps > 0 else None
    cap.release()

    hits = {k: [] for k in refs}
    n_muestras = 0
    for t, frame in _lectura_por_stride(video_path, paso_seg):
        if cancel and cancel():
            break
        n_muestras += 1
        embs, _ = _embeddings_de_frame(frame)
        if len(embs):
            for nombre, ref in refs.items():
                best = float((ref @ embs.T).max())
                if best >= umbral:
                    hits[nombre].append((t, best))
        if progreso and n_muestras % 10 == 0:
            frac = min(1.0, t / dur) if dur else 0.0
            try:
                progreso(frac, t, dur)
            except Exception:
                pass

    resultado = {}
    for nombre, hs in hits.items():
        resultado[nombre] = {
            "video": video_path,
            "nombre_archivo": os.path.basename(video_path),
            "duracion": round(dur, 1) if dur else None,
            "n_frames_muestreados": n_muestras,
            "n_hits": len(hs),
            "ventanas": _agrupar_ventanas(hs, pad, gap_merge, dur),
            "segundo_costo": round(time.time() - t0, 1),
        }
    return resultado


def evaluar_galeria_en_videos(video_paths, refs, umbral=UMBRAL_SIM, paso=PASA_SEG,
                              progreso=None) -> dict:
    """
    Recorre `video_paths` (secuencial, SIN subprocesos: seguro dentro de Streamlit
    en Windows) evaluando TODOS los funcionarios de `refs` por video (una pasada por
    video). Devuelve {ruta: resultado_de_buscar_varias_personas_en_video}.
    progreso(i_total, n_total, ruta_actual) opcional.
    """
    res = {}
    vps = [p for p in (video_paths or []) if p and os.path.exists(p)]
    n = len(vps)
    for i, p in enumerate(vps, 1):
        if progreso:
            try:
                progreso(i - 1, n, p)
            except Exception:
                pass
        try:
            res[p] = buscar_varias_personas_en_video(p, refs, umbral=umbral, paso_seg=paso)
        except Exception as e:
            res[p] = {"__error__": str(e)[:160]}
    if progreso:
        try:
            progreso(n, n, None)
        except Exception:
            pass
    return res


def analizar_video_persona(video_path: str, fotos: Iterable, umbral: float = UMBRAL_SIM,
                           paso_seg: float = PASA_SEG, log=None, **kw) -> dict:
    """Atajo: inscribe fotos y barre el video. Devuelve {'inscripciones':M, ...}."""
    ref = inscribir_de_fotos(fotos, log=log)
    if ref is None:
        return {"video": video_path, "error": "ninguna cara válida en las fotos"}
    res = buscar_persona_en_video(video_path, ref, umbral=umbral, paso_seg=paso_seg,
                                  log=log, **kw)
    res["inscripciones"] = int(len(ref))
    return res


# ---------------------------------------------------------------------------
# GALERÍA PERSISTENTE de funcionarios (guardar N caras y reutilizarlas)
# ---------------------------------------------------------------------------
FUNC_JSON = os.path.join(_DIR_MODULO, "funcionarios.json")
FUNC_IMG = os.path.join(_DIR_MODULO, "funcionarios_img")


def _safe(nombre: str) -> str:
    s = "".join(c for c in (nombre or "") if c.isalnum() or c in (' ', '-', '_')).strip()
    return s.replace(' ', '_')[:48] or "persona"


def _load_store() -> dict:
    try:
        with open(FUNC_JSON, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("personas"), list):
            return d
    except Exception:
        pass
    return {"personas": []}


def _save_store(d: dict) -> None:
    tmp = FUNC_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FUNC_JSON)


def listar_personas() -> list[dict]:
    return [{"nombre": p.get("nombre"), "n_caras": len(p.get("embeds") or []),
             "fecha": p.get("fecha"), "fotos": p.get("fotos") or []}
            for p in _load_store().get("personas", [])]


def guardar_persona(nombre: str, fotos: Iterable, log=None) -> tuple[bool, str, int]:
    """Inscribe las fotos y guarda (o reemplaza) la persona en la galería."""
    nombre = (nombre or "").strip()
    if not nombre:
        return False, "falta el nombre del funcionario", 0
    ref = inscribir_de_fotos(fotos, log=log)
    if ref is None:
        return False, "ninguna foto tiene una cara detectable", 0

    # guardar fotos para mostrar en la UI
    sub = os.path.join(FUNC_IMG, _safe(nombre))
    try:
        import shutil
        if os.path.isdir(sub):
            shutil.rmtree(sub, ignore_errors=True)
        os.makedirs(sub, exist_ok=True)
    except Exception:
        os.makedirs(sub, exist_ok=True)
    fotos_rel = []
    for i, f in enumerate(fotos, 1):
        img = _decodificar(f)
        if img is None:
            continue
        rp = os.path.join(sub, f"{i}.jpg")
        try:
            ok, buf = cv2.imencode(".jpg", img)
            if ok:
                buf.tofile(rp)
                fotos_rel.append(os.path.relpath(rp, _DIR_MODULO))
        except Exception:
            continue

    d = _load_store()
    entry = {
        "nombre": nombre,
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
        "embeds": [[round(float(x), 6) for x in row] for row in ref],
        "fotos": fotos_rel,
    }
    personas = [p for p in d.get("personas", []) if p.get("nombre") != nombre]
    personas.append(entry)
    d["personas"] = personas
    try:
        _save_store(d)
    except Exception as e:
        return False, f"error al guardar: {e}", 0
    return True, f"{len(entry['embeds'])} cara(s) guardada(s) de '{nombre}'", len(entry["embeds"])


def cargar_embeddings(nombre: str):
    for p in _load_store().get("personas", []):
        if p.get("nombre") == nombre and p.get("embeds"):
            return np.asarray(p["embeds"], dtype=np.float32)
    return None


def eliminar_persona(nombre: str) -> tuple[bool, str]:
    d = _load_store()
    antes = len(d.get("personas", []))
    d["personas"] = [p for p in d.get("personas", []) if p.get("nombre") != nombre]
    if len(d["personas"]) == antes:
        return False, "no existía esa persona"
    try:
        _save_store(d)
        import shutil
        sub = os.path.join(FUNC_IMG, _safe(nombre))
        if os.path.isdir(sub):
            shutil.rmtree(sub, ignore_errors=True)
    except Exception as e:
        return False, f"error al eliminar: {e}"
    return True, f"'{nombre}' eliminada"
