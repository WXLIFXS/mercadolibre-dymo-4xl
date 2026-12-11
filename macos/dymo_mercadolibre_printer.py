#!/usr/bin/env python3
"""
Aplicacion para recortar e imprimir guias PDF en formato termico 4x6.

Flujo:
1. El usuario arrastra un PDF a la ventana.
2. Se toma la primera pagina.
3. Se recorta la parte superior segun el porcentaje elegido.
4. Se crea un PDF temporal 4x6 pulgadas.
5. Se envia una copia a la cola termica seleccionada.
"""

from __future__ import annotations

import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

import pymupdf as fitz

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:  # pragma: no cover - handled visually at runtime
    DND_FILES = None
    TkinterDnD = None

import tkinter as tk
from tkinter import filedialog, messagebox, ttk


DEFAULT_PRINTER_NAME = ""
LABEL_WIDTH_PT = 4 * 72
LABEL_HEIGHT_PT = 6 * 72
MACOS_COMMAND_FALLBACKS = {
    "lp": "/usr/bin/lp",
    "lpstat": "/usr/bin/lpstat",
    "lpoptions": "/usr/bin/lpoptions",
}


@dataclass
class ProcessResult:
    cropped_pdf: Path
    printer_name: str
    lp_output: str


@dataclass
class CropConfig:
    x_percent: float = 5.24
    y_percent: float = 3.37
    width_percent: float = 42.95
    height_percent: float = 66.90
    fill_label: bool = True


class PrinterError(RuntimeError):
    pass


class PdfProcessingError(RuntimeError):
    pass


def normalize_printer_name(name: str) -> str:
    return "".join(ch.lower() for ch in name if ch.isalnum())


def run_command(args: List[str]) -> subprocess.CompletedProcess[str]:
    executable = shutil.which(args[0])
    if not executable and sys.platform == "darwin":
        fallback = MACOS_COMMAND_FALLBACKS.get(args[0])
        if fallback and Path(fallback).is_file():
            executable = fallback
    if not executable:
        raise PrinterError(
            f"No se encontró '{args[0]}'. Instala el cliente CUPS y verifica que esté en PATH."
        )
    return subprocess.run(
        [executable, *args[1:]],
        check=False,
        capture_output=True,
        text=True,
        timeout=12,
    )


def list_printers() -> List[str]:
    printers: List[str] = []
    errors: List[str] = []

    # lpstat is localized on macOS. Prefer commands that return plain names,
    # then fall back to parsing English/Spanish status output.
    commands = [
        ["lpstat", "-e"],
        ["lpstat", "-p"],
        ["lpstat", "-v"],
    ]
    for command in commands:
        result = run_command(command)
        output = (result.stdout or "").strip()
        error = (result.stderr or "").strip()
        if result.returncode != 0:
            if error or output:
                errors.append(error or output)
            continue

        for line in output.splitlines():
            line = line.strip()
            if not line:
                continue

            if command == ["lpstat", "-e"]:
                printers.append(line.split()[0])
                continue

            match = re.search(r"\b(?:printer|impresora)\s+([^\s:]+)", line, re.IGNORECASE)
            if match:
                printers.append(match.group(1))
                continue

            match = re.search(
                r"(?:device for|dispositivo para)\s+([^:]+):",
                line,
                re.IGNORECASE,
            )
            if match:
                printers.append(match.group(1).strip())

    printers = sorted(set(printers))
    if not printers:
        detail = "; ".join(dict.fromkeys(errors)) or "No se pudo consultar CUPS."
        raise PrinterError(detail)
    return printers


def select_queue(names: List[str], requested: str) -> str:
    requested = requested.strip()
    if requested:
        if requested in names:
            return requested
        raise PrinterError("La impresora elegida ya no está disponible. Actualiza la lista.")
    dymo = [n for n in names if "dymo" in normalize_printer_name(n)
            and "4xl" in normalize_printer_name(n)]
    if len(dymo) == 1:
        return dymo[0]
    raise PrinterError("Selecciona una impresora térmica 4×6 de la lista.")


def resolve_printer(requested_name: str) -> str:
    return select_queue(list_printers(), requested_name)


