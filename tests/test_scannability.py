"""Pruebas reales de decodificación QR con zxing-cpp y validación de iconos 512x512."""

import os
import unittest

from PIL import Image

import payloads
import qrDinamico
import theme
import verifier

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestScannability(unittest.TestCase):
    def test_decoder_is_available(self):
        self.assertTrue(verifier.is_decoder_available())

    def test_all_presets_are_scannable(self):
        sample = "https://ejemplo.com/nightraven"
        for name, preset in theme.PRESET_THEMES.items():
            img = qrDinamico.makeQRDinamico(
                data=sample,
                back_color=preset["back"],
                module_color=preset["module"],
                finder_frame_color=preset["fframe"],
                finder_center_color=preset["fcenter"],
                module_shape=preset["mshape"],
                finder_frame_shape=preset["ffshape"],
                finder_center_shape=preset["fcshape"],
                target_resolution=600,
            )
            res = verifier.verify_qr_image(img, expected_data=sample)
            self.assertTrue(res["matches"], f"Preset '{name}' no decodificó correctamente: {res}")

    def test_core_module_shapes_are_scannable(self):
        sample = "NightRaven QR Studio Test 2026"
        for shape in (
            "square",
            "rounded",
            "soft_rounded",
            "dots",
            "organic",
            "horizontal_bars",
            "vertical_bars",
            "gapped_square",
        ):
            img = qrDinamico.makeQRDinamico(data=sample, module_shape=shape, target_resolution=600)
            res = verifier.verify_qr_image(img, expected_data=sample)
            self.assertTrue(res["matches"], f"Forma '{shape}' falló lectura real: {res}")

    def test_logo_and_texts_with_ec_h_are_scannable(self):
        sample = "https://ejemplo.com/producto?id=42"
        for rel_logo in (
            "media/brand/renders/nightraven-mark-light.png",
            "media/brands/whatsapp.png",
        ):
            logo_path = os.path.join(ROOT_DIR, rel_logo)
            img = qrDinamico.makeQRDinamico(
                data=sample,
                logo_path=logo_path,
                module_shape="rounded",
                finder_frame_shape="soft_square",
                finder_center_shape="soft_square",
                error_correction="H",
                logo_ratio=0.22,
                top_heading="Escanea aquí",
                bottom_caption="NightRaven · QR Studio",
                target_resolution=800,
            )
            res = verifier.verify_qr_image(img, expected_data=sample)
            self.assertTrue(res["matches"], f"QR con logo '{rel_logo}' no decodificó: {res}")

    def test_structured_payloads_decode_exact_strings(self):
        cases = [
            payloads.format_url("ejemplo.com/ruta"),
            payloads.format_wifi("Oficina", "Clave1234", "WPA", hidden=True),
            payloads.format_wifi("Invitados", "", "NOPASS"),
            payloads.format_vcard("Ana", "López", "Estudio", "+5215512345678", "ana@ejemplo.com"),
            payloads.format_vcalendar("Revisión", "Sala 1", "2026-11-15T10:00", "2026-11-15T11:00"),
        ]
        for expected in cases:
            img = qrDinamico.makeQRDinamico(data=expected, target_resolution=600)
            res = verifier.verify_qr_image(img, expected_data=expected)
            self.assertTrue(res["matches"], f"Payload estructurado falló: {expected} -> {res}")

    def test_brand_icons_are_512_rgba_transparent(self):
        for name in ("whatsapp", "instagram", "facebook", "wifi", "mail", "phone", "link"):
            p = os.path.join(ROOT_DIR, f"media/brands/{name}.png")
            self.assertTrue(os.path.exists(p), f"Falta {p}")
            with Image.open(p) as im:
                self.assertEqual(im.size, (512, 512), f"{name}.png no mide 512x512")
                self.assertEqual(im.mode, "RGBA")
                self.assertEqual(im.getpixel((0, 0))[3], 0, f"{name}.png sin esquina transparente")


if __name__ == "__main__":
    unittest.main()
