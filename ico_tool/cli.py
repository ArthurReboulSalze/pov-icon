"""CLI de Pov'Icon : conversions PNG → icônes sans interface.

Même moteur que l'application (détourage, recadrage, exports), pilotable par
des scripts ou un agent. Sortie lisible par défaut, `--json` pour une sortie
machine ; codes de retour : 0 = tout ok, 1 = échecs partiels, 2 = arguments.

Exemples :
    python -m ico_tool.cli image.png
    python -m ico_tool.cli img1.png img2.png -f ico,img -o sortie/
    python -m ico_tool.cli *.png --ai ben3 -f ico --base 512 --json
"""

import argparse
import json
import os
import re
import sys

from . import exporters, matting
from .processing import load_image, prepare_base, trim_transparent

FORMATS = ("ico", "icns", "png", "img", "sq")


def stem_name(path):
    """Nom de base nettoyé, comme l'interface."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r"[^\w\- ]", "", stem).strip() or "icone"


def parse_rect(text):
    parts = [int(v) for v in re.split(r"[ ,;]+", text.strip())]
    if len(parts) != 4:
        raise ValueError("rect attendu : X0,Y0,X1,Y1")
    return parts


def build_parser():
    ap = argparse.ArgumentParser(
        prog="python -m ico_tool.cli",
        description="Convert PNG images into icons (ICO / ICNS / Linux sets / "
                    "full-res and square PNGs), with optional background "
                    "removal. Runs fully locally.",
    )
    ap.add_argument("inputs", nargs="+", help="input image path(s)")
    ap.add_argument("-o", "--out", metavar="DIR",
                    help="output directory (default: each image's folder)")
    ap.add_argument("-f", "--formats", default="ico",
                    help="comma-separated subset of: ico,icns,png,img,sq "
                         "(default: ico). img = full-resolution PNG, "
                         "sq = square PNG at --base")
    ap.add_argument("-n", "--name",
                    help="output basename (single input only; default: input "
                         "filename stem)")
    ap.add_argument("--bg", metavar="RRGGBB|auto",
                    help="remove a solid background of this colour (hex), or "
                         "auto-detect it from the image borders")
    ap.add_argument("--tol", type=int, default=25,
                    help="solid-background tolerance 0-100 (default: 25)")
    ap.add_argument("--erode", type=int, default=1,
                    help="grow the removal into the subject by N px to kill "
                         "haloed edges (default: 1)")
    ap.add_argument("--feather", type=int, default=1,
                    help="alpha feathering radius in px (default: 1)")
    ap.add_argument("--ai", metavar="MODEL",
                    help="AI subject extraction instead of --bg (rembg model: "
                         "ben3, birefnet-general, isnet-general-use, u2net)")
    ap.add_argument("--gpu", action="store_true",
                    help="with --ai: try DirectML GPU acceleration (falls "
                         "back to CPU if unavailable)")
    ap.add_argument("--crop", choices=("auto", "none"), default="auto",
                    help="auto-crop transparent edges (default: auto)")
    ap.add_argument("--rect", metavar="X0,Y0,X1,Y1",
                    help="manual crop rectangle (overrides --crop)")
    ap.add_argument("--trim-tol", type=int, default=0,
                    help="alpha tolerance for transparent-edge cropping "
                         "(default: 0)")
    ap.add_argument("--pad", type=int, default=0,
                    help="margin kept around the subject in px (default: 0)")
    ap.add_argument("--base", type=int, default=256,
                    help="base size in px: largest icon size and square PNG "
                         "side (default: 256)")
    ap.add_argument("--fit", choices=("fit", "fill"), default="fit",
                    help="fit: whole image inside the square (letterboxed) ; "
                         "fill: cover the square, centre-cropped "
                         "(default: fit)")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable JSON report on stdout")
    return ap


def hex_color(text):
    text = text.strip().lstrip("#")
    if len(text) != 6:
        raise ValueError("couleur attendue : RRGGBB")
    return [int(text[i:i + 2], 16) for i in (0, 2, 4)]


def crop_image(matted, args):
    """Recadrage commun -> (image, zone conservée)."""
    if args.rect:
        x0, y0, x1, y1 = parse_rect(args.rect)
        x0 = max(0, min(x0, matted.width))
        y0 = max(0, min(y0, matted.height))
        x1 = max(0, min(x1, matted.width))
        y1 = max(0, min(y1, matted.height))
        if x1 <= x0 or y1 <= y0:
            raise ValueError("rectangle de recadrage vide")
        return matted.crop((x0, y0, x1, y1)), [x0, y0, x1, y1]
    if args.crop == "auto":
        trimmed = trim_transparent(matted, tolerance=args.trim_tol,
                                   padding=args.pad)
        w, h = matted.size
        kept = None
        if trimmed is not None and trimmed.size != (w, h):
            kept = [args.pad, args.pad,
                    args.pad + trimmed.width, args.pad + trimmed.height]
        return trimmed, kept
    return matted, None


def process_one(path, args):
    """Traite une image -> dictionnaire de résultat."""
    res = {"input": path, "name": args.name or stem_name(path),
           "status": "ok", "written": [], "errors": []}
    try:
        img = load_image(path)

        if args.ai:
            matted = matting.ai_extract(img, args.ai,
                                        progress_cb=lambda t, phase="run":
                                        print(t, file=sys.stderr),
                                        use_gpu=args.gpu)
        elif args.bg:
            colour = (matting.detect_bg_color(img) or (255, 255, 255)
                      if args.bg == "auto" else hex_color(args.bg))
            matted = matting.remove_solid_background(
                img, colour, tolerance=args.tol,
                erode_px=args.erode, feather_px=args.feather)
        else:
            matted = img

        trimmed, zone = crop_image(matted, args)
        res["kept_zone"] = zone
        if trimmed is None:
            raise ValueError("recadrage vide")

        out_dir = args.out or os.path.dirname(path) or "."
        os.makedirs(out_dir, exist_ok=True)
        name = res["name"]
        mode = "remplir" if args.fit == "fill" else "ajuster"
        fmts = {f.strip().lower() for f in args.formats.split(",")}
        unknown = fmts - set(FORMATS)
        if unknown:
            raise ValueError(f"formats inconnus : {', '.join(sorted(unknown))}")

        if "ico" in fmts:
            res["written"] += exporters.export_ico(
                trimmed, os.path.join(out_dir, f"{name}.ico"), args.base, mode)
        if "icns" in fmts:
            res["written"] += exporters.export_icns(
                trimmed, os.path.join(out_dir, f"{name}.icns"), args.base, mode)
        if "png" in fmts:
            res["written"] += exporters.export_png_set(
                trimmed, out_dir, name, args.base, mode)
        if "img" in fmts:
            p = os.path.join(out_dir, f"{name}.png")
            trimmed.save(p, format="PNG")
            res["written"].append(p)
        if "sq" in fmts:
            p = os.path.join(out_dir, f"{name}_{args.base}px.png")
            prepare_base(trimmed, args.base, mode).save(p, format="PNG")
            res["written"].append(p)
        res["final_square"] = args.base
    except Exception as exc:  # une image en échec n'arrête pas les autres
        res["status"] = "error"
        res["errors"].append(f"{type(exc).__name__}: {exc}")
    return res


def main(argv=None):
    args = build_parser().parse_args(argv)
    saved_fd = None
    if args.ai:
        # onnxruntime écrit sa bannière d'erreur (DirectML) sur la sortie
        # standard, au niveau du descripteur C : on la redirige vers stderr
        # pendant l'extraction, puis on restaure avant d'imprimer le
        # rapport (sinon --json n'est plus parsable).
        matting.shield_stdout()
        saved_fd = os.dup(1)
        os.dup2(2, 1)

    if args.name and len(args.inputs) > 1:
        print("--name only applies to a single input", file=sys.stderr)
        return 2
    try:
        if args.rect:
            parse_rect(args.rect)
        if args.bg and args.bg != "auto":
            hex_color(args.bg)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    results = [process_one(p, args) for p in args.inputs]

    if saved_fd is not None:
        # vider le tampon pendant que fd 1 pointe encore vers stderr :
        # sinon la bannière (bufferisée) serait relâchée sur le vrai
        # stdout après la restauration
        sys.stdout.flush()
        os.dup2(saved_fd, 1)
        os.close(saved_fd)

    if args.json:
        ok = sum(1 for r in results if r["status"] == "ok")
        print(json.dumps({
            "ok_count": ok,
            "failed_count": len(results) - ok,
            "results": results,
        }, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if r["status"] == "ok":
                print(f"✓ {r['input']}  →  {len(r['written'])} fichier(s)")
                for w in r["written"]:
                    print(f"    {w}")
                if r["errors"]:
                    print(f"    (avertissements : {'; '.join(r['errors'])})")
            else:
                print(f"✗ {r['input']}  →  {'; '.join(r['errors'])}")

    failed = sum(1 for r in results if r["status"] != "ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
