"""Exercise crop/detection and Windows preflight without opening a print queue."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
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