def cups_media_4x6(options: str) -> str:
    """Select an explicit supported portrait form, not the CUPS default."""
    candidates = []
    for line in options.splitlines():
        if not re.match(r"^PageSize(?:/[^:]*)?:", line, flags=re.IGNORECASE):
            continue
        for token in line.split(":",1)[1].split():
            token = token.lstrip("*")
            k = token.casefold()
            if (k in {"w288h432", "4x6", "4x6in", "na_index-4x6_4x6in", "custom.4x6in"}
                    or re.fullmatch(r"[0-9]+_(?:durable_)?4_in_x_6_in", k)
                    or re.fullmatch(r"(?:om_|oe_)?(?:[a-z_-]*_)?10[12](?:\.\d+)?x15[23](?:\.\d+)?mm", k)):
                candidates.append(token)
    if candidates:
        return min(candidates, key=lambda x: (not x.casefold().startswith("1744907"),))
    raise PrinterError("La cola no anuncia formato vertical 4×6. Configúralo en el controlador y vuelve a intentar.")


def crop_first_page_to_4x6(
    input_pdf: Path,
    crop_config: CropConfig,
    output_dir: Optional[Path] = None,
) -> Path:
    if not input_pdf.exists():
        raise PdfProcessingError(f"No existe el archivo: {input_pdf}")
    if input_pdf.suffix.lower() != ".pdf":
        raise PdfProcessingError("El archivo debe ser PDF.")
    if not 1 <= crop_config.width_percent <= 100 or not 1 <= crop_config.height_percent <= 100:
        raise PdfProcessingError("El ancho y alto del recorte deben estar entre 1% y 100%.")

    output_dir = output_dir or Path(tempfile.gettempdir())
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    output_pdf = output_dir / f"mercadolibre_dymo_4x6_{timestamp}.pdf"

    try:
        source = fitz.open(input_pdf)
    except Exception as exc:
        raise PdfProcessingError(f"No se pudo abrir el PDF: {exc}") from exc

    try:
        if source.page_count < 1:
            raise PdfProcessingError("El PDF no tiene paginas.")

        page = source.load_page(0)
        rect = page.rect
        clip = crop_config_to_rect(rect, crop_config)

        target = fitz.open()
        target_page = target.new_page(width=LABEL_WIDTH_PT, height=LABEL_HEIGHT_PT)
        target_rect = fitz.Rect(0, 0, LABEL_WIDTH_PT, LABEL_HEIGHT_PT)

        target_page.show_pdf_page(
            target_rect,
            source,
            0,
            clip=clip,
            keep_proportion=not crop_config.fill_label,
        )
        target.save(output_pdf, garbage=4, deflate=True)
        target.close()
    finally:
        source.close()

    return output_pdf


def crop_config_to_rect(page_rect: fitz.Rect, crop_config: CropConfig) -> fitz.Rect:
    page_width = page_rect.width
    page_height = page_rect.height
    x0 = page_rect.x0 + (page_width * crop_config.x_percent / 100.0)
    y0 = page_rect.y0 + (page_height * crop_config.y_percent / 100.0)
    width = page_width * crop_config.width_percent / 100.0
    height = page_height * crop_config.height_percent / 100.0
    x1 = min(page_rect.x1, x0 + width)
    y1 = min(page_rect.y1, y0 + height)
    if x1 <= x0 or y1 <= y0:
        raise PdfProcessingError("El recorte elegido no es valido.")
    return fitz.Rect(x0, y0, x1, y1)


def rect_to_crop_config(page_rect: fitz.Rect, rect: fitz.Rect, fill_label: bool = True) -> CropConfig:
    return CropConfig(
        x_percent=((rect.x0 - page_rect.x0) / page_rect.width) * 100.0,
        y_percent=((rect.y0 - page_rect.y0) / page_rect.height) * 100.0,
        width_percent=(rect.width / page_rect.width) * 100.0,
        height_percent=(rect.height / page_rect.height) * 100.0,
        fill_label=fill_label,
    )


