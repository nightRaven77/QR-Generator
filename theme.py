"""Sistema de diseño y tokens normativos NightRaven v1.0 para QR Studio."""

import json
import os
import tkinter.font as tkfont

# ---------------------------------------------------------------------------
# Paleta normativa NightRaven (Manual v1.0 §03)
# ---------------------------------------------------------------------------
OBSIDIAN = "#111827"
AZURE = "#2563EB"
AZURE_HOVER = "#1D4ED8"
AZURE_SUBTLE_LIGHT = "#EFF6FF"
AZURE_SUBTLE_DARK = "#1E3A5F"
CRIMSON = "#B91C1C"
CRIMSON_HOVER = "#991B1B"
PAPER = "#FFFFFF"
ON_DARK = "#F8FAFC"

# ---------------------------------------------------------------------------
# Tokens semánticos (tuplas Light / Dark verificadas WCAG AA/AAA)
# Nota (§03): nunca usar Azure ni Crimson en texto pequeño sobre Obsidian.
# ---------------------------------------------------------------------------
BG_APP = ("#F8FAFC", OBSIDIAN)
BG_PANEL = (PAPER, "#172033")
BG_CARD = ("#F1F5F9", "#1E293B")
BG_INPUT = (PAPER, "#0F172A")
BG_CONTROL = ("#E2E8F0", "#263349")
BG_CONTROL_HOVER = ("#CBD5E1", "#334155")
BG_DISABLED = ("#F1F5F9", "#162032")

BORDER_SUBTLE = ("#E2E8F0", "#293548")
BORDER_STRONG = ("#CBD5E1", "#3B4A63")

TEXT_PRIMARY = (OBSIDIAN, ON_DARK)
TEXT_SECONDARY = ("#475569", "#CBD5E1")
TEXT_MUTED = ("#64748B", "#94A3B8")
TEXT_DISABLED = ("#94A3B8", "#64748B")
TEXT_ACCENT = (AZURE, "#93C5FD")
TEXT_ON_ACCENT = (PAPER, PAPER)

STATUS_OK_BG = ("#ECFDF5", "#132A24")
STATUS_OK_BORDER = ("#10B981", "#059669")
STATUS_OK_TEXT = ("#065F46", "#A7F3D0")

STATUS_WARN_BG = ("#FFFBEB", "#2B2412")
STATUS_WARN_BORDER = ("#D97706", "#B45309")
STATUS_WARN_TEXT = ("#92400E", "#FDE68A")

STATUS_ERR_BG = (CRIMSON, CRIMSON)
STATUS_ERR_BORDER = (CRIMSON_HOVER, "#DC2626")
STATUS_ERR_TEXT = (PAPER, PAPER)

# ---------------------------------------------------------------------------
# Geometría coherente (ley de radios anidados y alturas uniformes)
# ---------------------------------------------------------------------------
RADIUS_PANEL = 12
RADIUS_CARD = 8
RADIUS_CONTROL = 6

CONTROL_HEIGHT = 36
CTA_HEIGHT = 42

# ---------------------------------------------------------------------------
# Resolución de tipografías (Manual v1.0 §04 y §06)
# ---------------------------------------------------------------------------
SANS_CANDIDATES = [
    "Inter",
    "SF Pro Display",
    "Segoe UI",
    "Helvetica Neue",
    "Arial",
    "TkDefaultFont",
]

MONO_CANDIDATES = [
    "JetBrains Mono",
    "Consolas",
    "Menlo",
    "Courier New",
    "TkFixedFont",
]


