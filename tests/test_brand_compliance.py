"""Pruebas de cumplimiento con el Manual de Identidad NightRaven v1.0 y WCAG."""

import hashlib
import os
import unittest

from PIL import Image

import theme

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestBrandCompliance(unittest.TestCase):
    def test_original_svgs_sha256_integrity(self):
        expected = {
            "media/brand/originals/logo.svg": "0f965746376af49bd6a3334eeef43abea7c70cf84c5e415f41fad5650fa53481",
            "media/brand/originals/nightraven-mark.svg": "513382cfc6aa3d5e25e5fd1d3ea5f281a9d757d8569ab7e9ff54a61f60d05565",
        }
        for rel_path, expected_hash in expected.items():
            full_path = os.path.join(ROOT_DIR, rel_path)
            self.assertTrue(os.path.exists(full_path), f"Falta archivo oficial: {rel_path}")
            with open(full_path, "rb") as fh:
                actual_hash = hashlib.sha256(fh.read()).hexdigest()
            self.assertEqual(actual_hash, expected_hash, f"Hash alterado en {rel_path}")

    def test_rendered_marks_and_favicon_transparency(self):
        for rel_path in [
            "media/brand/renders/nightraven-mark-dark.png",
            "media/brand/renders/nightraven-mark-light.png",
        ]:
            full_path = os.path.join(ROOT_DIR, rel_path)
            self.assertTrue(os.path.exists(full_path))
            with Image.open(full_path) as im:
                self.assertEqual(im.mode, "RGBA")
                self.assertEqual(im.size, (512, 512))
                self.assertEqual(im.getpixel((0, 0))[3], 0)

        ico_path = os.path.join(ROOT_DIR, "media/favicon.ico")
        self.assertTrue(os.path.exists(ico_path))
        with Image.open(ico_path) as ico:
            sizes = ico.info.get("sizes", set())
            self.assertIn((32, 32), sizes)
            self.assertIn((256, 256), sizes)

        app_icon_path = os.path.join(ROOT_DIR, "media/app-icon.png")
        self.assertTrue(os.path.exists(app_icon_path))
        with Image.open(app_icon_path) as app_im:
            self.assertEqual(app_im.mode, "RGBA")
            self.assertEqual(app_im.size, (1024, 1024))
            self.assertEqual(app_im.getpixel((0, 0))[3], 0)

        icns_path = os.path.join(ROOT_DIR, "media/app-icon.icns")
        self.assertTrue(os.path.exists(icns_path), "Falta media/app-icon.icns")
        self.assertGreater(os.path.getsize(icns_path), 10240)
        with open(icns_path, "rb") as fh:
            self.assertEqual(fh.read(4), b"icns")

        fonts_dir = os.path.join(ROOT_DIR, "media/fonts")
        if os.path.isdir(fonts_dir):
            ttf_files = [f for f in os.listdir(fonts_dir) if f.lower().endswith((".ttf", ".otf"))]
            if ttf_files:
                self.assertTrue(
                    os.path.exists(os.path.join(fonts_dir, "OFL.txt")),
                    "Falta media/fonts/OFL.txt para las fuentes empaquetadas (Manual §05)",
                )

    def test_theme_wcag_contrast_pairs(self):
        # Verificar pares texto/fondo en modo claro (0) y oscuro (1) >= 4.5:1
        pairs = [
            (theme.TEXT_PRIMARY, theme.BG_APP),
            (theme.TEXT_PRIMARY, theme.BG_PANEL),
            (theme.TEXT_PRIMARY, theme.BG_CARD),
            (theme.TEXT_PRIMARY, theme.BG_CONTROL),
            (theme.TEXT_SECONDARY, theme.BG_PANEL),
            (theme.TEXT_SECONDARY, theme.BG_CARD),
            (theme.TEXT_MUTED, theme.BG_PANEL),
            (theme.TEXT_ACCENT, theme.BG_PANEL),
            (theme.TEXT_ACCENT, theme.BG_CARD),
            (theme.STATUS_OK_TEXT, theme.STATUS_OK_BG),
            (theme.STATUS_WARN_TEXT, theme.STATUS_WARN_BG),
            (theme.STATUS_ERR_TEXT, theme.STATUS_ERR_BG),
        ]
        for mode_idx, mode_name in [(0, "Light"), (1, "Dark")]:
            for fg_pair, bg_pair in pairs:
                ratio = theme.contrast_ratio_hex(fg_pair[mode_idx], bg_pair[mode_idx])
                self.assertGreaterEqual(
                    ratio,
                    4.5,
                    f"Contraste insuficiente en {mode_name}: {fg_pair[mode_idx]} sobre {bg_pair[mode_idx]} = {ratio:.2f}",
                )

        # Verificar que Azure y Crimson en botón sólido usen texto blanco >= 4.5:1
        self.assertGreaterEqual(theme.contrast_ratio_hex(theme.PAPER, theme.AZURE), 4.5)
        self.assertGreaterEqual(theme.contrast_ratio_hex(theme.PAPER, theme.CRIMSON), 4.5)

    def test_readable_text_on_all_presets(self):
        for name, preset in theme.PRESET_THEMES.items():
            for key in ("module", "back", "fframe", "fcenter"):
                bg = preset[key]
                fg = theme.readable_text_on(bg)
                ratio = theme.contrast_ratio_hex(fg, bg)
                self.assertGreaterEqual(ratio, 4.5, f"Preset {name}/{key} sin texto legible")

    def test_font_resolver_fallbacks(self):
        resolver = theme.FontResolver(["Arial", "Menlo"])
        self.assertEqual(resolver.sans_family, "Arial")
        self.assertTrue(resolver.sans_is_fallback)
        self.assertEqual(resolver.mono_family, "Menlo")
        self.assertTrue(resolver.mono_is_fallback)


if __name__ == "__main__":
    unittest.main()
