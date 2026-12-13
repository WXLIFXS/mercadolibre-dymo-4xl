"""Build releases on Windows x64 with Python 3.12 and official Inno Setup."""
import argparse
import hashlib
from pathlib import Path
import platform
import re
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[2]
NAMES = ("Guias-Termicas-4x6-Windows-x64-Setup.exe", "Guias-Termicas-4x6-Portable.exe")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iscc", type=Path, required=True, help="Path to official ISCC.exe")
    parser.add_argument("--version", default="1.1.0")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error("Use a version like 1.1.0.")
    if platform.system() != "Windows" or platform.machine() != "AMD64" or sys.version_info[:2] != (3, 12):
        parser.error("Build on Windows with Python 3.12 x64.")
    iscc = args.iscc.resolve(strict=True)
    environment = ROOT / ".venv-release"
    python = environment / "Scripts/python.exe"
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(environment)
    def run(*command):
        subprocess.run(command, cwd=ROOT, check=True)

    run(python, "-m", "pip", "install", "--require-hashes", "--only-binary=:all:", "-r", ROOT / "windows/installer/requirements-build.txt")
    run(python, ROOT / "tests/smoke.py")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        parser.error("LICENSE.txt is missing. Use the official Python distribution.")
    run(python, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onefile", "--noupx",
        "--name", "Guias-Termicas-4x6-Portable", "--specpath", ROOT / "build",
        "--collect-all", "tkinterdnd2", "--copy-metadata", "pymupdf",
        "--copy-metadata", "tkinterdnd2", "--add-data", f"{python_license}:licenses/python",
        "--add-data", f"{ROOT / 'LICENSE'}:licenses/project", ROOT / "windows/dymo_mercadolibre_printer.py")
    run(iscc, f"/DAppVersion={args.version}", ROOT / "windows/installer/setup.iss")
    hashes = []
    for name in NAMES:
        with (ROOT / "dist" / name).open("rb") as stream:
            hashes.append(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {name}")
    (ROOT / "dist/SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
