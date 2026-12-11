#!/usr/bin/env python3
"""Start the shared CUPS application on Linux."""
from pathlib import Path
import runpy
import sys


def main():
    if not sys.platform.startswith("linux"):
        raise SystemExit("Este iniciador es para Linux.")
    if len(sys.argv) > 1:
        if sys.argv[1:] == ["--help"]:
            print("Uso: python linux/dymo_mercadolibre_printer.py\nAbre la aplicación gráfica. Elige el PDF dentro de la ventana.")
            return
        raise SystemExit("Usa el selector de archivos de la ventana; no se envían guías por argumentos.")
    app = Path(__file__).resolve().parents[1] / "macos" / "dymo_mercadolibre_printer.py"
    runpy.run_path(str(app), run_name="__main__")


if __name__ == "__main__":
    main()