def detect_label_crop_config(page: fitz.Page, fill_label: bool = True) -> Optional[CropConfig]:
    page_rect = page.rect
    if abs(page_rect.width - 288) <= 5 and abs(page_rect.height - 432) <= 5:
        return CropConfig(0, 0, 100, 100, fill_label)
    candidates: List[fitz.Rect] = []
    for drawing in page.get_drawings():
        rect = drawing.get("rect")
        if not rect:
            continue
        if rect.width < page_rect.width * 0.25 or rect.height < page_rect.height * 0.40:
            continue
        if rect.width > page_rect.width * 0.90 or rect.height > page_rect.height * 0.95:
            continue
        candidates.append(rect)

    if not candidates:
        return None

    best = max(candidates, key=lambda rect: rect.width * rect.height)
    return rect_to_crop_config(page_rect, best, fill_label=fill_label)


def print_pdf(pdf_path: Path, printer_name: str) -> str:
    resolved_printer = resolve_printer(printer_name)
    options = run_command(["lpoptions", "-p", resolved_printer, "-l"])
    if options.returncode != 0:
        raise PrinterError("CUPS no pudo comprobar el tamaño de la cola seleccionada.")
    media = cups_media_4x6(options.stdout)
    with fitz.open(pdf_path) as doc:
        if len(doc) != 1 or abs(doc[0].rect.width - 288) > .5 or abs(doc[0].rect.height - 432) > .5:
            raise PrinterError("La etiqueta debe ser una sola página de 4×6.")
        samples = doc[0].get_pixmap(dpi=72, colorspace=fitz.csGRAY, alpha=False).samples
        if sum(v < 180 for v in samples) < len(samples) * .002:
            raise PrinterError("El recorte parece estar en blanco. Corrígelo en la vista previa.")
    args = ["lp", "-d", resolved_printer, "-n", "1", "-o", f"PageSize={media}",
            "-o", "fit-to-page", str(pdf_path)]
    result = run_command(args)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "Error desconocido al imprimir.").strip()
        raise PrinterError(detail)
    return (result.stdout or result.stderr or "Trabajo enviado a imprimir.").strip()


def process_and_print(
    input_pdf: Path,
    crop_config: CropConfig,
    printer_name: str,
) -> ProcessResult:
    cropped = crop_first_page_to_4x6(input_pdf, crop_config)
    lp_output = print_pdf(cropped, printer_name)
    return ProcessResult(cropped_pdf=cropped, printer_name=resolve_printer(printer_name), lp_output=lp_output)


def parse_dropped_files(raw_data: str, tk_root: tk.Tk) -> List[Path]:
    files = tk_root.tk.splitlist(raw_data)
    return [Path(file) for file in files]


