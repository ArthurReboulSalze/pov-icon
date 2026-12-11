"""Serveur JSON-lines sur stdio : expose le moteur Python (détourage, IA,
exports) à l'interface Rust.

Chaque requête est une ligne JSON sur stdin, chaque réponse une ligne JSON sur
stdout. Les images circulent en PNG encodés base64 (Python -> Rust uniquement :
Rust ne passe jamais que des chemins et des paramètres).

Opérations :
  open    {path}                       -> dims, couleur de fond, nom
  params  {mode, ...réglages}          -> result_png_b64 + zone (bbox)
  ai      {model}                      -> (thread) events de progression
  export  {dir, name, formats, ...}    -> fichiers écrits + trimmed_png_b64
  batch   {paths, params, dest, ...}   -> (thread) événements batch_item/batch_done
"""

import base64
import io
import json
import os
import re
import sys
import threading
import time

from PIL import Image

from . import exporters, matting
from .processing import alpha_bounds, load_image, prepare_base, trim_transparent

Image.MAX_IMAGE_PIXELS = None

# stdout partagé entre le thread principal (réponses) et les threads de fond
# (événements IA / batch) : sérialisation obligatoire
_SEND_LOCK = threading.Lock()


def _send(obj):
    with _SEND_LOCK:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def _png_b64(img):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _stem_name(path):
    """Nom de base nettoyé dérivé du fichier (nom d'export par défaut)."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r"[^\w\- ]", "", stem).strip() or "icone"


class Engine:
    """État du moteur : image ouverte, caches détourage/IA, params courants."""

    def __init__(self):
        self.path = None
        self.original = None
        self.source_key = None
        self.ai_cache = {}          # model -> image RGBA (image ouverte)
        self._uni_cache = None      # (clé, image) cache du détourage fond uni
        self.ai_thread = None
        self.ai_queue = []
        self._ai_lock = threading.Lock()
        self.batch_cancel = threading.Event()

    # ------------------------------------------------------------- pipeline

    def _matted(self, p):
        """Détourage de l'image ouverte (avec caches fond uni / IA)."""
        mode = p.get("mode", "aucun")
        if mode == "uni":
            key = (self.source_key, tuple(p["color"]), p["tol"],
                   p["erode"], p["feather"])
            if self._uni_cache is None or self._uni_cache[0] != key:
                self._uni_cache = (key, matting.remove_solid_background(
                    self.original, p["color"],
                    tolerance=p["tol"], erode_px=p["erode"],
                    feather_px=p["feather"]))
            return self._uni_cache[1]
        if mode == "ia":
            return self.ai_cache.get(p.get("model"))
        return self.original

    def _mat_local(self, img, path, p, progress=None):
        """Détourage d'une image quelconque (batch) : sans caches partagés ;
        le mode IA extrait à la volée, avec progression optionnelle."""
        mode = p.get("mode", "aucun")
        if mode == "uni":
            return matting.remove_solid_background(
                img, p["color"], tolerance=p["tol"], erode_px=p["erode"],
                feather_px=p["feather"])
        if mode == "ia":
            return matting.ai_extract(img, p.get("model", "ben3"),
                                      progress_cb=progress)
        return img

    @staticmethod
    def _crop(img, p):
        """Recadrage commun (auto / manuel / aucun). -> (image, zone)"""
        zone = None
        crop = p.get("crop", {})
        if crop.get("mode") == "auto":
            bbox = alpha_bounds(img, tolerance=p.get("trim_tol", 0))
            if bbox:
                pad = p.get("pad", 0)
                zone = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                        min(img.width, bbox[2] + pad),
                        min(img.height, bbox[3] + pad))
            out = trim_transparent(img, tolerance=p.get("trim_tol", 0),
                                   padding=p.get("pad", 0))
        elif crop.get("mode") == "manuel" and crop.get("rect"):
            x0, y0, x1, y1 = crop["rect"]
            x0 = max(0, min(x0, img.width))
            y0 = max(0, min(y0, img.height))
            x1 = max(0, min(x1, img.width))
            y1 = max(0, min(y1, img.height))
            if x1 <= x0 or y1 <= y0:
                return None, None
            zone = (x0, y0, x1, y1)
            out = img.crop((x0, y0, x1, y1))
        else:
            out = img
        return out, zone

    def _trimmed(self, p):
        img = self._matted(p)
        if img is None:
            return None, None
        return self._crop(img, p)

    # ------------------------------------------------------------- opérations

    def op_open(self, msg):
        path = msg["path"]
        img = load_image(path)
        self.path = path
        self.original = img
        self.source_key = (path, os.path.getmtime(path))
        self.ai_cache.clear()
        self._uni_cache = None
        bg = matting.detect_bg_color(img) or (255, 255, 255)
        _send({"ok": True, "w": img.width, "h": img.height,
               "bg": list(bg), "name": _stem_name(path)})

    def op_params(self, msg):
        if self.original is None:
            _send({"ok": False, "error": "aucune image ouverte"})
            return
        p = msg
        trimmed, zone = self._trimmed(p)
        if trimmed is None:
            _send({"ok": True, "zone": None, "result_png_b64": None})
            return
        result = prepare_base(trimmed, int(p.get("base", 256)), p.get("fit", "ajuster"))
        _send({"ok": True, "zone": zone, "result_png_b64": _png_b64(result)})

    def op_ai(self, msg):
        model = msg["model"]
        if self.original is None:
            _send({"ok": False, "error": "aucune image ouverte"})
            return

        def progress(text, phase="run"):
            self.ai_queue.append({"event": "ai_progress", "model": model,
                                  "text": text, "phase": phase})

        done_evt = threading.Event()

        def worker():
            try:
                result = matting.ai_extract(self.original, model, progress_cb=progress)
                with self._ai_lock:
                    self.ai_cache[model] = result
                self.ai_queue.append({"event": "ai_done", "model": model})
            except Exception as exc:
                self.ai_queue.append({"event": "ai_error", "model": model,
                                      "error": str(exc)})
            finally:
                done_evt.set()  # posé après le dernier append

        self.ai_thread = threading.Thread(target=worker, daemon=True)
        self.ai_thread.start()

        def drainer():
            # pousse les événements au fil de l'eau ; un dernier drain après
            # le set de done_evt garantit l'envoi du message final
            while not done_evt.is_set():
                with self._ai_lock:
                    events, self.ai_queue[:] = list(self.ai_queue), []
                for ev in events:
                    _send(ev)
                done_evt.wait(0.15)
            with self._ai_lock:
                events, self.ai_queue[:] = list(self.ai_queue), []
            for ev in events:
                _send(ev)

        threading.Thread(target=drainer, daemon=True).start()
        _send({"ok": True, "started": True})

    def op_export(self, msg):
        if self.original is None:
            _send({"ok": False, "error": "aucune image ouverte"})
            return
        p = dict(msg)
        p.setdefault("crop", {})
        trimmed, _ = self._trimmed(p)
        if trimmed is None:
            _send({"ok": False, "error": "recadrage vide"})
            return
        dest = p["dest"]
        name = p["name"]
        requested = p.get("formats", [])
        formats = [f for f in requested
                   if f in ("icns", "png", "png_img", "png_sq")]
        written, messages = self._export_side_formats(trimmed, dest, name,
                                                      p, formats)
        # l'ICO est écrit par Rust (DIB + masque AND) depuis l'image rognée ;
        # l'image rognée ne circule que si l'ICO est demandé
        out = {"ok": True, "written": len(written), "messages": messages}
        if "ico" in requested:
            out["trimmed_png_b64"] = _png_b64(trimmed)
        _send(out)

    @staticmethod
    def _export_side_formats(trimmed, dest, name, p, formats):
        """Exports côté Python : ICNS, set hicolor, PNG image / carré.
        -> (écrits, messages)"""
        written, messages = [], []
        os.makedirs(dest, exist_ok=True)
        base = int(p.get("base", 256))
        fit = p.get("fit", "ajuster")
        if "icns" in formats:
            w = exporters.export_icns(trimmed, os.path.join(dest, f"{name}.icns"),
                                      base, fit)
            written += w
            messages.append(f"ICNS : {os.path.basename(w[0])}")
        if "png" in formats:
            w = exporters.export_png_set(trimmed, dest, name, base, fit)
            written += w
            sizes = [s for s in exporters.HICOLOR_SIZES if s <= base]
            messages.append(
                f"Set PNG : {len(w)} fichiers hicolor ({sizes[0]}→{sizes[-1]} px)")
        if "png_img" in formats:
            path = os.path.join(dest, f"{name}.png")
            trimmed.save(path, format="PNG")
            written.append(path)
            messages.append(
                f"PNG : {name}.png ({trimmed.width}×{trimmed.height}, pleine résolution)")
        if "png_sq" in formats:
            sq = prepare_base(trimmed, base, fit)
            path = os.path.join(dest, f"{name}_{base}px.png")
            sq.save(path, format="PNG")
            written.append(path)
            messages.append(f"PNG : {os.path.basename(path)}")
        return written, messages

    def op_batch(self, msg):
        """Traite une file d'images avec les mêmes réglages.

        Chaque image utilise son propre nom (stem du fichier). Événements :
        batch_item {index, total, path, name, status, ...} et batch_done.
        L'ICO reste écrit par Rust : chaque batch_item « ok » porte
        trimmed_png_b64 quand « ico » est demandé."""
        paths = msg.get("paths", [])
        p = dict(msg)
        p.setdefault("crop", {})
        dest = p.get("dest", "")
        self.batch_cancel.clear()
        formats = [f for f in p.get("formats", [])
                   if f in ("icns", "png", "png_img", "png_sq")]
        want_ico = "ico" in p.get("formats", [])
        total = len(paths)
        if not paths or not dest:
            _send({"ok": False, "error": "batch : paths ou dest manquants"})
            return

        def worker():
            ok = failed = 0
            for i, path in enumerate(paths):
                if self.batch_cancel.is_set():
                    break
                name = _stem_name(path)
                try:
                    def progress(text, phase="run"):
                        _send({"event": "batch_ai_progress", "index": i,
                               "path": path, "text": text, "phase": phase})

                    img = load_image(path)
                    matted = self._mat_local(img, path, p, progress=progress)
                    trimmed, _ = self._crop(matted, p)
                    if trimmed is None:
                        raise ValueError("recadrage vide")
                    written, messages = self._export_side_formats(
                        trimmed, dest, name, p, formats)
                    ok += 1
                    item = {"event": "batch_item", "index": i, "total": total,
                            "path": path, "name": name, "status": "ok",
                            "written": len(written), "messages": messages}
                    if want_ico:
                        item["trimmed_png_b64"] = _png_b64(trimmed)
                    _send(item)
                except Exception as exc:
                    failed += 1
                    _send({"event": "batch_item", "index": i, "total": total,
                           "path": path, "name": name, "status": "error",
                           "error": f"{type(exc).__name__}: {exc}"})
            _send({"event": "batch_done", "ok": ok, "failed": failed,
                   "cancelled": self.batch_cancel.is_set()})

        threading.Thread(target=worker, daemon=True).start()
        _send({"ok": True, "started": True, "total": total})

    def op_cancel(self, msg):
        """Demande l'arrêt de la file : effectif entre deux images."""
        self.batch_cancel.set()
        _send({"ok": True, "cancelled": True})

    def op_flush_ai(self, msg):
        """Événements IA accumulés (progression, fin, erreur)."""
        with self._ai_lock:
            events, self.ai_queue[:] = list(self.ai_queue), []
        for ev in events:
            ev["ok"] = True
            _send(ev)
        if not events:
            _send({"ok": True, "events": 0})


