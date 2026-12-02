"""Pruebas unitarias del sistema híbrido de personalización de marca (brand.json + override)."""

import os
import tempfile
import unittest

from PIL import Image

import brand
import storage
import theme

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestBrandCustomization(unittest.TestCase):
    def test_load_base_brand_reads_default_nightraven_json(self):
        cfg = brand.load_base_brand(os.path.join(ROOT_DIR, "brand.json"))
        self.assertEqual(cfg["brand_name"], "NightRaven")
        self.assertEqual(cfg["app_subtitle"], "QR Studio")
        self.assertEqual(cfg["window_title"], "NightRaven · QR Studio")
        self.assertEqual(cfg["footer_signature"], "Erick David Mejía Pérez · NightRaven")
        self.assertEqual(cfg["accent_color"].upper(), theme.AZURE.upper())
        self.assertEqual(cfg["secondary_color"].upper(), theme.CRIMSON.upper())

    def test_load_base_brand_recovers_from_corrupt_json(self):
        with tempfile.TemporaryDirectory() as td:
            bad_path = os.path.join(td, "brand.json")
            with open(bad_path, "w", encoding="utf-8") as fh:
                fh.write("{corrupt json")
            cfg = brand.load_base_brand(bad_path)
            self.assertEqual(cfg["brand_name"], "NightRaven")
            self.assertEqual(cfg["accent_color"].upper(), theme.AZURE.upper())

    def test_validate_brand_accent_enforces_wcag_aa(self):
        self.assertEqual(brand.validate_brand_accent("#2563EB"), (True, ""))
        self.assertEqual(brand.validate_brand_accent("#047857"), (True, ""))

        ok_yellow, msg_yellow = brand.validate_brand_accent("#FACC15")
        self.assertFalse(ok_yellow)
        self.assertIn("4.5:1", msg_yellow)

        ok_light, _ = brand.validate_brand_accent("#CBD5E1")
        self.assertFalse(ok_light)

        ok_bad, _ = brand.validate_brand_accent("azul")
        self.assertFalse(ok_bad)

    def test_resolve_effective_brand_partial_override_and_invalid_accent_fallback(self):
        base = brand.load_base_brand(os.path.join(ROOT_DIR, "brand.json"))

        with tempfile.TemporaryDirectory() as td:
            logo_file = os.path.join(td, "acme.png")
            Image.new("RGBA", (64, 64), (4, 120, 87, 255)).save(logo_file)

            eff = brand.resolve_effective_brand(
                base,
                {
                    "brand_name": "Acme Studio",
                    "app_subtitle": "Codes",
                    "footer_signature": "Acme Design Team",
                    "accent_color": "#047857",
                    "secondary_color": "#0F172A",
                    "custom_logo_path": logo_file,
                },
            )
            self.assertTrue(eff["is_custom"])
            self.assertTrue(eff["has_custom_logo"])
            self.assertEqual(eff["window_title"], "Acme Studio · Codes")
            self.assertEqual(eff["default_caption"], "Acme Studio · Codes")
            self.assertEqual(eff["accent_color"], "#047857")
            self.assertNotEqual(eff["accent_hover"], "#047857")
            self.assertEqual(eff["custom_logo_path"], logo_file)

            # Acento con contraste insuficiente en disco debe hacer fallback seguro al base
            bad_accent_eff = brand.resolve_effective_brand(base, {"accent_color": "#FDE047"})
            self.assertEqual(bad_accent_eff["accent_color"].upper(), theme.AZURE.upper())

    def test_storage_persists_brand_override_and_custom_logo(self):
        with tempfile.TemporaryDirectory() as td:
            st = storage.StudioStorage(base_dir=td)
            src_logo = os.path.join(td, "src_brand.png")
            Image.new("RGB", (80, 80), (4, 120, 87)).save(src_logo)

            saved_logo = st.save_custom_brand_logo(src_logo)
            self.assertTrue(os.path.isfile(saved_logo))
            with Image.open(saved_logo) as im:
                self.assertEqual(im.mode, "RGBA")

            st.save_settings(
                {
                    "appearance_mode": "Dark",
                    "brand_override": {
                        "brand_name": "Mi Marca",
                        "accent_color": "#047857",
                        "custom_logo_path": saved_logo,
                    },
                }
            )
            loaded = st.load_settings()
            self.assertEqual(loaded["brand_override"]["brand_name"], "Mi Marca")
            self.assertEqual(loaded["brand_override"]["custom_logo_path"], saved_logo)

            st.clear_custom_brand_logo()
            self.assertFalse(os.path.exists(saved_logo))


if __name__ == "__main__":
    unittest.main()
