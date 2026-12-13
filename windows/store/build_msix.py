"""Build an unsigned, x64 desktop MSIX from the portable release executable."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://schemas.microsoft.com/appx/manifest/foundation/windows10"
UAP = "http://schemas.microsoft.com/appx/manifest/uap/windows10"
CAP = "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
EXE = "Guias-Termicas-4x6.exe"


def manifest(name, publisher, publisher_display, display, version):
    for prefix, uri in (("", BASE), ("uap", UAP), ("rescap", CAP)):
        ET.register_namespace(prefix, uri)
    root = ET.Element(f"{{{BASE}}}Package", IgnorableNamespaces="uap rescap")

    def sub(parent, tag, uri=BASE, **attrs):
        return ET.SubElement(parent, f"{{{uri}}}{tag}", attrs)

    sub(root, "Identity", Name=name, Publisher=publisher, Version=version, ProcessorArchitecture="x64")
    props = sub(root, "Properties")
    sub(props, "DisplayName").text = display
    sub(props, "PublisherDisplayName").text = publisher_display
    sub(props, "Logo").text = "Assets\\StoreLogo.png"
    sub(sub(root, "Dependencies"), "TargetDeviceFamily", Name="Windows.Desktop",
        MinVersion="10.0.19041.0", MaxVersionTested="10.0.26100.0")
    sub(sub(root, "Resources"), "Resource", Language="es-MX")
    app = sub(sub(root, "Applications"), "Application", Id="App", Executable=EXE,
              EntryPoint="Windows.FullTrustApplication")
    sub(app, "VisualElements", UAP, DisplayName=display, Description="Recorta e imprime guías PDF en etiquetas 4 × 6.",
        Square150x150Logo="Assets\\Square150x150Logo.png", Square44x44Logo="Assets\\Square44x44Logo.png",
        BackgroundColor="transparent")
    sub(sub(root, "Capabilities"), "Capability", CAP, Name="runFullTrust")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def logo(size):
    """Draw a printer with a barcode label; render RGBA PNG without dependencies."""
    palette = ((0, 0, 0, 0), (7, 77, 83, 255), (238, 254, 253, 255), (8, 93, 102, 255), (58, 224, 176, 255))

    def pixel(x, y):
        x, y = (x + .5) / size, (y + .5) / size
        cx, cy = max(.21 - x, 0, x - .79), max(.21 - y, 0, y - .79)
        v = int(cx * cx + cy * cy < .15 * .15)
        if .33 < x < .67 and .24 < y < .44: v = 2
        if .23 < x < .77 and .38 < y < .69: v = 2
        if .29 < x < .71 and .51 < y < .66: v = 3
        if .67 < x < .72 and .41 < y < .46: v = 4
        if .34 < x < .66 and .56 < y < .77: v = 2
        if .6 < y < .72 and any(a < x < b for a, b in ((.38,.41),(.43,.45),(.47,.52),(.54,.56),(.58,.62))): v = 3
        return bytes(palette[v])

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\0" + b"".join(pixel(x, y) for x in range(size)) for y in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


LOGOS = {"StoreLogo.png": 50, "Square150x150Logo.png": 150, "Square44x44Logo.png": 44}


def check_pe(exe):
    with exe.open("rb") as f:
        header = f.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise ValueError("Input is not an executable.")
        f.seek(struct.unpack_from("<I", header, 60)[0])
        if f.read(6) != b"PE\0\0\x64\x86":
            raise ValueError("Input must be a Windows x64 PE executable.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--makeappx", required=True, type=Path)
    p.add_argument("--exe", required=True, type=Path, help="Portable x64 executable generated from this checkout.")
    p.add_argument("--output-dir", type=Path, default=ROOT / "dist/store")
    p.add_argument("--version", default="1.1.0.0")
    p.add_argument("--identity-name")
    p.add_argument("--publisher")
    p.add_argument("--publisher-display-name")
    p.add_argument("--display-name")
    p.add_argument("--test", action="store_true", help="Use a synthetic manifest; only verify a disposable package.")
    a = p.parse_args()
    identities = (a.identity_name, a.publisher, a.publisher_display_name, a.display_name)
    if a.test and any(identities):
        p.error("--test cannot be used with real identity values.")
    if not a.test and not all(identities):
        p.error("Copy all four identity/display fields from Partner Center or use --test.")
    if not re.fullmatch(r"[1-9][0-9]*\.[0-9]+\.[0-9]+\.0", a.version) or any(
            int(v) > 65535 for v in a.version.split(".")):
        p.error("Use four version parts, major > 0, last = 0, each <= 65535.")
    if a.test:
        identities = ("Synthetic.Packaging.Fixture", "CN=MSIX packaging test fixture",
                      "Packaging test fixture", "Guías Térmicas 4x6 (prueba)")
    if not re.fullmatch(r"[A-Za-z0-9.-]{3,50}", identities[0]):
        p.error("Invalid Package/Identity/Name.")
    makeappx, exe = (path.resolve(strict=True) for path in (a.makeappx, a.exe))
    check_pe(exe)
    with exe.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").digest()
    with tempfile.TemporaryDirectory(prefix="guias-msix-") as tmp:
        tmp = Path(tmp)
        files = tmp / "package"
        assets = files / "Assets"
        assets.mkdir(parents=True)
        m = manifest(*identities, a.version)
        (files / "AppxManifest.xml").write_bytes(m)
        shutil.copyfile(exe, files / EXE)
        shutil.copyfile(ROOT / "LICENSE", files / "LICENSE.txt")
        for filename, size in LOGOS.items():
            (assets / filename).write_bytes(logo(size))
        package = tmp / "package.msix"
        subprocess.run([makeappx, "pack", "/d", files, "/p", package], check=True)
        extracted = tmp / "unpacked"
        subprocess.run([makeappx, "unpack", "/p", package, "/d", extracted], check=True)
        with zipfile.ZipFile(package) as z:
            if z.testzip() is not None or "AppxBlockMap.xml" not in z.namelist():
                raise ValueError("Package CRC / AppxBlockMap validation failed.")
            if "AppxSignature.p7x" in z.namelist():
                raise ValueError("Unexpected signature.")
        actual = ET.parse(extracted / "AppxManifest.xml").getroot().find(f"{{{BASE}}}Identity")
        expected = {"Name": identities[0], "Publisher": identities[1], "Version": a.version, "ProcessorArchitecture": "x64"}
        if actual is None or actual.attrib != expected:
            raise ValueError("Unpacked identity mismatch.")
        with (extracted / EXE).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").digest() != digest:
                raise ValueError("Executable changed during packaging.")
        for filename, size in LOGOS.items():
            if (extracted / "Assets" / filename).read_bytes() != logo(size):
                raise ValueError(f"Logo changed during packaging: {filename}")
        if a.test:
            print("Verified: MakeAppx pack/unpack, identity, CRC, assets and byte-identical payload. No package persisted or installed.")
        else:
            a.output_dir.mkdir(parents=True, exist_ok=True)
            output = a.output_dir / f"Guias-Termicas-4x6_{a.version}_x64_UNSIGNED.msix"
            with package.open("rb") as source, output.open("xb") as target:
                shutil.copyfileobj(source, target)
            with output.open("rb") as stream:
                print(f"Unsigned: {output}\nSHA256: {hashlib.file_digest(stream, 'sha256').hexdigest()}")


if __name__ == "__main__":
    main()