def _shield_stdout():
    """Redirige le handle Win32 STD_OUTPUT_HANDLE vers stderr AVANT tout
    chargement natif. Les libs qui écrivent leurs logs via GetStdHandle
    (onnxruntime, en UTF-16LE quand il tente DirectML) ne peuvent plus
    corrompre le canal JSON, qui reste le fd 1 Python."""
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        err = k32.GetStdHandle(-12)          # STD_ERROR_HANDLE
        k32.SetStdHandle(-11, err)           # STD_OUTPUT_HANDLE = stderr
    except Exception:
        pass


def main():
    _shield_stdout()
    # L'encodage par défaut d'un tuyau Windows est le cp1252 local : le côté
    # Rust lit de l'UTF-8, tout caractère accentué casserait donc le canal.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    except Exception:
        pass
    engine = Engine()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            op = msg.get("op")
            if op == "open":
                engine.op_open(msg)
            elif op == "params":
                engine.op_params(msg)
            elif op == "ai":
                engine.op_ai(msg)
            elif op == "export":
                engine.op_export(msg)
            elif op == "batch":
                engine.op_batch(msg)
            elif op == "flush_ai":
                engine.op_flush_ai(msg)
            elif op == "cancel":
                engine.op_cancel(msg)
            elif op == "ping":
                _send({"ok": True, "pong": True})
            else:
                _send({"ok": False, "error": f"opération inconnue : {op!r}"})
        except Exception as exc:
            _send({"ok": False, "error": f"{type(exc).__name__}: {exc}"})


if __name__ == "__main__":
    main()
