"""Pruebas unitarias para importación y exportación masiva asíncrona."""

import os
import tempfile
import threading
import unittest

import bulk_export


class TestBulkExport(unittest.TestCase):
    def test_slugify_filename(self):
        self.assertEqual(bulk_export.slugify_filename("https://www.Ejemplo.com/Ruta 1?a=2"), "ejemplo-com-ruta-1-a-2")
        self.assertEqual(bulk_export.slugify_filename("Menú Café"), "menu-cafe")
        self.assertEqual(bulk_export.slugify_filename("   "), "item")
        self.assertLessEqual(len(bulk_export.slugify_filename("a" * 80, max_len=20)), 20)

    def test_parse_bulk_entries_supports_optional_labels(self):
        raw = "\nMesa 01 | https://ejemplo.com/1\nhttps://ejemplo.com/2\n  \n"
        parsed = bulk_export.parse_bulk_entries(raw)
        self.assertEqual(
            parsed,
            [
                ("Mesa 01", "https://ejemplo.com/1"),
                (None, "https://ejemplo.com/2"),
            ],
        )

    def test_import_bulk_file_csv_and_txt(self):
        with tempfile.TemporaryDirectory() as td:
            csv_path = os.path.join(td, "lote.csv")
            with open(csv_path, "w", encoding="utf-8") as fh:
                fh.write("Nombre,URL\nMesa 1,https://ejemplo.com/1\nMesa 2,https://ejemplo.com/2\n")
            entries = bulk_export.import_bulk_file(csv_path)
            self.assertEqual(
                entries,
                [("Mesa 1", "https://ejemplo.com/1"), ("Mesa 2", "https://ejemplo.com/2")],
            )

            txt_path = os.path.join(td, "lote.txt")
            with open(txt_path, "w", encoding="utf-8") as fh:
                fh.write("https://ejemplo.com/a\nEtiqueta | https://ejemplo.com/b\n")
            txt_entries = bulk_export.import_bulk_file(txt_path)
            self.assertEqual(
                txt_entries,
                [(None, "https://ejemplo.com/a"), ("Etiqueta", "https://ejemplo.com/b")],
            )

    def test_build_unique_filename_avoids_collisions(self):
        used = set()
        f1 = bulk_export.build_unique_filename(1, "Mesa", "https://a.com", ".png", used)
        f2 = bulk_export.build_unique_filename(1, "Mesa", "https://a.com", ".png", used)
        self.assertEqual(f1, "qr_001_mesa.png")
        self.assertEqual(f2, "qr_001_mesa_2.png")

    def test_run_bulk_export_png_svg_progress_and_cancel(self):
        entries = [
            ("Alfa", "https://ejemplo.com/1"),
            ("Beta", "https://ejemplo.com/2"),
            ("Gamma", "https://ejemplo.com/3"),
        ]
        render_kwargs = {"target_resolution": 300}
        svg_kwargs = {"back_color": "#ffffff", "module_color": "#111827"}

        with tempfile.TemporaryDirectory() as td:
            ticks = []
            res_png = bulk_export.run_bulk_export(
                entries=entries,
                dir_path=td,
                fmt="PNG",
                render_kwargs=render_kwargs,
                svg_kwargs=svg_kwargs,
                on_progress=lambda d, t, f: ticks.append((d, t, f)),
            )
            self.assertFalse(res_png["cancelled"])
            self.assertEqual(res_png["exported"], 3)
            self.assertEqual(len(ticks), 3)
            for fp in res_png["files"]:
                self.assertTrue(os.path.exists(fp))

            svg_dir = os.path.join(td, "svg")
            os.makedirs(svg_dir)
            res_svg = bulk_export.run_bulk_export(
                entries=entries[:2],
                dir_path=svg_dir,
                fmt="SVG",
                render_kwargs=render_kwargs,
                svg_kwargs=svg_kwargs,
            )
            self.assertEqual(res_svg["exported"], 2)
            self.assertTrue(res_svg["files"][0].endswith(".svg"))

            # Cancelación en vuelo después del primer archivo
            cancel_dir = os.path.join(td, "cancel")
            os.makedirs(cancel_dir)
            ev = threading.Event()

            def _cancel_after_one(done, _tot, _fn):
                if done >= 1:
                    ev.set()

            res_cancel = bulk_export.run_bulk_export(
                entries=entries,
                dir_path=cancel_dir,
                fmt="PNG",
                render_kwargs=render_kwargs,
                svg_kwargs=svg_kwargs,
                cancel_event=ev,
                on_progress=_cancel_after_one,
            )
            self.assertTrue(res_cancel["cancelled"])
            self.assertEqual(res_cancel["exported"], 1)


if __name__ == "__main__":
    unittest.main()
