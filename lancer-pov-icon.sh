#!/bin/sh
# Lance Pov'Icon : binaire à la racine (paquet release) ou build local.
cd "$(dirname "$0")" || exit 1
if [ -x ./pov-icon ]; then
    exec ./pov-icon
fi
exec ./ico-tool-rs/target/release/pov-icon
