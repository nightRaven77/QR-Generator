"""Motor de renderizado visual de alta resolución, SVG vectorial y análisis WCAG."""

import base64
import html
import math
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from io import BytesIO

import qrcode
from PIL import Image, ImageDraw, ImageFont
from qrcode.constants import (
    ERROR_CORRECT_H,
    ERROR_CORRECT_L,
    ERROR_CORRECT_M,
    ERROR_CORRECT_Q,
)
from qrcode.exceptions import DataOverflowError


class QRDataOverflowError(ValueError):
    """Error controlado cuando el contenido excede la capacidad máxima del estándar QR."""

ERROR_CORRECTION_MAP = {
    "L": ERROR_CORRECT_L,
    "M": ERROR_CORRECT_M,
    "Q": ERROR_CORRECT_Q,
    "H": ERROR_CORRECT_H,
}

FONT_FAMILY_MAP = {
    "Sans-Serif": [
        "Inter-Bold",
        "Inter",
        "SF Pro Display",
        "Helvetica Neue",
        "Helvetica",
        "Arial",
        "DejaVuSans-Bold",
        "LiberationSans-Bold",
    ],
    "Serif": ["Times New Roman", "Times", "Georgia", "DejaVuSerif-Bold", "LiberationSerif-Bold"],
    "Monospace": [
        "JetBrainsMono-Bold",
        "JetBrains Mono",
        "Consolas",
        "Menlo",
        "Courier New",
        "DejaVuSansMono-Bold",
    ],
    "Trebuchet": ["Trebuchet MS", "Arial"],
    "Impact": ["Impact", "Arial Black", "Helvetica-Bold"],
    "Futura": ["Futura", "Avenir", "Century Gothic", "Arial"],
}

SVG_FONT_STACK_MAP = {
    "Sans-Serif": "Inter, 'Helvetica Neue', Arial, sans-serif",
    "Serif": "Georgia, 'Times New Roman', serif",
    "Monospace": "'JetBrains Mono', Consolas, Menlo, monospace",
    "Trebuchet": "'Trebuchet MS', Arial, sans-serif",
    "Impact": "Impact, 'Arial Black', sans-serif",
    "Futura": "Futura, Avenir, 'Century Gothic', sans-serif",
}


def hex_to_rgb(hex_str) -> tuple[int, int, int]:
    """Convierte cadena Hex (#RRGGBB o #RGB) o tupla a Tupla RGB (R, G, B)."""
    if isinstance(hex_str, tuple):
        return tuple(int(v) for v in hex_str[:3])
    if not isinstance(hex_str, str):
        return (0, 0, 0)
    cleaned = hex_str.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        return (0, 0, 0)
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return (0, 0, 0)


def rgb_to_hex(color) -> str:
    """Normaliza tupla RGB o cadena Hex a formato #RRGGBB."""
    r, g, b = hex_to_rgb(color)
    return f"#{r:02x}{g:02x}{b:02x}"


def flatten_rgba_to_rgb(img: Image.Image, matte_color="#ffffff") -> Image.Image:
    """Compone una imagen RGBA sobre un fondo RGB sólido para evitar esquinas negras en JPEG/PDF."""
    if img.mode != "RGBA":
        return img.convert("RGB")
    matte_rgb = hex_to_rgb(matte_color)
    bg = Image.new("RGB", img.size, matte_rgb)
    bg.paste(img, (0, 0), img.split()[3])
    return bg


