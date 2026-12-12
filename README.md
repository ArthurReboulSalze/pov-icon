<div align="center">

<img src="assets/icon.png" alt="Pov'Icon" width="160">

# Pov'Icon

![platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)
![python](https://img.shields.io/badge/Python-3.10%2B-informational)
![rust](https://img.shields.io/badge/Rust-1.95-informational)
![license](https://img.shields.io/badge/license-MIT-green)

**Pov'Icon** turns your PNGs into clean icons: **Windows ICO** (transparency
guaranteed at every size), **macOS ICNS**, **Linux hicolor sets**, plus
full-resolution and square PNGs — with background removal, cropping and a
batch queue.

</div>

| AI cut-out | Icon cut-out |
|---|---|
| ![AI extraction of a machine from a photo](assets/screenshot-ai-extraction.png) | ![POV'ICON logo extracted and squared](assets/screenshot-icon-cutout.png) |

- **Background removal**: solid colour (colour + tolerance, colour picker,
  contour erosion, feathering) or **AI** (rembg: BEN3, BiRefNet, ISNet,
  U2-Net)
- **Cropping**: automatic on transparent edges, or manual (square drag)
- **Batch queue**: the settings you dial in on the first image apply to the
  whole queue
- **Aspect ratio always preserved**: the image fits inside the icon's square,
  centred — icons are never distorted
- Light **Rust** UI (egui): light/dark themes, English / French / Spanish /
  Italian
- **100% local**: your images never leave the machine (the AI only downloads
  its model weights once, to the user cache)

## How it works

Two layers: a light **Rust** GUI (egui/eframe) and a **Python engine**
(`ico_tool`, JSON-lines over stdio) doing the image work with Pillow / numpy /
scipy / rembg. The `.ico` is written by the Rust side (32-bit DIB entries +
AND mask), so Windows honours alpha at **every** size — where Pillow-written
ICOs break transparency below 256 px.

## Install

### Windows

1. Download `pov-icon-windows.zip` from
   [Releases](https://github.com/ArthurReboulSalze/pov-icon/releases) and
   unzip it wherever you like.
2. Run `Lancer PovIcon.bat` (or `pov-icon.exe`).
3. You need **Python 3.10+** on the machine; on first launch the app checks
   the dependencies and offers to install them with one click (`pip`).
   Otherwise: `pip install -r requirements.txt`.

> The executable is unsigned, so SmartScreen may warn you: pick
> "More info" → "Run anyway".

### Linux

1. Download `pov-icon-linux.tar.gz` from the Releases page, then:

   ```sh
   tar xzf pov-icon-linux.tar.gz
   cd pov-icon
   chmod +x pov-icon
   ./lancer-pov-icon.sh        # or ./pov-icon
   ```

2. Python side: `python3 -m pip install -r requirements.txt`
   (the app checks and tells you what is missing).

Python ≥ 3.10 required. Binaries are built for x86_64 (glibc ≥ 2.17).

### From source

```sh
git clone https://github.com/ArthurReboulSalze/pov-icon
cd pov-icon/ico-tool-rs
cargo build --release          # Rust 1.95, pinned via rust-toolchain.toml
../Lancer\ PovIcon.bat         # or ./lancer-pov-icon.sh
```

## Usage

1. Drop one (or several) images onto the window, or click "Open images…"
2. Pick the background removal (none / solid colour / AI) and the cropping
3. Tick the formats you want, name the icon, choose the folder
4. **Export** — or "Process queue" to apply the settings to every queued image

The interface ships in English, French, Spanish and Italian (switch language
in the bottom-right corner; French is the default on first launch).

## AI models

The first use of a model downloads its weights (~40–800 MB) to the user
cache. **BEN3** is recommended; models run on CPU (GPU acceleration depends
on the optional `onnxruntime-directml` package).

## License

[MIT](LICENSE) — © 2026 Arthur Reboul Salze
