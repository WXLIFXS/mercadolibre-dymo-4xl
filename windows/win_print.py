"""Windows spooler bridge. All arguments reach PowerShell as environment data."""
import hashlib
from contextlib import closing
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import pymupdf as fitz

COMMON = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Drawing
"""
LIST = COMMON + r"""
[Drawing.Printing.PrinterSettings]::InstalledPrinters | ForEach-Object { [Console]::WriteLine($_) }
"""
SUBMIT = COMMON + r"""
$submitted=$false
try {
    $d=[Drawing.Printing.PrintDocument]::new()
    $d.PrinterSettings.PrinterName=$env:ML_DYMO_QUEUE
    if (-not $d.PrinterSettings.IsValid) { throw 'No se encontró la cola de impresión seleccionada.' }
    $d.PrinterSettings.Copies=1
    $d.DocumentName=$env:ML_DYMO_JOB
    $d.PrintController=[Drawing.Printing.StandardPrintController]::new()
    $d.DefaultPageSettings.Landscape=$false
    $d.DefaultPageSettings.Margins=[Drawing.Printing.Margins]::new(0,0,0,0)
    $paper=$d.PrinterSettings.PaperSizes | Where-Object {
        [Math]::Abs($_.Width-400) -le 6 -and [Math]::Abs($_.Height-600) -le 6
    } | Select-Object -First 1
    if (-not $paper) { throw 'El controlador no ofrece papel 4×6 pulgadas. Configura un formato vertical de 102×152 mm y vuelve a intentar.' }
    $d.DefaultPageSettings.PaperSize=$paper
    $img=[Drawing.Image]::FromFile($env:ML_DYMO_RASTER)
    $d.add_PrintPage({
        param($sender,$e)
        $bounds=$e.Graphics.VisibleClipBounds
        if ($bounds.Width -lt 350 -or $bounds.Height -lt 520 -or $bounds.Width -gt 410 -or $bounds.Height -gt 610) {
            throw 'El controlador no aplicó un área imprimible 4×6.'
        }
        $e.Graphics.DrawImage($img,$bounds)
        $e.HasMorePages=$false
    })
    $submitted=$true
    $d.Print()
    [Console]::WriteLine("Trabajo de una copia enviado a Windows.")
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    if ($submitted) { exit 3 } else { exit 2 }
} finally {
    if ($img) { $img.Dispose() }
    if ($d) { $d.Dispose() }
}
"""

def powershell(script, **env):
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    return subprocess.run([str(exe), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
                          env={**os.environ, **env}, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

def printers():
    r = powershell(LIST)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "Windows no pudo listar las impresoras.")
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]

def find_queue(names, requested):
    def dymo(name):
        v = re.sub(r"[^a-z0-9]", "", name.casefold())
        return "dymo" in v and "4xl" in v
    requested = requested.strip()
    if requested:
        if requested in names:
            return requested
        raise RuntimeError("La impresora elegida ya no está disponible. Actualiza la lista.")
    choices = [n for n in names if dymo(n)]
    if len(choices) == 1:
        return choices[0]
    raise RuntimeError("Selecciona una impresora térmica 4×6 de la lista.")

def claim(db, digest):
    with closing(sqlite3.connect(db)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS jobs (digest TEXT PRIMARY KEY, state TEXT NOT NULL)")
        row = c.execute("INSERT OR IGNORE INTO jobs VALUES (?, 'pending')", (digest,))
        return row.rowcount == 1

def finish(db, digest, state):
    with closing(sqlite3.connect(db)) as c, c:
        if state == "preflight":
            c.execute("DELETE FROM jobs WHERE digest=? AND state='pending'", (digest,))
        else:
            c.execute("UPDATE jobs SET state=? WHERE digest=?", (state, digest))

def rasterize(pdf, out):
    with fitz.open(pdf) as doc:
        if len(doc) != 1 or abs(doc[0].rect.width-288) > .5 or abs(doc[0].rect.height-432) > .5:
            raise RuntimeError("La etiqueta debe ser una sola página de 4×6.")
        p = doc[0].get_pixmap(dpi=300, colorspace=fitz.csGRAY, alpha=False)
        count = sum(v < 180 for v in p.samples)
        if count < p.width * p.height * .002:
            raise RuntimeError("El recorte parece estar en blanco. Corrígelo en la vista previa.")
        digest = hashlib.sha256(p.samples).hexdigest()
        doc[0].get_pixmap(dpi=300, alpha=False).save(out)
    return digest

def print_label(pdf, queue_name, original_pdf=None):
    queue_name = find_queue(printers(), queue_name)
    state = Path(os.environ["LOCALAPPDATA"]) / "MercadoLibre-DYMO-4XL"
    state.mkdir(parents=True, exist_ok=True)
    db = state / "impresiones.sqlite3"
    with tempfile.TemporaryDirectory(prefix="ml_dymo_") as folder:
        raster = Path(folder) / "label.png"
        normalized = rasterize(pdf, raster)
        # Byte-identical input is never sent twice, even if the crop is changed.
        digest = normalized
        if original_pdf:
            with original_pdf.open("rb") as fh:
                digest = hashlib.file_digest(fh, "sha256").hexdigest()
        if not claim(db, digest):
            raise RuntimeError("Esta guía ya se envió o quedó pendiente de confirmar. Revisa la cola de Windows; no se enviará otra copia.")
        try:
            r = powershell(SUBMIT, ML_DYMO_QUEUE=queue_name, ML_DYMO_RASTER=str(raster),
                           ML_DYMO_JOB="Etiqueta 4x6 " + digest[:10])
        except (subprocess.TimeoutExpired, OSError) as e:
            raise RuntimeError("No se pudo confirmar el envío. Revisa la cola antes de volver a imprimir.") from e
        if r.returncode == 2:
            finish(db, digest, "preflight")
        if r.returncode:
            raise RuntimeError((r.stderr.strip() or "Windows no confirmó la impresión.")[:650])
        finish(db, digest, "sent")
        return r.stdout.strip()
