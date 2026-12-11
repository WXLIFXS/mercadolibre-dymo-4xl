"""Exercise crop/detection and Windows preflight without opening a print queue."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "windows"))
import win_print

def load(platform):
    name = f"{platform}_app"
    spec = importlib.util.spec_from_file_location(name, ROOT / platform / "dymo_mercadolibre_printer.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

class Smoke(unittest.TestCase):
    def test_crop_both_platforms(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root / "guia-sintetica.pdf"
            with fitz.open() as doc:
                page = doc.new_page(width=595, height=842)
                page.draw_rect(fitz.Rect(31, 28, 287, 592), color=(0, 0, 0), width=2)
                page.insert_text((50, 65), "ETIQUETA DE PRUEBA", fontsize=11)
                for i in range(0, 100, 4):
                    page.draw_line((50 + i, 155), (50 + i, 315), color=(0, 0, 0), width=1)
                page.insert_text((330, 100), "FUERA DEL RECORTE", fontsize=12)
                doc.save(p)
            for platform in ("macos", "windows"):
                with self.subTest(platform=platform), fitz.open(p) as doc:
                    app = load(platform)
                    crop = app.detect_label_crop_config(doc[0])
                    self.assertIsNotNone(crop)
                    output = app.crop_first_page_to_4x6(p, crop, root)
                    with fitz.open(output) as label:
                        self.assertEqual(len(label), 1)
                        self.assertEqual(tuple(label[0].rect), (0, 0, 288, 432))
                        self.assertIn("ETIQUETA DE PRUEBA", label[0].get_text())
                        self.assertNotIn("FUERA DEL RECORTE", label[0].get_text())
                    self.assertEqual(len(win_print.rasterize(output, root / "label.png")), 64)

    def test_queue_never_silently_falls_back(self):
        names = ["Zebra ZD421", "DYMO LabelWriter 4XL"]
        for fn in (load("macos").select_queue, win_print.find_queue):
            self.assertEqual(fn(names, ""), names[1])
            self.assertEqual(fn(names, names[0]), names[0])
            with self.assertRaises(RuntimeError):
                fn(names, "Old Zebra")
            with self.assertRaises(RuntimeError):
                fn(["Zebra ZD421"], "")
            with self.assertRaises(RuntimeError):
                fn([names[1], names[1] + " copy"], "")

    def test_formats_and_manual_fallback(self):
        for name in ("macos", "windows"):
            app = load(name)
            self.assertEqual(app.cups_media_4x6("PageSize/Media Size: *w296h452 1744907_4_in_x_6_in"), "1744907_4_in_x_6_in")
            self.assertEqual(app.cups_media_4x6("PageSize/Media Size: *Letter w288h432"), "w288h432")
            with self.assertRaises(RuntimeError):
                app.cups_media_4x6("PageSize/Media Size: *Letter Custom.WIDTHxHEIGHT")
            with fitz.open() as pdf:
                page = pdf.new_page(width=288, height=432)
                self.assertEqual(app.detect_label_crop_config(page).width_percent, 100)
                letter = pdf.new_page(width=612, height=792)
                letter.insert_text((300,400), "Etiqueta sin marco", fontsize=15)
                self.assertIsNone(app.detect_label_crop_config(letter))
                self.assertEqual(tuple(round(x, 3) for x in app.crop_config_to_rect(letter.rect, app.CropConfig(40,45,35,25,False))), (244.8,356.4,459.0,554.4))

    def test_macos_spooler_flags_without_printing(self):
        app = load("macos")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "etiqueta-sintetica.pdf"
            with fitz.open() as doc:
                page = doc.new_page(width=288, height=432)
                page.draw_rect(fitz.Rect(20,20,180,200), fill=(0,0,0))
                doc.save(p)
            results = [CompletedProcess([],0,"PageSize/Media Size: *Letter w288h432",""),
                       CompletedProcess([],0,"mocked job","")]
            with patch.object(app,"list_printers",return_value=["Zebra ZD421"]), patch.object(app,"run_command",side_effect=results) as cmd:
                self.assertEqual(app.print_pdf(p,"Zebra ZD421"),"mocked job")
                self.assertEqual(cmd.call_args.args[0],
                    ["lp","-d","Zebra ZD421","-n","1","-o","PageSize=w288h432","-o","fit-to-page",str(p)])
            with patch.object(app,"list_printers",return_value=["Zebra ZD421"]), patch.object(app,"run_command",return_value=CompletedProcess([],0,"PageSize/Media Size: *Letter","")) as cmd:
                with self.assertRaises(RuntimeError):
                    app.print_pdf(p,"Zebra ZD421")
                self.assertEqual(cmd.call_count,1)

    def test_windows_refuses_blank_and_duplicate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db = root / "jobs.sqlite3"
            p = root / "blank.pdf"
            with fitz.open() as doc:
                doc.new_page(width=288, height=432)
                doc.save(p)
            with self.assertRaisesRegex(RuntimeError, "blanco"):
                win_print.rasterize(p, root / "label.png")
            self.assertTrue(win_print.claim(db, "fake"))
            self.assertFalse(win_print.claim(db, "fake"))
            win_print.finish(db, "fake", "sent")
            self.assertFalse(win_print.claim(db, "fake"))
            self.assertEqual(win_print.find_queue(["Microsoft Print to PDF", "DYMO LabelWriter 4XL"], ""), "DYMO LabelWriter 4XL")

if __name__ == "__main__":
    unittest.main()
