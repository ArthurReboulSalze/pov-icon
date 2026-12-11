"""Exports : ICO multi-tailles (Windows), ICNS (macOS), set PNG hicolor (Linux)."""

import os

from PIL import Image

from .processing import prepare_base

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
ICNS_SIZES = [16, 32, 64, 128, 256, 512]
HICOLOR_SIZES = [16, 22, 24, 32, 36, 48, 64, 72, 96, 128, 192, 256, 512]

# tailles conventionnelles embarquées dans un .ico ; le plugin Pillow
# redimensionne en LANCZOS depuis la plus grande image fournie


def export_ico(trimmed, path, base_size=256, mode="ajuster"):
    """Un seul .ico contenant toutes les tailles <= base_size (max 256)."""
    sizes = [s for s in ICO_SIZES if s <= base_size]
    if not sizes:
        raise ValueError("aucune taille valide pour l'ICO")
    base = prepare_base(trimmed, sizes[-1], mode)
    base.save(path, format="ICO", sizes=[(s, s) for s in sizes])
    return [path]


def export_icns(trimmed, path, base_size=512, mode="ajuster"):
    """Un seul .icns ; chaque taille est pré-rendue en LANCZOS et fournie
    au plugin Pillow (qui sinon redimensionne avec sa valeur par défaut)."""
    sizes = [s for s in ICNS_SIZES if s <= base_size]
    if not sizes:
        raise ValueError("aucune taille valide pour l'ICNS")
    frames = [prepare_base(trimmed, s, mode) for s in sizes]
    main = frames[-1]  # la plus grande
    main.save(path, format="ICNS", append_images=frames)
    return [path]


def export_png_set(trimmed, dest_dir, name, base_size=256, mode="ajuster"):
    """Arborescence freedesktop : <dest>/<name>/hicolor/<s>x<s>/apps/<name>.png"""
    sizes = [s for s in HICOLOR_SIZES if s <= base_size]
    if not sizes:
        raise ValueError("aucune taille valide pour le set PNG")
    written = []
    for s in sizes:
        folder = os.path.join(dest_dir, name, "hicolor", f"{s}x{s}", "apps")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{name}.png")
        prepare_base(trimmed, s, mode).save(path, format="PNG")
        written.append(path)
    return written


def export_all(trimmed, dest_dir, name, base_size, mode, formats):
    """formats : sous-ensemble de {'ico', 'icns', 'png'}. Retourne (écrits, messages)."""
    written, messages = [], []
    os.makedirs(dest_dir, exist_ok=True)
    if "ico" in formats:
        paths = export_ico(trimmed, os.path.join(dest_dir, f"{name}.ico"), base_size, mode)
        written += paths
        messages.append(f"ICO : {os.path.basename(paths[0])} (16→{min(base_size, 256)} px)")
    if "icns" in formats:
        paths = export_icns(trimmed, os.path.join(dest_dir, f"{name}.icns"), base_size, mode)
        written += paths
        messages.append(f"ICNS : {os.path.basename(paths[0])}")
    if "png" in formats:
        paths = export_png_set(trimmed, dest_dir, name, base_size, mode)
        written += paths
        sizes = [s for s in HICOLOR_SIZES if s <= base_size]
        messages.append(f"Set PNG : {len(paths)} fichiers hicolor ({sizes[0]}→{sizes[-1]} px)")
    return written, messages
