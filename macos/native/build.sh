#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
APP="${1:-$HOME/Applications/MercadoLibre DYMO Seguro.app}"
ENV="$HOME/Library/Application Support/MercadoLibreDymoSeguro/venv"
# Do not overwrite existing installed builds; a distinct destination is required.
if [[ -e "$APP" ]]; then echo "Destino existente: $APP. Elige otro nombre." >&2; exit 1; fi
PYTHON="${PYTHON:-python3}"
"$PYTHON" -m venv "$ENV"
"$ENV/bin/python" -m pip install 'PyMuPDF>=1.24.0,<3'
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp helper.py crop_core.py DYMO.icns "$APP/Contents/Resources/"
xcrun clang -O2 rastercheck.c -lcups -o "$APP/Contents/Resources/rastercheck"
xcrun swiftc -swift-version 5 -O -framework AppKit -framework PDFKit App.swift -o "$APP/Contents/MacOS/DYMO Seguro"
cp Info.plist "$APP/Contents/"
codesign --force --sign - "$APP"
codesign --verify --strict "$APP"
echo "App lista: $APP"
