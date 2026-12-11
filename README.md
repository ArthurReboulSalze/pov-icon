# Pov'Icon

![plateforme](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)
![python](https://img.shields.io/badge/Python-3.10%2B-informational)
![rust](https://img.shields.io/badge/Rust-1.95-informational)
![licence](https://img.shields.io/badge/licence-MIT-green)

**Pov'Icon** convertit vos PNG en icônes propres : **ICO Windows** (transparence
garantie), **ICNS macOS**, **sets Linux** (hicolor), plus le PNG pleine
résolution et le PNG carré — avec détourage, recadrage et traitement par lot.

- **Détourage** : fond uni (couleur + tolérance, pipette, érosion du contour,
  adoucissement) ou **IA** (rembg : BEN3, BiRefNet, ISNet, U2-Net)
- **Recadrage** : automatique sur les bords transparents, ou manuel (tracé carré)
- **File de traitement** : les réglages faits sur la première image s'appliquent
  à toute la file
- **Proportions toujours préservées** : l'image tient dans le carré de l'icône,
  centrée — jamais déformée
- Interface **Rust** (egui) légère : thèmes clair/foncé, français / anglais /
  espagnol / italien
- **100 % local** : vos images ne quittent jamais la machine (l'IA télécharge
  juste ses modèles une fois, mis en cache)

## Fonctionnement

Deux étages : une interface graphique **Rust** (egui/eframe) et un **moteur
Python** (`ico_tool`, JSON-lines sur stdio) qui fait le travail d'image avec
Pillow / numpy / scipy / rembg. L'`.ico` est écrit par le côté Rust (entrées
DIB 32 bits + masque AND) : la transparence est respectée à **toutes** les
tailles sous Windows, là où les ICO de Pillow posent problème sous 256 px.

## Installation

### Windows

1. Télécharger `pov-icon-windows.zip` depuis
   [Releases](https://github.com/ArthurReboulSalze/pov-icon/releases), dézipper
   où vous voulez.
2. Lancer `Lancer PovIcon.bat` (ou `pov-icon.exe`).
3. Il faut **Python 3.10+** sur la machine ; au premier lancement, l'application
   vérifie les dépendances et propose de les installer (`pip`) d'un clic.
   Sinon : `pip install -r requirements.txt`.

> L'exécutable n'étant pas signé, SmartScreen peut afficher un avertissement :
> « Informations complémentaires » → « Exécuter quand même ».

### Linux

1. Télécharger `pov-icon-linux.tar.gz` depuis les Releases, puis :

   ```sh
   tar xzf pov-icon-linux.tar.gz
   cd pov-icon
   chmod +x pov-icon
   ./lancer-pov-icon.sh        # ou ./pov-icon
   ```

2. Côté Python : `python3 -m pip install -r requirements.txt`
   (l'application vérifie et vous dit ce qui manque).

Python ≥ 3.10 requis. Les binaires sont construits pour x86_64 (glibc ≥ 2.17).

### Depuis les sources

```sh
git clone https://github.com/ArthurReboulSalze/pov-icon
cd pov-icon/ico-tool-rs
cargo build --release          # Rust 1.95 épinglé via rust-toolchain.toml
../Lancer\ PovIcon.bat         # ou ./lancer-pov-icon.sh
```

## Utilisation

1. Glissez une (ou plusieurs) image(s) sur la fenêtre, ou « Ouvrir des images »
2. Choisissez le détourage (aucun / fond uni / IA) et le recadrage
3. Cochez les formats voulus, nommez l'icône, choisissez le dossier
4. **Exporter** — ou « Traiter la file » pour appliquer les réglages à tout le
   monde

## Légendes (modèles IA)

Le premier usage d'un modèle télécharge ses poids (~40–800 Mo) dans le cache
utilisateur. **BEN3** est recommandé ; les modèles tournent sur CPU (l'accéléro
GPU dépend d'`onnxruntime-directml`, optionnel).

## Licence

[MIT](LICENSE) — © 2026 Arthur Reboul Salze

---

## English summary

**Pov'Icon** converts PNGs into clean icons: **Windows ICO** (guaranteed
transparency at every size), **macOS ICNS**, **Linux hicolor sets**, plus
full-resolution and square PNGs — with background removal (solid colour or
AI via rembg/BEN3), auto/manual cropping, and a batch queue where the first
image's settings apply to all.

Architecture: a light **Rust** (egui/eframe) UI talking JSON-lines over stdio
to a **Python** engine (Pillow / numpy / scipy / rembg). The `.ico` is written
by the Rust side (32-bit DIB entries + AND mask) so Windows honours alpha at
every size. Everything runs locally; only the AI model weights are downloaded
once (user cache).

Requires Python ≥ 3.10 (`pip install -r requirements.txt`, or let the app
install them). Grab `pov-icon-windows.zip` or `pov-icon-linux.tar.gz` from
[Releases](https://github.com/ArthurReboulSalze/pov-icon/releases). MIT
licensed.