class FontResolver:
    """Resuelve fuentes Inter y JetBrains Mono con fallback explícito del host."""

    ROLE_SPECS = {
        "title": ("sans", 24, "bold"),
        "subtitle": ("sans", 15, "bold"),
        "section": ("sans", 13, "bold"),
        "body": ("sans", 13, "normal"),
        "body_bold": ("sans", 13, "bold"),
        "label": ("sans", 12, "bold"),
        "caption": ("sans", 12, "normal"),
        "mono": ("mono", 12, "normal"),
        "mono_bold": ("mono", 12, "bold"),
    }

    def __init__(self, available_families=None):
        if available_families is None:
            try:
                available_families = list(tkfont.families())
            except Exception:
                available_families = []
        lookup = {name.lower(): name for name in available_families}

        self.sans_family = self._pick_family(SANS_CANDIDATES, lookup, "Arial")
        self.mono_family = self._pick_family(MONO_CANDIDATES, lookup, "Courier New")
        self.sans_is_fallback = self.sans_family.lower() != "inter"
        self.mono_is_fallback = not self.mono_family.lower().startswith("jetbrains mono")

    @staticmethod
    def _pick_family(candidates, lookup, default_name):
        for candidate in candidates:
            found = lookup.get(candidate.lower())
            if found:
                return found
        return default_name

    def font(self, role: str) -> tuple:
        """Retorna tupla (familia, tamaño[, peso]) compatible con CustomTkinter."""
        kind, size, weight = self.ROLE_SPECS.get(role, ("sans", 13, "normal"))
        family = self.mono_family if kind == "mono" else self.sans_family
        if weight == "bold":
            return (family, size, "bold")
        return (family, size)

    def summary(self) -> str:
        """Describe las fuentes activas y sus fallbacks declarados."""
        sans_note = self.sans_family if not self.sans_is_fallback else f"fallback {self.sans_family}"
        mono_note = self.mono_family if not self.mono_is_fallback else f"fallback {self.mono_family}"
        return f"UI: {sans_note} · Mono: {mono_note}"


# ---------------------------------------------------------------------------
# Utilidades de contraste WCAG 2.1 (sRGB)
# ---------------------------------------------------------------------------
def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convierte #RRGGBB o #RGB a tupla RGB."""
    if not isinstance(hex_color, str):
        return (0, 0, 0)
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6:
        return (0, 0, 0)
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return (0, 0, 0)


def contrast_ratio_hex(hex1: str, hex2: str) -> float:
    """Calcula la relación de contraste sRGB WCAG 2.1 entre dos colores hex."""

    def rel_lum(rgb: tuple[int, int, int]) -> float:
        channels = []
        for c in rgb:
            s = c / 255.0
            channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    l1 = rel_lum(hex_to_rgb(hex1))
    l2 = rel_lum(hex_to_rgb(hex2))
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def readable_text_on(hex_color: str) -> str:
    """Devuelve OBSIDIAN o PAPER según cuál alcance mayor contraste sobre hex_color."""
    c_dark = contrast_ratio_hex(hex_color, OBSIDIAN)
    c_light = contrast_ratio_hex(hex_color, PAPER)
    return OBSIDIAN if c_dark >= c_light else PAPER