class App:
    def __init__(self) -> None:
        self.dnd_available = False
        if TkinterDnD is None:
            self.root = tk.Tk()
        else:
            class DragRoot(tk.Tk, TkinterDnD.DnDWrapper):
                pass

            self.root = DragRoot()
            try:
                self.root.TkdndVersion = TkinterDnD._require(self.root)
                self.dnd_available = True
            except (RuntimeError, tk.TclError, OSError):
                # Some Linux display servers or CPU architectures have no compatible tkdnd.
                # Tk itself still works, so leave the file chooser available.
                self.root.destroy()
                self.root = tk.Tk()

        self.root.title("Guías PDF a etiqueta 4×6")
        self.root.geometry("980x720")
        self.root.minsize(860, 620)

        self.events: "queue.Queue[Tuple[str, object]]" = queue.Queue()
        self.is_busy = False
        self.selected_pdf: Optional[Path] = None
        self.preview_doc: Optional[fitz.Document] = None
        self.preview_photo: Optional[tk.PhotoImage] = None
        self.preview_scale = 1.0
        self.preview_offset_x = 0
        self.preview_offset_y = 0

        self.printer_var = tk.StringVar(value="")
        self.refreshing_printers = False
        default_crop = CropConfig()
        self.x_var = tk.DoubleVar(value=default_crop.x_percent)
        self.y_var = tk.DoubleVar(value=default_crop.y_percent)
        self.width_var = tk.DoubleVar(value=default_crop.width_percent)
        self.height_var = tk.DoubleVar(value=default_crop.height_percent)
        self.fill_var = tk.BooleanVar(value=default_crop.fill_label)
        self.auto_print_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Arrastra un PDF para ver y ajustar")
        self.last_file_var = tk.StringVar(value="Sin archivo seleccionado")
        self.temp_file_var = tk.StringVar(value="PDF temporal: pendiente")

        self.build_ui()
        self.root.after(0, self.refresh_printers)
        self.root.after(100, self.consume_events)

    def build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=18)
        main.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main, text="Guías PDF → etiqueta térmica 4×6", font=("Helvetica", 17, "bold")).pack(anchor=tk.W)
        ttk.Label(
            main,
            text="Suelta la guia PDF, ajusta el rectangulo rojo si hace falta y manda a imprimir en etiqueta 4x6.",
            wraplength=760,
        ).pack(anchor=tk.W, pady=(6, 14))

        body = ttk.Frame(main)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        self.drop_frame = ttk.Frame(body, padding=8, relief=tk.RIDGE)
        self.drop_frame.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 14))

        self.preview_canvas = tk.Canvas(self.drop_frame, bg="#f4f4f4", highlightthickness=0)
        self.preview_canvas.pack(fill=tk.BOTH, expand=True)
        self.preview_canvas.bind("<Configure>", lambda _event: self.render_preview())

        if self.dnd_available and DND_FILES is not None:
            self.drop_frame.drop_target_register(DND_FILES)
            self.drop_frame.dnd_bind("<<Drop>>", self.handle_drop)
            self.preview_canvas.drop_target_register(DND_FILES)
            self.preview_canvas.dnd_bind("<<Drop>>", self.handle_drop)

        side = ttk.Frame(body)
        side.grid(row=0, column=1, sticky=tk.NS)

        ttk.Button(side, text="Seleccionar PDF...", command=self.pick_pdf).pack(fill=tk.X)
        ttk.Button(side, text="Imprimir etiqueta", command=self.print_selected_pdf).pack(fill=tk.X, pady=(8, 0))
        ttk.Checkbutton(
            side,
            text="Imprimir automaticamente al soltar",
            variable=self.auto_print_var,
        ).pack(anchor=tk.W, pady=(10, 14))

        presets = ttk.LabelFrame(side, text="Formato")
        presets.pack(fill=tk.X, pady=(0, 12))
        ttk.Button(
            presets,
            text="Detectar guia",
            command=self.detect_current_label,
        ).pack(fill=tk.X, padx=8, pady=(8, 4))
        ttk.Button(
            presets,
            text="ML exacto A4",
            command=lambda: self.apply_preset(5.24, 3.37, 42.95, 66.90),
        ).pack(fill=tk.X, padx=8, pady=4)
        ttk.Button(
            presets,
            text="Página completa",
            command=lambda: self.apply_preset(0.0, 0.0, 100.0, 100.0),
        ).pack(fill=tk.X, padx=8, pady=4)
        ttk.Button(
            presets,
            text="Superior completo",
            command=lambda: self.apply_preset(0.0, 0.0, 100.0, 55.0),
        ).pack(fill=tk.X, padx=8, pady=(4, 8))

        controls = ttk.LabelFrame(side, text="Ajuste del recorte")
        controls.pack(fill=tk.X)
        self.add_slider(controls, "Izquierda", self.x_var, 0, 80)
        self.add_slider(controls, "Arriba", self.y_var, 0, 80)
        self.add_slider(controls, "Ancho", self.width_var, 20, 100)
        self.add_slider(controls, "Alto", self.height_var, 20, 100)
        ttk.Checkbutton(
            controls,
            text="Forzar llenado 4x6",
            variable=self.fill_var,
            command=self.render_preview,
        ).pack(anchor=tk.W, padx=8, pady=(8, 8))

        printer_box = ttk.LabelFrame(side, text="Impresora")
        printer_box.pack(fill=tk.X, pady=(12, 0))
        self.printer_box = ttk.Combobox(printer_box, textvariable=self.printer_var, width=28, state="readonly")
        self.printer_box.pack(fill=tk.X, padx=8, pady=(8, 2))
        ttk.Button(printer_box, text="Actualizar impresoras", command=self.refresh_printers).pack(fill=tk.X, padx=8, pady=(2, 8))

        status_box = ttk.Frame(main)
        status_box.pack(fill=tk.X, pady=(14, 0))
        ttk.Label(status_box, textvariable=self.status_var, font=("Helvetica", 13, "bold")).pack(anchor=tk.W)
        ttk.Label(status_box, textvariable=self.last_file_var, wraplength=880).pack(anchor=tk.W, pady=(4, 0))
        ttk.Label(status_box, textvariable=self.temp_file_var, wraplength=880).pack(anchor=tk.W, pady=(4, 0))

        if not self.dnd_available:
            self.status_var.set("Arrastrar no está disponible; usa Seleccionar PDF")

    def refresh_printers(self) -> None:
        if self.refreshing_printers:
            return
        self.refreshing_printers = True
        def scan() -> None:
            try:
                self.events.put(("printers", list_printers()))
            except (OSError, subprocess.SubprocessError, RuntimeError) as error:
                self.events.put(("printers", []))
                self.events.put(("status", str(error)))
        threading.Thread(target=scan, daemon=True).start()

    def add_slider(
        self,
        parent: ttk.Frame,
        label: str,
        variable: tk.DoubleVar,
        from_: float,
        to: float,
    ) -> None:
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, padx=8, pady=(8, 0))
        ttk.Label(row, text=label).pack(anchor=tk.W)
        value_label = ttk.Label(row, text=f"{variable.get():.1f}%", width=7)
        value_label.pack(side=tk.RIGHT)
        ttk.Scale(
            row,
            from_=from_,
            to=to,
            variable=variable,
            orient=tk.HORIZONTAL,
            command=lambda _value, label=value_label, var=variable: self.slider_changed(label, var),
        ).pack(fill=tk.X, pady=(2, 0))

    def slider_changed(self, label: ttk.Label, variable: tk.DoubleVar) -> None:
        label.configure(text=f"{variable.get():.1f}%")
        self.render_preview()

    def apply_preset(self, x: float, y: float, width: float, height: float) -> None:
        self.x_var.set(x)
        self.y_var.set(y)
        self.width_var.set(width)
        self.height_var.set(height)
        self.render_preview()

    def apply_crop_config(self, crop_config: CropConfig) -> None:
        self.x_var.set(crop_config.x_percent)
        self.y_var.set(crop_config.y_percent)
        self.width_var.set(crop_config.width_percent)
        self.height_var.set(crop_config.height_percent)
        self.fill_var.set(crop_config.fill_label)
        self.render_preview()

    def detect_current_label(self) -> None:
        if self.preview_doc is None:
            messagebox.showinfo("Falta PDF", "Primero arrastra o selecciona una guia PDF.")
            return
        detected = detect_label_crop_config(self.preview_doc.load_page(0), fill_label=True)
        if detected is None:
            messagebox.showinfo("No detectado", "No encontre el borde de la guia. Usa los controles manuales.")
            return
        self.apply_crop_config(detected)
        self.status_var.set("Guia detectada; lista para imprimir en 4x6")

    def current_crop_config(self) -> CropConfig:
        x = max(0.0, min(99.0, self.x_var.get()))
        y = max(0.0, min(99.0, self.y_var.get()))
        return CropConfig(
            x_percent=x,
            y_percent=y,
            width_percent=max(1.0, min(100.0 - x, self.width_var.get())),
            height_percent=max(1.0, min(100.0 - y, self.height_var.get())),
            fill_label=self.fill_var.get(),
        )

    def load_pdf_for_preview(self, pdf_path: Path) -> bool:
        self.selected_pdf = None
        if self.preview_doc is not None:
            self.preview_doc.close()
            self.preview_doc = None
        doc = fitz.open(pdf_path)
        if doc.page_count < 1 or doc.needs_pass:
            doc.close()
            raise PdfProcessingError("El PDF está vacío o protegido.")
        self.preview_doc = doc
        detected = detect_label_crop_config(self.preview_doc.load_page(0), fill_label=True)
        if detected is not None:
            self.apply_crop_config(detected)
        else:
            self.apply_crop_config(CropConfig())
        self.selected_pdf = pdf_path
        self.last_file_var.set(f"Archivo: {pdf_path}")
        self.status_var.set("Revisa el rectángulo rojo antes de imprimir" if detected
                            else "Sin detección automática: ajusta el recorte antes de imprimir")
        self.render_preview()
        return detected is not None

    def render_preview(self) -> None:
        if not hasattr(self, "preview_canvas"):
            return
        canvas = self.preview_canvas
        canvas.delete("all")
        if self.preview_doc is None:
            canvas.create_text(
                max(240, canvas.winfo_width() // 2),
                max(180, canvas.winfo_height() // 2),
                text="Arrastra y suelta aqui el PDF",
                font=("Helvetica", 18, "bold"),
                fill="#555555",
            )
            return

        page = self.preview_doc.load_page(0)
        page_rect = page.rect
        canvas_width = max(canvas.winfo_width(), 320)
        canvas_height = max(canvas.winfo_height(), 420)
        self.preview_scale = min((canvas_width - 24) / page_rect.width, (canvas_height - 44) / page_rect.height)
        self.preview_scale = max(self.preview_scale, 0.1)
        pix = page.get_pixmap(matrix=fitz.Matrix(self.preview_scale, self.preview_scale), alpha=False)
        self.preview_photo = tk.PhotoImage(data=pix.tobytes("ppm"))
        self.preview_offset_x = max(12, (canvas_width - pix.width) // 2)
        self.preview_offset_y = max(12, (canvas_height - pix.height - 20) // 2)
        canvas.create_image(self.preview_offset_x, self.preview_offset_y, image=self.preview_photo, anchor=tk.NW)

        clip = crop_config_to_rect(page_rect, self.current_crop_config())
        x0 = self.preview_offset_x + (clip.x0 - page_rect.x0) * self.preview_scale
        y0 = self.preview_offset_y + (clip.y0 - page_rect.y0) * self.preview_scale
        x1 = self.preview_offset_x + (clip.x1 - page_rect.x0) * self.preview_scale
        y1 = self.preview_offset_y + (clip.y1 - page_rect.y0) * self.preview_scale
        canvas.create_rectangle(x0, y0, x1, y1, outline="#ff2d20", width=3)
        canvas.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, outline="#ffffff", width=1)
        canvas.create_text(
            x0 + 8,
            y0 + 8,
            text="Esto se imprimira en 4x6",
            fill="#ff2d20",
            font=("Helvetica", 13, "bold"),
            anchor=tk.NW,
        )

        ratio = clip.width / clip.height
        target_ratio = LABEL_WIDTH_PT / LABEL_HEIGHT_PT
        info = f"Recorte: {clip.width:.0f} x {clip.height:.0f} pt"
        if abs(ratio - target_ratio) > 0.08 and not self.fill_var.get():
            info += " | ajusta ancho/alto para llenar mejor"
        canvas.create_text(self.preview_offset_x, self.preview_offset_y + pix.height + 8, text=info, fill="#333333", anchor=tk.NW)

    def pick_pdf(self) -> None:
        filename = filedialog.askopenfilename(
            title="Selecciona una guia PDF de MercadoLibre",
            filetypes=[("PDF", "*.pdf")],
        )
        if filename:
            self.prepare_pdf(Path(filename))

    def handle_drop(self, event: object) -> None:
        if self.is_busy:
            messagebox.showinfo("En proceso", "Espera a que termine el PDF actual.")
            return
        paths = parse_dropped_files(getattr(event, "data"), self.root)
        pdfs = [path for path in paths if path.suffix.lower() == ".pdf"]
        if not pdfs:
            messagebox.showerror("Archivo no valido", "Arrastra un archivo PDF.")
            return
        self.prepare_pdf(pdfs[0])

    def prepare_pdf(self, pdf_path: Path) -> None:
        try:
            detected = self.load_pdf_for_preview(pdf_path)
            if detected and self.auto_print_var.get():
                self.print_selected_pdf()
        except Exception as exc:
            self.status_var.set("Error")
            messagebox.showerror("No se pudo abrir el PDF", str(exc))

    def print_selected_pdf(self) -> None:
        if self.selected_pdf is None:
            messagebox.showinfo("Falta PDF", "Primero arrastra o selecciona una guia PDF.")
            return
        self.start_job(self.selected_pdf)

    def start_job(self, pdf_path: Path) -> None:
        if self.is_busy:
            return
        if not self.printer_var.get().strip():
            messagebox.showinfo("Elige impresora", "Selecciona una impresora 4×6 en la lista.")
            return
        self.is_busy = True
        self.last_file_var.set(f"Archivo: {pdf_path}")
        self.temp_file_var.set("PDF temporal: pendiente")
        self.status_var.set("Procesando PDF...")

        worker = threading.Thread(
            target=self.run_job,
            args=(pdf_path, self.current_crop_config(), self.printer_var.get().strip()),
            daemon=True,
        )
        worker.start()

    def run_job(self, pdf_path: Path, crop_config: CropConfig, printer_name: str) -> None:
        try:
            cropped_pdf = crop_first_page_to_4x6(pdf_path, crop_config)
            self.events.put(("cropped", cropped_pdf))
            self.events.put(("status", "Imprimiendo..."))
            resolved_printer = resolve_printer(printer_name)
            lp_output = print_pdf(cropped_pdf, resolved_printer)
            self.events.put(
                (
                    "done",
                    ProcessResult(
                        cropped_pdf=cropped_pdf,
                        printer_name=resolved_printer,
                        lp_output=lp_output,
                    ),
                )
            )
        except Exception as exc:
            self.events.put(("error", exc))

    def consume_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "printers":
                    self.refreshing_printers = False
                    self.printer_box["values"] = payload
                    current = self.printer_var.get()
                    self.printer_var.set(current if current in payload else "")
                    if not self.printer_var.get():
                        try:
                            self.printer_var.set(select_queue(payload, ""))
                        except PrinterError:
                            pass
                elif event == "status":
                    self.status_var.set(str(payload))
                elif event == "cropped":
                    self.temp_file_var.set(f"PDF temporal: {payload}")
                elif event == "done":
                    result = payload
                    assert isinstance(result, ProcessResult)
                    self.status_var.set("Listo")
                    self.temp_file_var.set(f"PDF temporal: {result.cropped_pdf}")
                    self.is_busy = False
                    messagebox.showinfo(
                        "Listo",
                        f"Trabajo enviado a {result.printer_name}.\n\n{result.lp_output}",
                    )
                elif event == "error":
                    self.status_var.set("Error")
                    self.is_busy = False
                    messagebox.showerror("No se pudo imprimir", str(payload))
        except queue.Empty:
            pass
        self.root.after(100, self.consume_events)

    def run(self) -> None:
        self.root.mainloop()


def cli(argv: Iterable[str]) -> int:
    args = list(argv)
    if not args:
        App().run()
        return 0

    input_pdf = Path(args[0]).expanduser().resolve()
    default_crop = CropConfig()
    crop_config = CropConfig(
        x_percent=float(os.getenv("DYMO_CROP_X_PERCENT", str(default_crop.x_percent))),
        y_percent=float(os.getenv("DYMO_CROP_Y_PERCENT", str(default_crop.y_percent))),
        width_percent=float(os.getenv("DYMO_CROP_WIDTH_PERCENT", str(default_crop.width_percent))),
        height_percent=float(os.getenv("DYMO_CROP_HEIGHT_PERCENT", str(default_crop.height_percent))),
        fill_label=os.getenv("DYMO_FILL_LABEL", "1") != "0",
    )
    printer_name = os.getenv("DYMO_PRINTER", DEFAULT_PRINTER_NAME)

    print("Procesando PDF...")
    cropped = crop_first_page_to_4x6(input_pdf, crop_config)
    print(f"PDF temporal: {cropped}")
    print("Imprimiendo...")
    resolved = resolve_printer(printer_name)
    output = print_pdf(cropped, resolved)
    print(output)
    print("Listo")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(cli(sys.argv[1:]))
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
