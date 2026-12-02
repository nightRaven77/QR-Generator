"""Pruebas unitarias del motor de renderizado de alta resolución y SVG."""

import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

from PIL import Image

import qrDinamico
import theme

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestQREngine(unittest.TestCase):
    def test_empty_data_raises_value_error(self):
        with self.assertRaises(ValueError):
            qrDinamico.makeQRDinamico("")

    def test_data_overflow_raises_controlled_error(self):
        with self.assertRaises(qrDinamico.QRDataOverflowError) as ctx:
            qrDinamico.makeQRDinamico("A" * 3000, error_correction="H", target_resolution=300)
        self.assertIn("H", str(ctx.exception))

    def test_all_module_and_finder_shapes_render(self):
        for mshape in theme.MODULE_SHAPE_MAP.values():
            img = qrDinamico.makeQRDinamico(
                data="https://ejemplo.com",
                module_shape=mshape,
                finder_frame_shape="soft_square",
                finder_center_shape="heart",
                target_resolution=240,
            )
            self.assertEqual(img.size[0], 240)
            self.assertEqual(img.mode, "RGBA")

    def test_module_scale_affects_square_and_gapped_square(self):
        for shape in ("square", "gapped_square"):
            im_full = qrDinamico.makeQRDinamico(
                "https://ejemplo.com", module_shape=shape, module_scale=1.0, target_resolution=300
            )
            im_half = qrDinamico.makeQRDinamico(
                "https://ejemplo.com", module_shape=shape, module_scale=0.5, target_resolution=300
            )
            self.assertNotEqual(im_full.tobytes(), im_half.tobytes(), f"module_scale sin efecto en {shape} PNG")

            svg_full = qrDinamico.generate_qr_svg("https://ejemplo.com", module_shape=shape, module_scale=1.0)
            svg_half = qrDinamico.generate_qr_svg("https://ejemplo.com", module_shape=shape, module_scale=0.5)
            self.assertNotEqual(svg_full, svg_half, f"module_scale sin efecto en {shape} SVG")

    def test_heading_and_caption_preserve_aspect_ratio_and_fit(self):
        img = qrDinamico.makeQRDinamico(
            data="https://ejemplo.com",
            top_heading="Encabezado largo de prueba para verificar autoescalado",
            bottom_caption="Leyenda inferior de prueba",
            target_resolution=480,
        )
        self.assertEqual(img.width, 480)
        self.assertGreater(img.height, img.width)

    def test_flatten_rgba_to_rgb_removes_black_corners(self):
        img = qrDinamico.makeQRDinamico(
            data="https://ejemplo.com",
            back_color="#ffffff",
            module_color="#111827",
            card_corner_radius=12.0,
            target_resolution=600,
        )
        self.assertEqual(img.getpixel((0, 0))[3], 0)
        flat = qrDinamico.flatten_rgba_to_rgb(img, matte_color="#ffffff")
        self.assertEqual(flat.mode, "RGB")
        self.assertEqual(flat.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(flat.getpixel((flat.width - 1, flat.height - 1)), (255, 255, 255))

    def test_logo_knockout_and_extreme_aspect_logos(self):
        with tempfile.TemporaryDirectory() as td:
            wide = os.path.join(td, "wide.png")
            tall = os.path.join(td, "tall.png")
            Image.new("RGBA", (300, 50), (37, 99, 235, 255)).save(wide)
            Image.new("RGBA", (50, 300), (185, 28, 28, 255)).save(tall)

            for lp in (wide, tall, os.path.join(ROOT_DIR, "media/brands/link.png")):
                img = qrDinamico.makeQRDinamico(
                    data="https://ejemplo.com",
                    logo_path=lp,
                    back_color="#ffffff",
                    module_color="#111827",
                    finder_frame_color="#2563EB",
                    finder_center_color="#B91C1C",
                    module_shape="rounded",
                    finder_frame_shape="soft_square",
                    finder_center_shape="soft_square",
                    logo_ratio=0.22,
                    target_resolution=1200,
                )
                self.assertEqual(img.size, (1200, 1200))

    def test_save_qr_as_svg_clip_xml_escaping_and_full_design(self):
        logo_path = os.path.join(ROOT_DIR, "media/brands/link.png")
        with tempfile.TemporaryDirectory() as td:
            svg_path = os.path.join(td, "qr_full.svg")
            ok = qrDinamico.save_qr_as_svg(
                "https://ejemplo.com?a=1&b=2",
                svg_path,
                back_color=(255, 255, 255),
                module_color="#111827",
                finder_frame_color="#2563EB",
                finder_center_color="#B91C1C",
                module_shape="rounded",
                finder_frame_shape="soft_square",
                finder_center_shape="soft_square",
                logo_path=logo_path,
                card_corner_radius=12.0,
                top_heading='Escanea & <Prueba> "1"',
                bottom_caption="NightRaven's QR",
                error_correction="Q",
            )
            self.assertTrue(ok)
            with open(svg_path, "r", encoding="utf-8") as fh:
                content = fh.read()
            ET.fromstring(content)
            self.assertIn('<clipPath id="qr-card-clip">', content)
            self.assertIn("#111827", content)
            self.assertIn("#2563eb", content.lower())
            self.assertIn("#b91c1c", content.lower())
            self.assertIn("data:image/png;base64,", content)

    def test_assess_logo_scannability(self):
        self.assertIsNone(qrDinamico.assess_logo_scannability(False, 0.30, "L"))
        self.assertIsNotNone(qrDinamico.assess_logo_scannability(True, 0.20, "L"))
        self.assertIsNotNone(qrDinamico.assess_logo_scannability(True, 0.28, "M"))
        self.assertIsNone(qrDinamico.assess_logo_scannability(True, 0.22, "H"))

    def test_contrast_ratio(self):
        ratio = qrDinamico.calculate_contrast_ratio((17, 24, 39), (255, 255, 255))
        self.assertGreater(ratio, 17.5)

    def test_gradients_png_svg_and_effective_contrast(self):
        for gtype, expected_tag in (
            ("linear_h", "<linearGradient"),
            ("linear_v", "<linearGradient"),
            ("linear_diag", "<linearGradient"),
            ("radial", "<radialGradient"),
        ):
            img = qrDinamico.makeQRDinamico(
                data="https://ejemplo.com/grad",
                module_color="#111827",
                module_color_end="#2563EB",
                gradient_type=gtype,
                module_shape="rounded",
                target_resolution=480,
            )
            self.assertEqual(img.width, 480)
            svg = qrDinamico.generate_qr_svg(
                data="https://ejemplo.com/grad",
                module_color="#111827",
                module_color_end="#2563EB",
                gradient_type=gtype,
                module_shape="rounded",
            )
            ET.fromstring(svg)
            self.assertIn(expected_tag, svg)
            self.assertIn("url(#qr-mod-grad)", svg)

        worst = qrDinamico.calculate_effective_contrast(
            "#111827", "#FFFFFF", gradient_type="linear_diag", module_color_end="#CBD5E1"
        )
        self.assertLess(worst, 2.0)

    def test_circular_logo_pad_png_and_svg(self):
        logo_path = os.path.join(ROOT_DIR, "media/brands/link.png")
        img = qrDinamico.makeQRDinamico(
            data="https://ejemplo.com/circle-logo",
            logo_path=logo_path,
            logo_pad_shape="circle",
            logo_background_pad=True,
            target_resolution=480,
        )
        self.assertEqual(img.size, (480, 480))
        svg = qrDinamico.generate_qr_svg(
            data="https://ejemplo.com/circle-logo",
            logo_path=logo_path,
            logo_pad_shape="circle",
            logo_background_pad=True,
        )
        ET.fromstring(svg)
        self.assertIn("<circle ", svg)

    def test_decorative_frames_png_and_svg(self):
        for style in ("minimal_card", "banner_bottom", "banner_top"):
            img = qrDinamico.makeQRDinamico(
                data="https://ejemplo.com/frame",
                frame_style=style,
                frame_color="#2563EB",
                frame_text="ESCANEA <AQUÍ> & 1",
                target_resolution=480,
            )
            self.assertEqual(img.width, 480)
            self.assertGreater(img.height, img.width)
            svg = qrDinamico.generate_qr_svg(
                data="https://ejemplo.com/frame",
                frame_style=style,
                frame_color="#2563EB",
                frame_text="ESCANEA <AQUÍ> & 1",
            )
            ET.fromstring(svg)
            self.assertIn("ESCANEA &lt;AQUÍ&gt; &amp; 1", svg)
            self.assertIn('id="qr-card-clip"', svg)

    def test_nightraven_logo_uses_pure_inline_vector_svg(self):
        for rel_logo in (
            "media/brand/renders/nightraven-mark-light.png",
            "media/brand/renders/nightraven-mark-dark.png",
        ):
            svg = qrDinamico.generate_qr_svg(
                data="https://nightraven.studio/vector",
                logo_path=os.path.join(ROOT_DIR, rel_logo),
                module_color="#111827",
                module_color_end="#2563EB",
                gradient_type="linear_diag",
                logo_pad_shape="circle",
                frame_style="banner_bottom",
                frame_color="#2563EB",
                frame_text="NIGHTRAVEN VECTOR",
            )
            ET.fromstring(svg)
            self.assertNotIn("data:image/png;base64,", svg)
            self.assertIn('id="nr-logo-a"', svg)
            self.assertIn("url(#nr-logo-a)", svg)
            self.assertIn('id="qr-mod-grad"', svg)
            self.assertIn('id="qr-card-clip"', svg)

        # Un PNG genérico (no mark NightRaven) conserva el respaldo raster embebido
        png_svg = qrDinamico.generate_qr_svg(
            data="https://nightraven.studio/raster",
            logo_path=os.path.join(ROOT_DIR, "media/brands/link.png"),
        )
        ET.fromstring(png_svg)
        self.assertIn("data:image/png;base64,", png_svg)


if __name__ == "__main__":
    unittest.main()