def load_brand_tokens(tokens_path: str) -> dict:
    """Lee tokens/nightraven.tokens.json si existe para verificación de fuente de verdad."""
    if tokens_path and os.path.exists(tokens_path):
        with open(tokens_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    return {}


# ---------------------------------------------------------------------------
# Mapas de traducción UI (Español) <-> Motor qrDinamico
# ---------------------------------------------------------------------------
MODULE_SHAPE_MAP = {
    "Cuadrado": "square",
    "Redondeado fluido": "rounded",
    "Suave": "soft_rounded",
    "Puntos": "dots",
    "Orgánico": "organic",
    "Diamante": "diamond",
    "Guijarro": "pebble",
    "Hoja": "leaf",
    "Estrella": "star",
    "Corazón": "heart",
    "Cruz": "cross",
    "Barras horizontales": "horizontal_bars",
    "Barras verticales": "vertical_bars",
    "Cuadrado espaciado": "gapped_square",
}
MODULE_SHAPE_REVERSE = {v: k for k, v in MODULE_SHAPE_MAP.items()}

FINDER_FRAME_MAP = {
    "Cuadrado": "square",
    "Cuadrado suave": "soft_square",
    "Círculo": "circle",
    "Hoja": "leaf",
    "Diamante": "diamond",
    "Escudo": "shield",
}
FINDER_FRAME_REVERSE = {v: k for k, v in FINDER_FRAME_MAP.items()}
FINDER_FRAME_REVERSE["rounded"] = "Cuadrado suave"

FINDER_CENTER_MAP = {
    "Cuadrado": "square",
    "Cuadrado suave": "soft_square",
    "Círculo": "circle",
    "Diamante": "diamond",
    "Hoja": "leaf",
    "Estrella": "star",
    "Corazón": "heart",
}
FINDER_CENTER_REVERSE = {v: k for k, v in FINDER_CENTER_MAP.items()}
FINDER_CENTER_REVERSE["rounded"] = "Cuadrado suave"

QR_FONT_MAP = {
    "Inter / Sans-Serif": "Sans-Serif",
    "JetBrains / Monospace": "Monospace",
    "Serif": "Serif",
    "Trebuchet": "Trebuchet",
    "Impact": "Impact",
    "Futura": "Futura",
}
QR_FONT_REVERSE = {v: k for k, v in QR_FONT_MAP.items()}

GRADIENT_TYPE_MAP = {
    "Sólido": "none",
    "Lineal horizontal": "linear_h",
    "Lineal vertical": "linear_v",
    "Diagonal": "linear_diag",
    "Radial": "radial",
}
GRADIENT_TYPE_REVERSE = {v: k for k, v in GRADIENT_TYPE_MAP.items()}

LOGO_PAD_SHAPE_MAP = {
    "Cuadrado redondeado": "rounded",
    "Círculo": "circle",
}
LOGO_PAD_SHAPE_REVERSE = {v: k for k, v in LOGO_PAD_SHAPE_MAP.items()}

FRAME_STYLE_MAP = {
    "Sin marco": "none",
    "Tarjeta minimal": "minimal_card",
    "Etiqueta inferior": "banner_bottom",
    "Etiqueta superior": "banner_top",
}
FRAME_STYLE_REVERSE = {v: k for k, v in FRAME_STYLE_MAP.items()}

WIFI_SECURITY_MAP = {
    "WPA / WPA2": "WPA",
    "WEP": "WEP",
    "Sin clave": "NOPASS",
}

ERROR_CORRECTION_OPTIONS = ["L · 7%", "M · 15%", "Q · 25%", "H · 30%"]
ERROR_CORRECTION_LABEL_TO_CODE = {
    "L · 7%": "L",
    "M · 15%": "M",
    "Q · 25%": "Q",
    "H · 30%": "H",
}

# ---------------------------------------------------------------------------
# Presets de diseño QR (encabezados por NightRaven)
# ---------------------------------------------------------------------------
PRESET_THEMES = {
    "NightRaven": {
        "module": OBSIDIAN,
        "back": PAPER,
        "fframe": AZURE,
        "fcenter": CRIMSON,
        "mshape": "rounded",
        "ffshape": "soft_square",
        "fcshape": "soft_square",
    },
    "Clásico": {
        "module": "#09090B",
        "back": PAPER,
        "fframe": "#09090B",
        "fcenter": "#09090B",
        "mshape": "square",
        "ffshape": "square",
        "fcshape": "square",
    },
    "Redondeado": {
        "module": "#18181B",
        "back": PAPER,
        "fframe": "#18181B",
        "fcenter": "#18181B",
        "mshape": "rounded",
        "ffshape": "soft_square",
        "fcshape": "circle",
    },
    "Matriz de Puntos": {
        "module": "#09090B",
        "back": PAPER,
        "fframe": "#09090B",
        "fcenter": "#09090B",
        "mshape": "dots",
        "ffshape": "circle",
        "fcshape": "circle",
    },
    "Obsidian": {
        "module": ON_DARK,
        "back": OBSIDIAN,
        "fframe": "#60A5FA",
        "fcenter": ON_DARK,
        "mshape": "soft_rounded",
        "ffshape": "soft_square",
        "fcshape": "circle",
    },
    "Bosque": {
        "module": "#166534",
        "back": "#F0FDF4",
        "fframe": "#15803D",
        "fcenter": "#166534",
        "mshape": "dots",
        "ffshape": "circle",
        "fcshape": "circle",
    },
    "Atardecer": {
        "module": "#C2410C",
        "back": "#FFF7ED",
        "fframe": "#EA580C",
        "fcenter": "#C2410C",
        "mshape": "diamond",
        "ffshape": "soft_square",
        "fcshape": "square",
    },
    "Neón": {
        "module": "#67E8F9",
        "back": "#083344",
        "fframe": "#22D3EE",
        "fcenter": "#67E8F9",
        "mshape": "rounded",
        "ffshape": "soft_square",
        "fcshape": "circle",
    },
}