def calculate_contrast_ratio(color1: tuple, color2: tuple) -> float:
    """Calcula la relación de contraste de color según el estándar WCAG 2.1 (W3C)."""

    def relative_luminance(rgb: tuple) -> float:
        r, g, b = [x / 255.0 for x in rgb[:3]]
        r = r / 12.92 if r <= 0.03928 else ((r + 0.055) / 1.055) ** 2.4
        g = g / 12.92 if g <= 0.03928 else ((g + 0.055) / 1.055) ** 2.4
        b = b / 12.92 if b <= 0.03928 else ((b + 0.055) / 1.055) ** 2.4
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    l1 = relative_luminance(color1)
    l2 = relative_luminance(color2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def calculate_effective_contrast(
    module_color,
    back_color,
    gradient_type: str = "none",
    module_color_end=None,
) -> float:
    """Calcula el peor caso de contraste WCAG considerando degradados activos."""
    back_rgb = hex_to_rgb(back_color)
    start_rgb = hex_to_rgb(module_color)
    ratio_start = calculate_contrast_ratio(start_rgb, back_rgb)
    if gradient_type and gradient_type != "none" and module_color_end is not None:
        end_rgb = hex_to_rgb(module_color_end)
        ratio_end = calculate_contrast_ratio(end_rgb, back_rgb)
        return min(ratio_start, ratio_end)
    return ratio_start


def _readable_rgb_on(bg_rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """Devuelve Obsidian o Paper según cuál garantice mayor contraste sobre bg_rgb."""
    dark = (17, 24, 39)
    light = (255, 255, 255)
    return dark if calculate_contrast_ratio(dark, bg_rgb) >= calculate_contrast_ratio(light, bg_rgb) else light


def is_finder_pattern(r: int, c: int, matrix_size: int) -> bool:
    """Determina si una celda (r, c) pertenece a uno de los 3 Finder Patterns (7x7)."""
    if r < 7 and c < 7:
        return True
    if r < 7 and c >= matrix_size - 7:
        return True
    if r >= matrix_size - 7 and c < 7:
        return True
    return False


def _get_bundled_font_path(filename: str) -> str | None:
    """Busca una fuente empaquetada en media/fonts/ compatible con ejecución local y PyInstaller."""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(base_dir, "media", "fonts", filename)
    return candidate if os.path.isfile(candidate) else None


def get_best_system_font(font_size: int, font_family: str = "Sans-Serif"):
    """Busca primero fuentes empaquetadas en media/fonts/ y luego fuentes del sistema."""
    bundled_map = {
        "Sans-Serif": ("Inter-Bold.ttf", "Inter-Regular.ttf"),
        "Monospace": ("JetBrainsMono-Bold.ttf", "JetBrainsMono-Regular.ttf"),
    }
    for fname in bundled_map.get(font_family, ()):
        fpath = _get_bundled_font_path(fname)
        if fpath:
            try:
                return ImageFont.truetype(fpath, font_size)
            except Exception:
                pass

    candidates = FONT_FAMILY_MAP.get(font_family, FONT_FAMILY_MAP["Sans-Serif"])
    for font_name in candidates:
        try:
            return ImageFont.truetype(font_name, font_size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=font_size)
    except Exception:
        try:
            return ImageFont.load_default()
        except Exception:
            return None


def _fit_text_font(text: str, requested_size: int, font_family: str, max_width: int):
    """Ajusta progresivamente el tamaño de fuente para evitar desbordamiento horizontal."""
    measurer = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    size = max(10, int(requested_size))
    font = get_best_system_font(size, font_family)
    if not font or not text:
        return font, (0, 0, 0, 0), size
    while size > 10:
        bbox = measurer.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return font, bbox, size
        size -= 1
        font = get_best_system_font(size, font_family)
    bbox = measurer.textbbox((0, 0), text, font=font)
    return font, bbox, size


def draw_custom_rounded_cell(
    draw, x, y, box_size, radius, fill_rgb, back_rgb, tl=True, tr=True, br=True, bl=True
):
    """Dibuja una celda con esquinas redondeadas seleccionables usando coordenadas exactas."""
    x0, y0 = int(x), int(y)
    w = int(box_size)
    x1, y1 = x0 + w - 1, y0 + w - 1
    if w <= 1:
        draw.rectangle([x0, y0, x1, y1], fill=fill_rgb)
        return

    max_safe_r = max(0, (w - 4) // 2)
    r = min(int(radius), max_safe_r)
    if r <= 0 or (not tl and not tr and not br and not bl):
        draw.rectangle([x0, y0, x1, y1], fill=fill_rgb)
        return

    if tl and tr and br and bl and radius >= w * 0.45:
        draw.ellipse([x0, y0, x1, y1], fill=fill_rgb)
        return

    draw.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill_rgb, corners=(tl, tr, br, bl))


def _draw_heart_polygon(draw, cx: float, cy: float, width: float, fill_rgb: tuple):
    """Dibuja un corazón geométrico suave centrado en (cx, cy)."""
    hw = width / 2.0
    points = [
        (cx, cy + hw * 0.85),
        (cx - hw * 0.90, cy - hw * 0.02),
        (cx - hw * 0.85, cy - hw * 0.42),
        (cx - hw * 0.45, cy - hw * 0.78),
        (cx, cy - hw * 0.34),
        (cx + hw * 0.45, cy - hw * 0.78),
        (cx + hw * 0.85, cy - hw * 0.42),
        (cx + hw * 0.90, cy - hw * 0.02),
    ]
    draw.polygon(points, fill=fill_rgb)


def _create_gradient_image(size: int, start_rgb: tuple, end_rgb: tuple, gradient_type: str) -> Image.Image:
    """Genera un degradado RGB suave de dimensiones (size x size) sin dependencias externas."""
    sr, sg, sb = start_rgb[:3]
    er, eg, eb = end_rgb[:3]

    def lerp_rgb(t: float) -> tuple[int, int, int]:
        clamped = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
        return (
            round(sr + (er - sr) * clamped),
            round(sg + (eg - sg) * clamped),
            round(sb + (eb - sb) * clamped),
        )

    if gradient_type == "linear_h":
        strip = Image.new("RGB", (256, 1))
        strip.putdata([lerp_rgb(x / 255.0) for x in range(256)])
        return strip.resize((size, size), Image.Resampling.BILINEAR)

    if gradient_type == "linear_v":
        strip = Image.new("RGB", (1, 256))
        strip.putdata([lerp_rgb(y / 255.0) for y in range(256)])
        return strip.resize((size, size), Image.Resampling.BILINEAR)

    grid_n = 128
    grid = Image.new("RGB", (grid_n, grid_n))
    pixels = []
    if gradient_type == "radial":
        denom = float(grid_n - 1)
        for y in range(grid_n):
            dy = (y - (grid_n - 1) / 2.0) / denom
            for x in range(grid_n):
                dx = (x - (grid_n - 1) / 2.0) / denom
                t = math.hypot(dx, dy) / 0.70
                pixels.append(lerp_rgb(t))
    else:  # linear_diag
        denom = float(grid_n - 1)
        for y in range(grid_n):
            ty = y / denom
            for x in range(grid_n):
                t = ((x / denom) + ty) * 0.5
                pixels.append(lerp_rgb(t))
    grid.putdata(pixels)
    return grid.resize((size, size), Image.Resampling.BILINEAR)


def _read_svg_viewbox(svg_path: str) -> tuple[float, float, float, float]:
    """Lee el viewBox (vx, vy, vw, vh) de un archivo SVG o devuelve (0, 0, 180, 180)."""
    try:
        with open(svg_path, "r", encoding="utf-8") as fh:
            root = ET.fromstring(fh.read())
        vb = root.attrib.get("viewBox", "")
        parts = [float(p) for p in re.split(r"[\s,]+", vb.strip()) if p]
        if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
            return parts[0], parts[1], parts[2], parts[3]
    except Exception:
        pass
    return 0.0, 0.0, 180.0, 180.0


def _resolve_vector_logo_svg(logo_path: str | None) -> str | None:
    """Resuelve un SVG vectorial nativo para el mark NightRaven o logos SVG directos."""
    if not logo_path or not os.path.exists(logo_path):
        return None
    if logo_path.lower().endswith(".svg"):
        return logo_path
    base = os.path.basename(logo_path)
    if base in ("nightraven-mark-dark.png", "nightraven-mark-light.png"):
        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(base_dir, "media", "brand", "originals", "nightraven-mark.svg")
        if os.path.isfile(candidate):
            return candidate
    return None


def _extract_inline_svg_logo(
    svg_path: str,
    x: float,
    y: float,
    width: float,
    height: float,
    id_prefix: str = "nr-logo-",
) -> tuple[list[str], str] | None:
    """Extrae nodos vectoriales e IDs prefijados desde svg_path para embeberlos sin rasterizar."""
    try:
        with open(svg_path, "r", encoding="utf-8") as fh:
            root = ET.fromstring(fh.read())
    except Exception:
        return None

    vx, vy, vw, vh = 0.0, 0.0, 180.0, 180.0
    vb = root.attrib.get("viewBox", "")
    parts = [float(p) for p in re.split(r"[\s,]+", vb.strip()) if p]
    if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
        vx, vy, vw, vh = parts

    for elem in root.iter():
        if isinstance(elem.tag, str) and "}" in elem.tag:
            elem.tag = elem.tag.split("}", 1)[1]
        cleaned_attrib = {}
        for k, v in elem.attrib.items():
            clean_k = k.split("}", 1)[1] if "}" in k else k
            cleaned_attrib[clean_k] = v
        elem.attrib = cleaned_attrib

    old_ids = sorted(
        {elem.attrib["id"] for elem in root.iter() if "id" in elem.attrib and elem.attrib["id"]},
        key=len,
        reverse=True,
    )
    for elem in root.iter():
        if "id" in elem.attrib and elem.attrib["id"] in old_ids:
            elem.attrib["id"] = f"{id_prefix}{elem.attrib['id']}"
        for attr_k, attr_v in list(elem.attrib.items()):
            new_v = attr_v
            for oid in old_ids:
                nid = f"{id_prefix}{oid}"
                new_v = re.sub(rf"url\(#{re.escape(oid)}\)", f"url(#{nid})", new_v)
                if attr_k == "href" and new_v == f"#{oid}":
                    new_v = f"#{nid}"
            elem.attrib[attr_k] = new_v

    extra_defs: list[str] = []
    body_nodes: list[str] = []
    for child in list(root):
        if child.tag == "defs":
            for sub in list(child):
                extra_defs.append(ET.tostring(sub, encoding="unicode"))
        elif child.tag not in ("title", "desc", "metadata"):
            body_nodes.append(ET.tostring(child, encoding="unicode"))

    if not body_nodes:
        return None

    scale = min(width / vw, height / vh)
    ox = x + (width - vw * scale) / 2.0 - vx * scale
    oy = y + (height - vh * scale) / 2.0 - vy * scale
    group_xml = f'<g transform="translate({ox:.2f}, {oy:.2f}) scale({scale:.6f})">{"".join(body_nodes)}</g>'
    return extra_defs, group_xml


def _compute_logo_layout(
    logo_path: str,
    qr_draw_size: int,
    box_size: int,
    border: int,
    matrix_size: int,
    logo_ratio: float,
    logo_background_pad: bool,
    logo_pad_shape: str = "rounded",
):
    """Calcula dimensiones del logo reescalado y las celdas completas que deben despejarse."""
    if not logo_path or not os.path.exists(logo_path):
        return None, set(), None

    if logo_path.lower().endswith(".svg"):
        _vx, _vy, vw, vh = _read_svg_viewbox(logo_path)
        logo = None
        lw, lh = max(1, round(vw)), max(1, round(vh))
    else:
        try:
            logo = Image.open(logo_path).convert("RGBA")
        except Exception as exc:
            print(f"Error cargando logo: {exc}")
            return None, set(), None
        lw, lh = logo.size
        if lw <= 0 or lh <= 0:
            return None, set(), None

    logo_target_size = max(16, round(qr_draw_size * logo_ratio))
    pad = max(2, round(box_size * 0.45)) if logo_background_pad else max(2, round(box_size * 0.25))
    is_circle_pad = logo_background_pad and logo_pad_shape == "circle"

    target_dim = max(16, round(logo_target_size * 0.78)) if is_circle_pad else logo_target_size
    scale = target_dim / float(max(lw, lh))
    new_w = max(1, round(lw * scale))
    new_h = max(1, round(lh * scale))
    if logo is not None and (new_w, new_h) != (lw, lh):
        logo = logo.resize((new_w, new_h), Image.Resampling.LANCZOS)

    pos_x = (qr_draw_size - new_w) // 2
    pos_y = (qr_draw_size - new_h) // 2

    knockout_cells: set[tuple[int, int]] = set()
    guard = box_size * 0.12

    if is_circle_pad:
        diam = max(logo_target_size + pad * 2, math.ceil(math.hypot(new_w, new_h)) + pad)
        bg_x0 = (qr_draw_size - diam) // 2
        bg_y0 = (qr_draw_size - diam) // 2
        bg_box = (bg_x0, bg_y0, diam, diam)

        cx_qr = qr_draw_size / 2.0
        cy_qr = qr_draw_size / 2.0
        radius_limit = (diam / 2.0) + guard + (box_size * 0.52)

        for r in range(matrix_size):
            cell_cy = (r + border + 0.5) * box_size
            for c in range(matrix_size):
                if is_finder_pattern(r, c, matrix_size):
                    continue
                cell_cx = (c + border + 0.5) * box_size
                if math.hypot(cell_cx - cx_qr, cell_cy - cy_qr) < radius_limit:
                    knockout_cells.add((r, c))
    else:
        bg_x0 = pos_x - pad
        bg_y0 = pos_y - pad
        bg_w = new_w + pad * 2
        bg_h = new_h + pad * 2
        bg_box = (bg_x0, bg_y0, bg_w, bg_h)

        # Whole-Cell Knockout: omitir celdas completas que intersecten la zona del logo + margen
        kx0 = bg_x0 - guard
        ky0 = bg_y0 - guard
        kx1 = bg_x0 + bg_w + guard
        ky1 = bg_y0 + bg_h + guard

        for r in range(matrix_size):
            cy0 = (r + border) * box_size
            cy1 = cy0 + box_size
            if cy1 <= ky0 or cy0 >= ky1:
                continue
            for c in range(matrix_size):
                if is_finder_pattern(r, c, matrix_size):
                    continue
                cx0 = (c + border) * box_size
                cx1 = cx0 + box_size
                if cx1 > kx0 and cx0 < kx1:
                    knockout_cells.add((r, c))

    return (logo, pos_x, pos_y, (new_w, new_h)), knockout_cells, bg_box


def _build_qr_matrix(data: str, error_correction: str) -> list[list[bool]]:
    ec_code = error_correction.upper()
    ec_level = ERROR_CORRECTION_MAP.get(ec_code, ERROR_CORRECT_H)
    qr = qrcode.QRCode(version=None, error_correction=ec_level, box_size=1, border=0)
    qr.add_data(data)
    try:
        qr.make(fit=True)
    except (DataOverflowError, ValueError) as exc:
        raise QRDataOverflowError(
            f"El contenido excede la capacidad máxima QR para corrección {ec_code}. "
            "Reduce el texto o cambia a un nivel de corrección menor (L o M)."
        ) from exc
    return qr.get_matrix()


def assess_logo_scannability(has_logo: bool, logo_ratio: float, error_correction: str) -> str | None:
    """Evalúa si la combinación de logo central y corrección de errores compromete la lectura."""
    if not has_logo:
        return None
    ec_code = (error_correction or "H").upper()
    if ec_code == "L":
        return "Logo con corrección L (7%): sube corrección de errores a Q o H."
    if ec_code == "M" and logo_ratio > 0.24:
        return "Logo grande (>24%) con corrección M: sube a Q/H o reduce el logo."
    return None


def makeQRDinamico(
    data: str,
    logo_path: str = None,
    back_color: tuple = (255, 255, 255),
    module_color: tuple = (17, 24, 39),
    finder_frame_color: tuple = None,
    finder_center_color: tuple = None,
    logo_background_color: tuple = None,
    module_shape: str = "square",
    finder_frame_shape: str = "square",
    finder_center_shape: str = "square",
    error_correction: str = "H",
    logo_ratio: float = 0.22,
    logo_background_pad: bool = True,
    module_scale: float = 1.0,
    card_corner_radius: float = 0.0,
    top_heading: str = "",
    top_heading_color: tuple = None,
    top_heading_size: int = 24,
    bottom_caption: str = "",
    bottom_caption_color: tuple = None,
    bottom_caption_size: int = 24,
    font_family: str = "Sans-Serif",
    target_resolution: int | None = 1200,
    canvas_padding_px: int = 40,
    box_size: int | None = None,
    border: int = 4,
    gradient_type: str = "none",
    module_color_end: tuple | str | None = None,
    logo_pad_shape: str = "rounded",
    frame_style: str = "none",
    frame_color: tuple | str | None = None,
    frame_text: str = "ESCANEA AQUÍ",
) -> Image.Image:
    """Genera la imagen PIL del código QR a resolución nativa con supersampling 2x."""
    if not data or not str(data).strip():
        raise ValueError("El contenido del QR no puede estar vacío.")

    back_rgb = hex_to_rgb(back_color)
    module_rgb = hex_to_rgb(module_color)
    ff_rgb = hex_to_rgb(finder_frame_color) if finder_frame_color else module_rgb
    fc_rgb = hex_to_rgb(finder_center_color) if finder_center_color else ff_rgb
    logo_bg_rgb = hex_to_rgb(logo_background_color) if logo_background_color else back_rgb
    head_rgb = hex_to_rgb(top_heading_color) if top_heading_color else module_rgb
    cap_rgb = hex_to_rgb(bottom_caption_color) if bottom_caption_color else module_rgb

    grad_type = gradient_type if gradient_type in ("linear_h", "linear_v", "linear_diag", "radial") else "none"
    use_gradient = grad_type != "none" and module_color_end is not None
    end_rgb = hex_to_rgb(module_color_end) if use_gradient else module_rgb

    matrix = _build_qr_matrix(data, error_correction)
    matrix_size = len(matrix)
    total_cells = matrix_size + (border * 2)

    target_w = int(target_resolution) if (target_resolution and target_resolution > 0) else 600
    supersample = 2
    work_w = target_w * supersample
    scale_factor = work_w / 560.0

    pad_px = max(0, round(canvas_padding_px * scale_factor))
    if box_size is None:
        available_qr_w = max(total_cells * 12, work_w - (pad_px * 2))
        work_box = max(12, round(available_qr_w / float(total_cells)))
    else:
        work_box = max(12, int(box_size) * supersample)

    qr_draw_size = total_cells * work_box
    qr_canvas = Image.new("RGBA", (qr_draw_size, qr_draw_size), back_rgb + (255,))
    draw = ImageDraw.Draw(qr_canvas)

    logo_info, knockout_cells, bg_box = _compute_logo_layout(
        logo_path,
        qr_draw_size,
        work_box,
        border,
        matrix_size,
        logo_ratio,
        logo_background_pad,
        logo_pad_shape=logo_pad_shape,
    )

    m_scale = max(0.5, min(1.0, module_scale))
    m_pad = int((1.0 - m_scale) * (work_box / 2.0))

    def has_body_cell(rr: int, cc: int) -> bool:
        return (
            0 <= rr < matrix_size
            and 0 <= cc < matrix_size
            and matrix[rr][cc]
            and not is_finder_pattern(rr, cc, matrix_size)
            and (rr, cc) not in knockout_cells
        )

    if use_gradient:
        body_mask = Image.new("L", (qr_draw_size, qr_draw_size), 0)
        body_draw = ImageDraw.Draw(body_mask)
        body_fill = 255
        body_back = 0
    else:
        body_mask = None
        body_draw = draw
        body_fill = module_rgb
        body_back = back_rgb

    # 1. Dibujar Módulos del Cuerpo (coordenadas exactas x1 = x + w - 1)
    for r in range(matrix_size):
        for c in range(matrix_size):
            if not has_body_cell(r, c):
                continue

            x = (c + border) * work_box
            y = (r + border) * work_box
            mx0 = x + m_pad
            my0 = y + m_pad
            mw = max(2, work_box - (2 * m_pad))
            mx1 = mx0 + mw - 1
            my1 = my0 + mw - 1

            has_left = has_body_cell(r, c - 1)
            has_right = has_body_cell(r, c + 1)
            has_top = has_body_cell(r - 1, c)
            has_bottom = has_body_cell(r + 1, c)

            if module_shape in ["dots", "circle"]:
                pad = max(1, round(mw * 0.10))
                body_draw.ellipse([mx0 + pad, my0 + pad, mx1 - pad, my1 - pad], fill=body_fill)

            elif module_shape == "organic":
                draw_custom_rounded_cell(
                    body_draw, mx0, my0, mw, round(mw * 0.36), body_fill, body_back, True, True, True, True
                )

            elif module_shape in ["leaf", "teardrop"]:
                draw_custom_rounded_cell(
                    body_draw, mx0, my0, mw, round(mw * 0.42), body_fill, body_back, False, True, True, True
                )

            elif module_shape == "soft_rounded":
                draw_custom_rounded_cell(
                    body_draw, mx0, my0, mw, round(mw * 0.28), body_fill, body_back, True, True, True, True
                )

            elif module_shape == "gapped_square":
                gap = max(1, round(mw * 0.12))
                body_draw.rectangle(
                    [mx0 + gap, my0 + gap, mx1 - gap, my1 - gap],
                    fill=body_fill,
                )

            elif module_shape == "diamond":
                cx, cy = x + work_box / 2.0, y + work_box / 2.0
                hw = mw / 2.15
                body_draw.polygon([(cx, cy - hw), (cx + hw, cy), (cx, cy + hw), (cx - hw, cy)], fill=body_fill)

            elif module_shape == "pebble":
                pad = max(1, round(mw * 0.08))
                body_draw.ellipse([mx0 + pad, my0 + pad, mx1 - pad, my1 - pad], fill=body_fill)

            elif module_shape == "star":
                cx, cy = x + work_box / 2.0, y + work_box / 2.0
                hw = mw / 2.0
                qw = mw / 4.2
                points = [
                    (cx, cy - hw),
                    (cx + qw, cy - qw),
                    (cx + hw, cy),
                    (cx + qw, cy + qw),
                    (cx, cy + hw),
                    (cx - qw, cy + qw),
                    (cx - hw, cy),
                    (cx - qw, cy - qw),
                ]
                body_draw.polygon(points, fill=body_fill)

            elif module_shape == "heart":
                _draw_heart_polygon(body_draw, x + work_box / 2.0, y + work_box / 2.0, mw, body_fill)

            elif module_shape == "cross":
                cx, cy = x + work_box / 2.0, y + work_box / 2.0
                w3 = mw / 3.0
                body_draw.rectangle([cx - w3 / 2, cy - mw / 2, cx + w3 / 2, cy + mw / 2], fill=body_fill)
                body_draw.rectangle([cx - mw / 2, cy - w3 / 2, cx + mw / 2, cy + w3 / 2], fill=body_fill)

            elif module_shape == "rounded":
                tl = (not has_top) and (not has_left)
                tr = (not has_top) and (not has_right)
                br = (not has_bottom) and (not has_right)
                bl = (not has_bottom) and (not has_left)
                draw_custom_rounded_cell(
                    body_draw, x, y, work_box, round(work_box * 0.48), body_fill, body_back, tl, tr, br, bl
                )

            elif module_shape == "horizontal_bars":
                hx0 = x if has_left else (x + round(work_box * 0.10))
                hx1 = (x + work_box - 1) if has_right else (x + work_box - round(work_box * 0.10) - 1)
                hy0 = y + round(work_box * 0.15)
                hy1 = y + work_box - round(work_box * 0.15) - 1
                body_draw.rectangle([hx0, hy0, hx1, hy1], fill=body_fill)

            elif module_shape == "vertical_bars":
                vx0 = x + round(work_box * 0.15)
                vx1 = x + work_box - round(work_box * 0.15) - 1
                vy0 = y if has_top else (y + round(work_box * 0.10))
                vy1 = (y + work_box - 1) if has_bottom else (y + work_box - round(work_box * 0.10) - 1)
                body_draw.rectangle([vx0, vy0, vx1, vy1], fill=body_fill)

            else:  # square
                body_draw.rectangle([mx0, my0, mx1, my1], fill=body_fill)

    if use_gradient and body_mask is not None:
        data_off = border * work_box
        data_size = matrix_size * work_box
        grad_rgb = _create_gradient_image(data_size, module_rgb, end_rgb, grad_type)
        grad_rgba = grad_rgb.convert("RGBA")
        sub_mask = body_mask.crop((data_off, data_off, data_off + data_size, data_off + data_size))
        qr_canvas.paste(grad_rgba, (data_off, data_off), sub_mask)

    # 2. Dibujar Finder Patterns con radios concéntricos exactos
    finder_positions = [
        (0, 0),
        (0, matrix_size - 7),
        (matrix_size - 7, 0),
    ]

    for r_off, c_off in finder_positions:
        fx = (c_off + border) * work_box
        fy = (r_off + border) * work_box
        fw = 7 * work_box
        fx1 = fx + fw - 1
        fy1 = fy + fw - 1
        inner_pad = work_box
        ix0, iy0 = fx + inner_pad, fy + inner_pad
        ix1, iy1 = fx1 - inner_pad, fy1 - inner_pad
        iw = fw - (2 * inner_pad)

        draw.rectangle([fx, fy, fx1, fy1], fill=back_rgb)

        if finder_frame_shape == "circle":
            draw.ellipse([fx, fy, fx1, fy1], fill=ff_rgb)
            draw.ellipse([ix0, iy0, ix1, iy1], fill=back_rgb)
        elif finder_frame_shape in ["soft_square", "rounded"]:
            outer_r = round(work_box * 1.85)
            inner_r = max(0, outer_r - work_box)
            draw.rounded_rectangle([fx, fy, fx1, fy1], radius=outer_r, fill=ff_rgb)
            draw.rounded_rectangle([ix0, iy0, ix1, iy1], radius=inner_r, fill=back_rgb)
        elif finder_frame_shape == "leaf":
            outer_r = round(work_box * 2.2)
            inner_r = max(0, outer_r - work_box)
            draw_custom_rounded_cell(draw, fx, fy, fw, outer_r, ff_rgb, back_rgb, False, True, True, True)
            draw_custom_rounded_cell(draw, ix0, iy0, iw, inner_r, back_rgb, ff_rgb, False, True, True, True)
        elif finder_frame_shape == "diamond":
            cx_f, cy_f = (fx + fx1) / 2.0, (fy + fy1) / 2.0
            draw.polygon([(cx_f, fy), (fx1, cy_f), (cx_f, fy1), (fx, cy_f)], fill=ff_rgb)
            draw.polygon([(cx_f, iy0), (ix1, cy_f), (cx_f, iy1), (ix0, cy_f)], fill=back_rgb)
        elif finder_frame_shape == "shield":
            outer_r = round(work_box * 2.0)
            inner_r = max(0, outer_r - work_box)
            draw_custom_rounded_cell(draw, fx, fy, fw, outer_r, ff_rgb, back_rgb, True, True, False, False)
            draw_custom_rounded_cell(draw, ix0, iy0, iw, inner_r, back_rgb, ff_rgb, True, True, False, False)
        else:  # square
            draw.rectangle([fx, fy, fx1, fy1], fill=ff_rgb)
            draw.rectangle([ix0, iy0, ix1, iy1], fill=back_rgb)

        cx = fx + (2 * work_box)
        cy = fy + (2 * work_box)
        cw = 3 * work_box
        cx1 = cx + cw - 1
        cy1 = cy + cw - 1

        if finder_center_shape == "circle":
            draw.ellipse([cx, cy, cx1, cy1], fill=fc_rgb)
        elif finder_center_shape in ["soft_square", "rounded"]:
            center_r = max(2, round(work_box * 0.72))
            draw.rounded_rectangle([cx, cy, cx1, cy1], radius=center_r, fill=fc_rgb)
        elif finder_center_shape == "diamond":
            mcx, mcy = (cx + cx1) / 2.0, (cy + cy1) / 2.0
            draw.polygon([(mcx, cy), (cx1, mcy), (mcx, cy1), (cx, mcy)], fill=fc_rgb)
        elif finder_center_shape == "leaf":
            draw_custom_rounded_cell(
                draw, cx, cy, cw, round(work_box * 0.9), fc_rgb, back_rgb, False, True, True, True
            )
        elif finder_center_shape == "star":
            mcx, mcy = (cx + cx1) / 2.0, (cy + cy1) / 2.0
            qw = cw / 4.2
            points = [
                (mcx, cy),
                (mcx + qw, mcy - qw),
                (cx1, mcy),
                (mcx + qw, mcy + qw),
                (mcx, cy1),
                (mcx - qw, mcy + qw),
                (cx, mcy),
                (mcx - qw, mcy - qw),
            ]
            draw.polygon(points, fill=fc_rgb)
        elif finder_center_shape == "heart":
            _draw_heart_polygon(draw, (cx + cx1) / 2.0, (cy + cy1) / 2.0, cw, fc_rgb)
        else:  # square
            draw.rectangle([cx, cy, cx1, cy1], fill=fc_rgb)

    # 3. Incrustar Logo Central sobre zona despejada
    if logo_info is not None:
        logo, pos_x, pos_y, _logo_sz = logo_info
        if logo is not None:
            if logo_background_pad and bg_box is not None:
                bx0, by0, bw, bh = bg_box
                bg_layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
                bg_draw = ImageDraw.Draw(bg_layer)
                if logo_pad_shape == "circle":
                    bg_draw.ellipse([0, 0, bw - 1, bh - 1], fill=logo_bg_rgb + (255,))
                else:
                    bg_radius = max(4, round(min(bw, bh) * 0.22))
                    bg_draw.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=bg_radius, fill=logo_bg_rgb + (255,))
                qr_canvas.paste(bg_layer, (bx0, by0), bg_layer)
            qr_canvas.paste(logo, (pos_x, pos_y), logo)

    # 4. Construir Lienzo Final con textos y marco decorativo ("Scan Me")
    top_text = top_heading.strip() if top_heading else ""
    bot_text = bottom_caption.strip() if bottom_caption else ""

    f_style = frame_style if frame_style in ("none", "minimal_card", "banner_bottom", "banner_top") else "none"
    f_rgb = hex_to_rgb(frame_color) if frame_color else module_rgb
    f_text = (frame_text or "").strip() if f_style != "none" else ""

    req_head_sz = max(12, round(top_heading_size * scale_factor))
    req_cap_sz = max(12, round(bottom_caption_size * scale_factor))
    req_frame_sz = max(12, round(20 * scale_factor))
    max_text_width = max(120, qr_draw_size - (work_box * 2))

    font_h, tb_h, _ = (
        _fit_text_font(top_text, req_head_sz, font_family, max_text_width)
        if top_text
        else (None, (0, 0, 0, 0), 0)
    )
    font_c, tb_c, _ = (
        _fit_text_font(bot_text, req_cap_sz, font_family, max_text_width)
        if bot_text
        else (None, (0, 0, 0, 0), 0)
    )
    font_f, tb_f, _ = (
        _fit_text_font(f_text, req_frame_sz, font_family, max_text_width)
        if f_text
        else (None, (0, 0, 0, 0), 0)
    )

    head_w = tb_h[2] - tb_h[0]
    head_h = tb_h[3] - tb_h[1]
    cap_w = tb_c[2] - tb_c[0]
    cap_h = tb_c[3] - tb_c[1]
    f_txt_w = tb_f[2] - tb_f[0]
    f_txt_h = tb_f[3] - tb_f[1]

    text_gap = max(12, round(work_box * 0.7))
    header_space = (head_h + text_gap) if (top_text and font_h) else 0
    caption_space = (cap_h + text_gap) if (bot_text and font_c) else 0

    stroke_w = 0
    banner_h = 0
    extra_side = 0
    extra_top = 0
    extra_bot = 0

    if f_style == "minimal_card":
        stroke_w = max(4, round(work_box * 0.28))
        frame_inset = stroke_w * 2
        extra_side = frame_inset
        extra_top = frame_inset
        extra_bot = frame_inset + ((f_txt_h + text_gap) if (f_text and font_f) else 0)
    elif f_style in ("banner_bottom", "banner_top"):
        stroke_w = max(4, round(work_box * 0.24))
        frame_inset = stroke_w * 2
        extra_side = frame_inset
        banner_h = max(round(work_box * 3.0), (f_txt_h if (f_text and font_f) else 0) + round(work_box * 1.4))
        if f_style == "banner_bottom":
            extra_top = frame_inset
            extra_bot = banner_h
        else:
            extra_top = banner_h
            extra_bot = frame_inset

    total_w = qr_draw_size + ((pad_px + extra_side) * 2)
    total_h = qr_draw_size + (pad_px * 2) + header_space + caption_space + extra_top + extra_bot

    final_img = Image.new("RGBA", (total_w, total_h), back_rgb + (255,))
    final_draw = ImageDraw.Draw(final_img)

    qr_x = pad_px + extra_side
    qr_y = extra_top + pad_px + header_space
    final_img.paste(qr_canvas, (qr_x, qr_y), qr_canvas)

    if top_text and font_h:
        tx = (total_w - head_w) // 2 - tb_h[0]
        ty = extra_top + pad_px - tb_h[1]
        final_draw.text((tx, ty), top_text, fill=head_rgb, font=font_h)

    if bot_text and font_c:
        tx = (total_w - cap_w) // 2 - tb_c[0]
        ty = qr_y + qr_draw_size + (text_gap // 2) - tb_c[1]
        final_draw.text((tx, ty), bot_text, fill=cap_rgb, font=font_c)

    if f_style == "minimal_card":
        if f_text and font_f:
            tx = (total_w - f_txt_w) // 2 - tb_f[0]
            ty = qr_y + qr_draw_size + caption_space + (text_gap // 2) - tb_f[1]
            final_draw.text((tx, ty), f_text, fill=f_rgb, font=font_f)
    elif f_style == "banner_bottom":
        by0 = total_h - banner_h
        final_draw.rectangle([0, by0, total_w - 1, total_h - 1], fill=f_rgb + (255,))
        if f_text and font_f:
            tx = (total_w - f_txt_w) // 2 - tb_f[0]
            ty = by0 + (banner_h - f_txt_h) // 2 - tb_f[1]
            final_draw.text((tx, ty), f_text, fill=_readable_rgb_on(f_rgb), font=font_f)
    elif f_style == "banner_top":
        final_draw.rectangle([0, 0, total_w - 1, banner_h - 1], fill=f_rgb + (255,))
        if f_text and font_f:
            tx = (total_w - f_txt_w) // 2 - tb_f[0]
            ty = (banner_h - f_txt_h) // 2 - tb_f[1]
            final_draw.text((tx, ty), f_text, fill=_readable_rgb_on(f_rgb), font=font_f)

    base_rad = int(min(total_w, total_h) * (card_corner_radius / 100.0)) if card_corner_radius > 0 else 0
    if f_style == "minimal_card":
        eff_rad = max(base_rad, round(min(total_w, total_h) * 0.04))
    elif f_style in ("banner_bottom", "banner_top"):
        eff_rad = max(base_rad, round(min(total_w, total_h) * 0.045))
    else:
        eff_rad = base_rad

    if f_style != "none" and stroke_w > 0:
        final_draw.rounded_rectangle([0, 0, total_w - 1, total_h - 1], radius=eff_rad, outline=f_rgb, width=stroke_w)

    if eff_rad > 0:
        mask = Image.new("L", (total_w, total_h), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle([0, 0, total_w - 1, total_h - 1], radius=eff_rad, fill=255)
        rounded_card = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
        rounded_card.paste(final_img, (0, 0), mask)
        final_img = rounded_card

    # Downsample único 2x -> 1x con LANCZOS para bordes y curvas perfectas
    out_w = target_w
    out_h = max(1, round(out_w * (total_h / float(total_w))))
    if (out_w, out_h) != (total_w, total_h):
        final_img = final_img.resize((out_w, out_h), Image.Resampling.LANCZOS)

    return final_img


def _svg_rounded_rect_path(
    x: float, y: float, w: float, h: float, r: float, tl: bool, tr: bool, br: bool, bl: bool
) -> str:
    """Genera el comando SVG <path d='...'> para un rectángulo con esquinas selectivas."""
    r = min(r, w / 2.0, h / 2.0)
    if r <= 0:
        return f"M{x:.2f},{y:.2f}h{w:.2f}v{h:.2f}h{-w:.2f}Z"

    parts = []
    parts.append(f"M{x + (r if tl else 0):.2f},{y:.2f}")
    parts.append(f"H{x + w - (r if tr else 0):.2f}")
    if tr:
        parts.append(f"A{r:.2f},{r:.2f} 0 0 1 {x + w:.2f},{y + r:.2f}")
    parts.append(f"V{y + h - (r if br else 0):.2f}")
    if br:
        parts.append(f"A{r:.2f},{r:.2f} 0 0 1 {x + w - r:.2f},{y + h:.2f}")
    parts.append(f"H{x + (r if bl else 0):.2f}")
    if bl:
        parts.append(f"A{r:.2f},{r:.2f} 0 0 1 {x:.2f},{y + h - r:.2f}")
    parts.append(f"V{y + (r if tl else 0):.2f}")
    if tl:
        parts.append(f"A{r:.2f},{r:.2f} 0 0 1 {x + r:.2f},{y:.2f}")
    parts.append("Z")
    return "".join(parts)


def _svg_heart_path(cx: float, cy: float, width: float) -> str:
    hw = width / 2.0
    pts = [
        (cx, cy + hw * 0.85),
        (cx - hw * 0.90, cy - hw * 0.02),
        (cx - hw * 0.85, cy - hw * 0.42),
        (cx - hw * 0.45, cy - hw * 0.78),
        (cx, cy - hw * 0.34),
        (cx + hw * 0.45, cy - hw * 0.78),
        (cx + hw * 0.85, cy - hw * 0.42),
        (cx + hw * 0.90, cy - hw * 0.02),
    ]
    return "M" + "L".join(f"{px:.2f},{py:.2f}" for px, py in pts) + "Z"


def generate_qr_svg(
    data: str,
    logo_path: str = None,
    back_color="#ffffff",
    module_color="#111827",
    finder_frame_color=None,
    finder_center_color=None,
    logo_background_color=None,
    module_shape: str = "square",
    finder_frame_shape: str = "square",
    finder_center_shape: str = "square",
    error_correction: str = "H",
    logo_ratio: float = 0.22,
    logo_background_pad: bool = True,
    module_scale: float = 1.0,
    card_corner_radius: float = 0.0,
    top_heading: str = "",
    top_heading_color=None,
    top_heading_size: int = 24,
    bottom_caption: str = "",
    bottom_caption_color=None,
    bottom_caption_size: int = 24,
    font_family: str = "Sans-Serif",
    canvas_padding_px: int = 40,
    border: int = 4,
    gradient_type: str = "none",
    module_color_end=None,
    logo_pad_shape: str = "rounded",
    frame_style: str = "none",
    frame_color=None,
    frame_text: str = "ESCANEA AQUÍ",
) -> str:
    """Genera un documento SVG vectorial fiel al 100% al diseño de makeQRDinamico."""
    if not data or not str(data).strip():
        raise ValueError("El contenido del QR no puede estar vacío.")

    back_hex = rgb_to_hex(back_color)
    mod_hex = rgb_to_hex(module_color)
    ff_hex = rgb_to_hex(finder_frame_color) if finder_frame_color else mod_hex
    fc_hex = rgb_to_hex(finder_center_color) if finder_center_color else ff_hex
    logo_bg_hex = rgb_to_hex(logo_background_color) if logo_background_color else back_hex
    head_hex = rgb_to_hex(top_heading_color) if top_heading_color else mod_hex
    cap_hex = rgb_to_hex(bottom_caption_color) if bottom_caption_color else mod_hex

    grad_type = gradient_type if gradient_type in ("linear_h", "linear_v", "linear_diag", "radial") else "none"
    use_gradient = grad_type != "none" and module_color_end is not None
    mod_end_hex = rgb_to_hex(module_color_end) if use_gradient else mod_hex

    f_style = frame_style if frame_style in ("none", "minimal_card", "banner_bottom", "banner_top") else "none"
    f_rgb = hex_to_rgb(frame_color) if frame_color else hex_to_rgb(mod_hex)
    f_hex = rgb_to_hex(f_rgb)
    f_text = (frame_text or "").strip() if f_style != "none" else ""

    matrix = _build_qr_matrix(data, error_correction)
    matrix_size = len(matrix)
    total_cells = matrix_size + (border * 2)

    box_u = 20
    qr_draw_size = total_cells * box_u
    scale_factor = qr_draw_size / 480.0
    pad_u = max(0, round(canvas_padding_px * scale_factor))

    logo_info, knockout_cells, bg_box = _compute_logo_layout(
        logo_path,
        qr_draw_size,
        box_u,
        border,
        matrix_size,
        logo_ratio,
        logo_background_pad,
        logo_pad_shape=logo_pad_shape,
    )

    top_text = top_heading.strip() if top_heading else ""
    bot_text = bottom_caption.strip() if bottom_caption else ""

    req_head_sz = max(12, round(top_heading_size * scale_factor))
    req_cap_sz = max(12, round(bottom_caption_size * scale_factor))
    req_frame_sz = max(12, round(20 * scale_factor))
    max_text_w = max(120, qr_draw_size - (box_u * 2))

    _, tb_h, fit_head_sz = (
        _fit_text_font(top_text, req_head_sz, font_family, max_text_w)
        if top_text
        else (None, (0, 0, 0, 0), 0)
    )
    _, tb_c, fit_cap_sz = (
        _fit_text_font(bot_text, req_cap_sz, font_family, max_text_w)
        if bot_text
        else (None, (0, 0, 0, 0), 0)
    )
    _, tb_f, fit_frame_sz = (
        _fit_text_font(f_text, req_frame_sz, font_family, max_text_w)
        if f_text
        else (None, (0, 0, 0, 0), 0)
    )

    head_h = tb_h[3] - tb_h[1]
    cap_h = tb_c[3] - tb_c[1]
    f_txt_h = tb_f[3] - tb_f[1]
    text_gap = max(12, round(box_u * 0.7))
    header_space = (head_h + text_gap) if top_text else 0
    caption_space = (cap_h + text_gap) if bot_text else 0

    stroke_w = 0
    banner_h = 0
    extra_side = 0
    extra_top = 0
    extra_bot = 0

    if f_style == "minimal_card":
        stroke_w = max(4, round(box_u * 0.28))
        frame_inset = stroke_w * 2
        extra_side = frame_inset
        extra_top = frame_inset
        extra_bot = frame_inset + ((f_txt_h + text_gap) if f_text else 0)
    elif f_style in ("banner_bottom", "banner_top"):
        stroke_w = max(4, round(box_u * 0.24))
        frame_inset = stroke_w * 2
        extra_side = frame_inset
        banner_h = max(round(box_u * 3.0), (f_txt_h if f_text else 0) + round(box_u * 1.4))
        if f_style == "banner_bottom":
            extra_top = frame_inset
            extra_bot = banner_h
        else:
            extra_top = banner_h
            extra_bot = frame_inset

    total_w = qr_draw_size + ((pad_u + extra_side) * 2)
    total_h = qr_draw_size + (pad_u * 2) + header_space + caption_space + extra_top + extra_bot

    qr_x = pad_u + extra_side
    qr_y = extra_top + pad_u + header_space

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" role="img" aria-label="Código QR">',
    ]

    base_rx = round(min(total_w, total_h) * (card_corner_radius / 100.0), 2) if card_corner_radius > 0 else 0.0
    if f_style == "minimal_card":
        eff_rx = max(base_rx, round(min(total_w, total_h) * 0.04, 2))
    elif f_style in ("banner_bottom", "banner_top"):
        eff_rx = max(base_rx, round(min(total_w, total_h) * 0.045, 2))
    else:
        eff_rx = base_rx

    defs_parts = []
    if eff_rx > 0:
        defs_parts.append(
            f'<clipPath id="qr-card-clip">'
            f'<rect x="0" y="0" width="{total_w}" height="{total_h}" rx="{eff_rx}" ry="{eff_rx}"/>'
            f"</clipPath>"
        )
    if use_gradient:
        data_x0 = qr_x + border * box_u
        data_y0 = qr_y + border * box_u
        data_size = matrix_size * box_u
        data_x1 = data_x0 + data_size
        data_y1 = data_y0 + data_size
        if grad_type == "linear_h":
            defs_parts.append(
                f'<linearGradient id="qr-mod-grad" gradientUnits="userSpaceOnUse" '
                f'x1="{data_x0}" y1="{data_y0}" x2="{data_x1}" y2="{data_y0}">'
                f'<stop offset="0%" stop-color="{mod_hex}"/>'
                f'<stop offset="100%" stop-color="{mod_end_hex}"/>'
                f"</linearGradient>"
            )
        elif grad_type == "linear_v":
            defs_parts.append(
                f'<linearGradient id="qr-mod-grad" gradientUnits="userSpaceOnUse" '
                f'x1="{data_x0}" y1="{data_y0}" x2="{data_x0}" y2="{data_y1}">'
                f'<stop offset="0%" stop-color="{mod_hex}"/>'
                f'<stop offset="100%" stop-color="{mod_end_hex}"/>'
                f"</linearGradient>"
            )
        elif grad_type == "radial":
            dcx = data_x0 + data_size / 2.0
            dcy = data_y0 + data_size / 2.0
            drad = data_size * 0.70
            defs_parts.append(
                f'<radialGradient id="qr-mod-grad" gradientUnits="userSpaceOnUse" '
                f'cx="{dcx:.2f}" cy="{dcy:.2f}" r="{drad:.2f}">'
                f'<stop offset="0%" stop-color="{mod_hex}"/>'
                f'<stop offset="100%" stop-color="{mod_end_hex}"/>'
                f"</radialGradient>"
            )
        else:  # linear_diag
            defs_parts.append(
                f'<linearGradient id="qr-mod-grad" gradientUnits="userSpaceOnUse" '
                f'x1="{data_x0}" y1="{data_y0}" x2="{data_x1}" y2="{data_y1}">'
                f'<stop offset="0%" stop-color="{mod_hex}"/>'
                f'<stop offset="100%" stop-color="{mod_end_hex}"/>'
                f"</linearGradient>"
            )

    inline_vector_group = None
    if logo_info is not None:
        _logo_obj, pos_x, pos_y, (lw, lh) = logo_info
        vector_svg_path = _resolve_vector_logo_svg(logo_path)
        if vector_svg_path:
            extracted = _extract_inline_svg_logo(
                vector_svg_path,
                qr_x + pos_x,
                qr_y + pos_y,
                lw,
                lh,
                id_prefix="nr-logo-",
            )
            if extracted:
                logo_defs, inline_vector_group = extracted
                defs_parts.extend(logo_defs)

    if defs_parts:
        lines.append(f'<defs>{"".join(defs_parts)}</defs>')
    if eff_rx > 0:
        lines.append('<g clip-path="url(#qr-card-clip)">')
    lines.append(f'<rect x="0" y="0" width="{total_w}" height="{total_h}" fill="{back_hex}"/>')

    def has_body_cell(rr: int, cc: int) -> bool:
        return (
            0 <= rr < matrix_size
            and 0 <= cc < matrix_size
            and matrix[rr][cc]
            and not is_finder_pattern(rr, cc, matrix_size)
            and (rr, cc) not in knockout_cells
        )

    m_scale = max(0.5, min(1.0, module_scale))
    m_pad = (1.0 - m_scale) * (box_u / 2.0)

    # 1. Módulos del cuerpo
    mod_paths = []
    mod_elems = []

    for r in range(matrix_size):
        for c in range(matrix_size):
            if not has_body_cell(r, c):
                continue

            x = qr_x + (c + border) * box_u
            y = qr_y + (r + border) * box_u
            mx0 = x + m_pad
            my0 = y + m_pad
            mw = max(2.0, box_u - (2.0 * m_pad))

            has_left = has_body_cell(r, c - 1)
            has_right = has_body_cell(r, c + 1)
            has_top = has_body_cell(r - 1, c)
            has_bottom = has_body_cell(r + 1, c)

            if module_shape in ["dots", "circle"]:
                rad = (mw / 2.0) * 0.80
                mod_elems.append(f'<circle cx="{mx0 + mw / 2:.2f}" cy="{my0 + mw / 2:.2f}" r="{rad:.2f}"/>')
            elif module_shape == "pebble":
                rad = (mw / 2.0) * 0.84
                mod_elems.append(f'<circle cx="{mx0 + mw / 2:.2f}" cy="{my0 + mw / 2:.2f}" r="{rad:.2f}"/>')
            elif module_shape == "organic":
                rad = mw * 0.36
                mod_elems.append(f'<rect x="{mx0:.2f}" y="{my0:.2f}" width="{mw:.2f}" height="{mw:.2f}" rx="{rad:.2f}"/>')
            elif module_shape in ["leaf", "teardrop"]:
                mod_paths.append(_svg_rounded_rect_path(mx0, my0, mw, mw, mw * 0.42, False, True, True, True))
            elif module_shape == "soft_rounded":
                rad = mw * 0.28
                mod_elems.append(f'<rect x="{mx0:.2f}" y="{my0:.2f}" width="{mw:.2f}" height="{mw:.2f}" rx="{rad:.2f}"/>')
            elif module_shape == "gapped_square":
                gap = mw * 0.12
                gw = max(1.0, mw - (2.0 * gap))
                mod_elems.append(f'<rect x="{mx0 + gap:.2f}" y="{my0 + gap:.2f}" width="{gw:.2f}" height="{gw:.2f}"/>')
            elif module_shape == "diamond":
                cx, cy = x + box_u / 2.0, y + box_u / 2.0
                hw = mw / 2.15
                pts = f"{cx:.2f},{cy - hw:.2f} {cx + hw:.2f},{cy:.2f} {cx:.2f},{cy + hw:.2f} {cx - hw:.2f},{cy:.2f}"
                mod_elems.append(f'<polygon points="{pts}"/>')
            elif module_shape == "star":
                cx, cy = x + box_u / 2.0, y + box_u / 2.0
                hw = mw / 2.0
                qw = mw / 4.2
                pts = (
                    f"{cx:.2f},{cy - hw:.2f} {cx + qw:.2f},{cy - qw:.2f} "
                    f"{cx + hw:.2f},{cy:.2f} {cx + qw:.2f},{cy + qw:.2f} "
                    f"{cx:.2f},{cy + hw:.2f} {cx - qw:.2f},{cy + qw:.2f} "
                    f"{cx - hw:.2f},{cy:.2f} {cx - qw:.2f},{cy - qw:.2f}"
                )
                mod_elems.append(f'<polygon points="{pts}"/>')
            elif module_shape == "heart":
                mod_paths.append(_svg_heart_path(x + box_u / 2.0, y + box_u / 2.0, mw))
            elif module_shape == "cross":
                cx, cy = x + box_u / 2.0, y + box_u / 2.0
                w3 = mw / 3.0
                mod_elems.append(f'<rect x="{cx - w3 / 2:.2f}" y="{cy - mw / 2:.2f}" width="{w3:.2f}" height="{mw:.2f}"/>')
                mod_elems.append(f'<rect x="{cx - mw / 2:.2f}" y="{cy - w3 / 2:.2f}" width="{mw:.2f}" height="{w3:.2f}"/>')
            elif module_shape == "rounded":
                tl = (not has_top) and (not has_left)
                tr = (not has_top) and (not has_right)
                br = (not has_bottom) and (not has_right)
                bl = (not has_bottom) and (not has_left)
                mod_paths.append(_svg_rounded_rect_path(x, y, box_u, box_u, box_u * 0.48, tl, tr, br, bl))
            elif module_shape == "horizontal_bars":
                hx0 = x if has_left else (x + box_u * 0.10)
                hx1 = (x + box_u) if has_right else (x + box_u * 0.90)
                hy0 = y + box_u * 0.15
                bh = box_u * 0.70
                mod_elems.append(f'<rect x="{hx0:.2f}" y="{hy0:.2f}" width="{hx1 - hx0:.2f}" height="{bh:.2f}"/>')
            elif module_shape == "vertical_bars":
                vx0 = x + box_u * 0.15
                bw = box_u * 0.70
                vy0 = y if has_top else (y + box_u * 0.10)
                vy1 = (y + box_u) if has_bottom else (y + box_u * 0.90)
                mod_elems.append(f'<rect x="{vx0:.2f}" y="{vy0:.2f}" width="{bw:.2f}" height="{vy1 - vy0:.2f}"/>')
            else:
                mod_paths.append(f"M{mx0:.2f},{my0:.2f}h{mw:.2f}v{mw:.2f}h-{mw:.2f}Z")

    if mod_paths or mod_elems:
        mod_fill = "url(#qr-mod-grad)" if use_gradient else mod_hex
        lines.append(f'<g fill="{mod_fill}">')
        if mod_paths:
            lines.append(f'<path d="{"".join(mod_paths)}"/>')
        lines.extend(mod_elems)
        lines.append("</g>")

    # 2. Finder Patterns (anillos evenodd concéntricos + centros)
    finder_positions = [(0, 0), (0, matrix_size - 7), (matrix_size - 7, 0)]
    frame_paths = []
    center_elems = []

    for r_off, c_off in finder_positions:
        fx = qr_x + (c_off + border) * box_u
        fy = qr_y + (r_off + border) * box_u
        fw = 7 * box_u
        ix = fx + box_u
        iy = fy + box_u
        iw = 5 * box_u

        if finder_frame_shape == "circle":
            ocx, ocy = fx + fw / 2.0, fy + fw / 2.0
            orad = fw / 2.0
            irad = iw / 2.0
            frame_paths.append(
                f"M{ocx - orad:.2f},{ocy:.2f}A{orad:.2f},{orad:.2f} 0 1 0 {ocx + orad:.2f},{ocy:.2f}"
                f"A{orad:.2f},{orad:.2f} 0 1 0 {ocx - orad:.2f},{ocy:.2f}Z"
                f"M{ocx - irad:.2f},{ocy:.2f}A{irad:.2f},{irad:.2f} 0 1 0 {ocx + irad:.2f},{ocy:.2f}"
                f"A{irad:.2f},{irad:.2f} 0 1 0 {ocx - irad:.2f},{ocy:.2f}Z"
            )
        elif finder_frame_shape in ["soft_square", "rounded"]:
            outer_r = box_u * 1.85
            inner_r = max(0.0, outer_r - box_u)
            frame_paths.append(
                _svg_rounded_rect_path(fx, fy, fw, fw, outer_r, True, True, True, True)
                + _svg_rounded_rect_path(ix, iy, iw, iw, inner_r, True, True, True, True)
            )
        elif finder_frame_shape == "leaf":
            outer_r = box_u * 2.2
            inner_r = max(0.0, outer_r - box_u)
            frame_paths.append(
                _svg_rounded_rect_path(fx, fy, fw, fw, outer_r, False, True, True, True)
                + _svg_rounded_rect_path(ix, iy, iw, iw, inner_r, False, True, True, True)
            )
        elif finder_frame_shape == "diamond":
            ocx, ocy = fx + fw / 2.0, fy + fw / 2.0
            frame_paths.append(
                f"M{ocx:.2f},{fy:.2f}L{fx + fw:.2f},{ocy:.2f}L{ocx:.2f},{fy + fw:.2f}L{fx:.2f},{ocy:.2f}Z"
                f"M{ocx:.2f},{iy:.2f}L{ix + iw:.2f},{ocy:.2f}L{ocx:.2f},{iy + iw:.2f}L{ix:.2f},{ocy:.2f}Z"
            )
        elif finder_frame_shape == "shield":
            outer_r = box_u * 2.0
            inner_r = max(0.0, outer_r - box_u)
            frame_paths.append(
                _svg_rounded_rect_path(fx, fy, fw, fw, outer_r, True, True, False, False)
                + _svg_rounded_rect_path(ix, iy, iw, iw, inner_r, True, True, False, False)
            )
        else:
            frame_paths.append(
                _svg_rounded_rect_path(fx, fy, fw, fw, 0, False, False, False, False)
                + _svg_rounded_rect_path(ix, iy, iw, iw, 0, False, False, False, False)
            )

        cx = fx + 2 * box_u
        cy = fy + 2 * box_u
        cw = 3 * box_u
        mcx, mcy = cx + cw / 2.0, cy + cw / 2.0

        if finder_center_shape == "circle":
            center_elems.append(f'<circle cx="{mcx:.2f}" cy="{mcy:.2f}" r="{cw / 2.0:.2f}"/>')
        elif finder_center_shape in ["soft_square", "rounded"]:
            cr = box_u * 0.72
            center_elems.append(f'<rect x="{cx:.2f}" y="{cy:.2f}" width="{cw:.2f}" height="{cw:.2f}" rx="{cr:.2f}"/>')
        elif finder_center_shape == "diamond":
            pts = f"{mcx:.2f},{cy:.2f} {cx + cw:.2f},{mcy:.2f} {mcx:.2f},{cy + cw:.2f} {cx:.2f},{mcy:.2f}"
            center_elems.append(f'<polygon points="{pts}"/>')
        elif finder_center_shape == "leaf":
            d_leaf = _svg_rounded_rect_path(cx, cy, cw, cw, box_u * 0.9, False, True, True, True)
            center_elems.append(f'<path d="{d_leaf}"/>')
        elif finder_center_shape == "star":
            qw = cw / 4.2
            pts = (
                f"{mcx:.2f},{cy:.2f} {mcx + qw:.2f},{mcy - qw:.2f} "
                f"{cx + cw:.2f},{mcy:.2f} {mcx + qw:.2f},{mcy + qw:.2f} "
                f"{mcx:.2f},{cy + cw:.2f} {mcx - qw:.2f},{mcy + qw:.2f} "
                f"{cx:.2f},{mcy:.2f} {mcx - qw:.2f},{mcy - qw:.2f}"
            )
            center_elems.append(f'<polygon points="{pts}"/>')
        elif finder_center_shape == "heart":
            center_elems.append(f'<path d="{_svg_heart_path(mcx, mcy, cw)}"/>')
        else:
            center_elems.append(f'<rect x="{cx:.2f}" y="{cy:.2f}" width="{cw:.2f}" height="{cw:.2f}"/>')

    lines.append(f'<path d="{"".join(frame_paths)}" fill="{ff_hex}" fill-rule="evenodd"/>')
    lines.append(f'<g fill="{fc_hex}">')
    lines.extend(center_elems)
    lines.append("</g>")

    # 3. Logo Central embebido en vector
    if logo_info is not None:
        logo, pos_x, pos_y, (lw, lh) = logo_info
        if logo_background_pad and bg_box is not None:
            bx0, by0, bw, bh = bg_box
            if logo_pad_shape == "circle":
                cx_pad = qr_x + bx0 + bw / 2.0
                cy_pad = qr_y + by0 + bh / 2.0
                r_pad = min(bw, bh) / 2.0
                lines.append(f'<circle cx="{cx_pad:.2f}" cy="{cy_pad:.2f}" r="{r_pad:.2f}" fill="{logo_bg_hex}"/>')
            else:
                bg_r = round(min(bw, bh) * 0.22, 2)
                lines.append(
                    f'<rect x="{qr_x + bx0}" y="{qr_y + by0}" width="{bw}" height="{bh}" rx="{bg_r}" fill="{logo_bg_hex}"/>'
                )
        if inline_vector_group is not None:
            lines.append(inline_vector_group)
        elif logo is not None:
            buf = BytesIO()
            logo.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            lines.append(
                f'<image x="{qr_x + pos_x}" y="{qr_y + pos_y}" width="{lw}" height="{lh}" '
                f'href="data:image/png;base64,{b64}" preserveAspectRatio="xMidYMid meet"/>'
            )

    # 4. Textos superior e inferior y marco decorativo
    svg_font = html.escape(SVG_FONT_STACK_MAP.get(font_family, SVG_FONT_STACK_MAP["Sans-Serif"]))
    if top_text:
        ty = extra_top + pad_u + (head_h / 2.0)
        lines.append(
            f'<text x="{total_w / 2.0:.2f}" y="{ty:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-family="{svg_font}" font-size="{fit_head_sz}" font-weight="700" fill="{head_hex}">'
            f"{html.escape(top_text)}</text>"
        )
    if bot_text:
        ty = qr_y + qr_draw_size + (text_gap / 2.0) + (cap_h / 2.0)
        lines.append(
            f'<text x="{total_w / 2.0:.2f}" y="{ty:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-family="{svg_font}" font-size="{fit_cap_sz}" font-weight="700" fill="{cap_hex}">'
            f"{html.escape(bot_text)}</text>"
        )

    if f_style == "minimal_card" and f_text:
        ty = qr_y + qr_draw_size + caption_space + (text_gap / 2.0) + (f_txt_h / 2.0)
        lines.append(
            f'<text x="{total_w / 2.0:.2f}" y="{ty:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-family="{svg_font}" font-size="{fit_frame_sz}" font-weight="700" fill="{f_hex}">'
            f"{html.escape(f_text)}</text>"
        )
    elif f_style == "banner_bottom":
        by0 = total_h - banner_h
        lines.append(f'<rect x="0" y="{by0}" width="{total_w}" height="{banner_h}" fill="{f_hex}"/>')
        if f_text:
            text_hex = rgb_to_hex(_readable_rgb_on(f_rgb))
            ty = by0 + (banner_h / 2.0)
            lines.append(
                f'<text x="{total_w / 2.0:.2f}" y="{ty:.2f}" text-anchor="middle" dominant-baseline="central" '
                f'font-family="{svg_font}" font-size="{fit_frame_sz}" font-weight="700" fill="{text_hex}">'
                f"{html.escape(f_text)}</text>"
            )
    elif f_style == "banner_top":
        lines.append(f'<rect x="0" y="0" width="{total_w}" height="{banner_h}" fill="{f_hex}"/>')
        if f_text:
            text_hex = rgb_to_hex(_readable_rgb_on(f_rgb))
            ty = banner_h / 2.0
            lines.append(
                f'<text x="{total_w / 2.0:.2f}" y="{ty:.2f}" text-anchor="middle" dominant-baseline="central" '
                f'font-family="{svg_font}" font-size="{fit_frame_sz}" font-weight="700" fill="{text_hex}">'
                f"{html.escape(f_text)}</text>"
            )

    if f_style != "none" and stroke_w > 0:
        inner_rx = max(0.0, eff_rx - (stroke_w / 2.0))
        lines.append(
            f'<rect x="{stroke_w / 2.0:.2f}" y="{stroke_w / 2.0:.2f}" '
            f'width="{total_w - stroke_w:.2f}" height="{total_h - stroke_w:.2f}" '
            f'rx="{inner_rx:.2f}" ry="{inner_rx:.2f}" fill="none" stroke="{f_hex}" stroke-width="{stroke_w}"/>'
        )

    if eff_rx > 0:
        lines.append("</g>")
    lines.append("</svg>")
    return "\n".join(lines)


def save_qr_as_svg(
    data: str,
    save_path: str,
    back_color="#ffffff",
    module_color="#111827",
    error_correction: str = "H",
    **style_kwargs,
) -> bool:
    """Exporta el código QR en formato vectorial SVG completo respetando todo el diseño."""
    if not data or not str(data).strip():
        return False
    try:
        style_kwargs.pop("target_resolution", None)
        svg_xml = generate_qr_svg(
            data=data,
            back_color=back_color,
            module_color=module_color,
            error_correction=error_correction,
            **style_kwargs,
        )
        with open(save_path, "w", encoding="utf-8") as fh:
            fh.write(svg_xml)
        return True
    except Exception as exc:
        print(f"Error guardando SVG: {exc}")
        return False


def copy_image_to_clipboard(pil_img: Image.Image) -> bool:
    """Copia la imagen PIL en PNG sin compresión con pérdida al portapapeles de macOS o Windows."""
    try:
        if sys.platform == "darwin":
            fd, tmp_path = tempfile.mkstemp(suffix=".png")
            try:
                os.close(fd)
                pil_img.save(tmp_path, format="PNG")
                script = (
                    "on run argv\n"
                    "set imgFile to POSIX file (item 1 of argv)\n"
                    "set the clipboard to (read imgFile as «class PNGf»)\n"
                    "end run"
                )
                subprocess.run(["osascript", "-e", script, tmp_path], check=True)
                return True
            except Exception as exc:
                print(f"Error copiando al portapapeles en macOS: {exc}")
                return False
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        elif sys.platform == "win32":
            output = BytesIO()
            flatten_rgba_to_rgb(pil_img).save(output, "BMP")
            data = output.getvalue()[14:]
            output.close()

            from ctypes import c_size_t, memmove, windll
            from ctypes.wintypes import BOOL, HANDLE, HWND, LPVOID, UINT

            ghnd = 0x0042
            gmem_share = 0x2000
            cf_dib = 8

            global_alloc = windll.kernel32.GlobalAlloc
            global_alloc.restype = HANDLE
            global_alloc.argtypes = [UINT, c_size_t]

            global_lock = windll.kernel32.GlobalLock
            global_lock.restype = LPVOID
            global_lock.argtypes = [HANDLE]

            global_unlock = windll.kernel32.GlobalUnlock
            global_unlock.restype = BOOL
            global_unlock.argtypes = [HANDLE]

            open_clipboard = windll.user32.OpenClipboard
            open_clipboard.restype = BOOL
            open_clipboard.argtypes = [HWND]

            empty_clipboard = windll.user32.EmptyClipboard
            empty_clipboard.restype = BOOL
            empty_clipboard.argtypes = []

            set_clipboard_data = windll.user32.SetClipboardData
            set_clipboard_data.restype = HANDLE
            set_clipboard_data.argtypes = [UINT, HANDLE]

            close_clipboard = windll.user32.CloseClipboard
            close_clipboard.restype = BOOL
            close_clipboard.argtypes = []

            h_data = global_alloc(ghnd | gmem_share, len(data))
            if not h_data:
                return False

            p_data = global_lock(h_data)
            if not p_data:
                return False

            memmove(p_data, data, len(data))
            global_unlock(h_data)

            if open_clipboard(None):
                try:
                    empty_clipboard()
                    set_clipboard_data(cf_dib, h_data)
                finally:
                    close_clipboard()
                return True
            return False
    except Exception as exc:
        print(f"Error copiando al portapapeles: {exc}")
    return False
