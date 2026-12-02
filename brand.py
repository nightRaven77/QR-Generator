"""Gestión híbrida de identidad de marca (brand.json base + override local de usuario)."""

import copy
import json
import os
import re

import theme

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

DEFAULT_BRAND_CONFIG = {
    "brand_name": "NightRaven",
    "app_subtitle": "QR Studio",
    "window_title": "NightRaven · QR Studio",
    "topbar_tagline": "Generador profesional de códigos QR · Validación de contraste WCAG",
    "footer_signature": "Erick David Mejía Pérez · NightRaven",
    "default_caption": "NightRaven · QR Studio",
    "accent_color": theme.AZURE,
    "accent_hover": theme.AZURE_HOVER,
    "secondary_color": theme.CRIMSON,
    "logo_dark_path": "media/brand/renders/nightraven-mark-dark.png",
    "logo_light_path": "media/brand/renders/nightraven-mark-light.png",
    "logo_svg_path": "media/brand/originals/nightraven-mark.svg",
    "app_name": "QRGenerator",
    "bundle_id": "com.erickmejia.qrgenerator",
    "icon_win": "media/favicon.ico",
    "icon_mac": "media/app-icon.icns",
    "icon_png": "media/app-icon.png",
}

TEXT_OVERRIDE_KEYS = (
    "brand_name",
    "app_subtitle",
    "topbar_tagline",
    "footer_signature",
    "default_caption",
)


def is_valid_hex_color(value: str) -> bool:
    """Verifica si value es un color hexadecimal válido #RRGGBB."""
    return isinstance(value, str) and bool(_HEX_RE.match(value.strip()))


def darken_hex(hex_color: str, factor: float = 0.84) -> str:
    """Calcula una variante más oscura para estado hover a partir de #RRGGBB."""
    if not is_valid_hex_color(hex_color):
        return theme.AZURE_HOVER
    r, g, b = theme.hex_to_rgb(hex_color)
    clamped = max(0.2, min(1.0, float(factor)))
    return f"#{round(r * clamped):02X}{round(g * clamped):02X}{round(b * clamped):02X}"


def validate_brand_accent(hex_color: str) -> tuple[bool, str]:
    """Valida formato hex y contraste WCAG AA >= 4.5:1 con texto blanco."""
    cleaned = (hex_color or "").strip().upper()
    if not is_valid_hex_color(cleaned):
        return False, "Color de acento inválido. Usa formato hexadecimal #RRGGBB."
    ratio = theme.contrast_ratio_hex(cleaned, theme.PAPER)
    if ratio < 4.5:
        return (
            False,
            f"El acento {cleaned} tiene contraste {ratio:.1f}:1 sobre texto blanco (mínimo WCAG AA: 4.5:1).",
        )
    return True, ""


def load_base_brand(brand_json_path: str | None = None) -> dict:
    """Carga la configuración base desde brand.json con fallback seguro a NightRaven."""
    base = copy.deepcopy(DEFAULT_BRAND_CONFIG)
    if not brand_json_path or not os.path.isfile(brand_json_path):
        return base
    try:
        with open(brand_json_path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return base

    if not isinstance(raw, dict):
        return base

    for key in DEFAULT_BRAND_CONFIG:
        val = raw.get(key)
        if isinstance(val, str) and val.strip():
            base[key] = val.strip()

    ok_acc, _ = validate_brand_accent(base["accent_color"])
    if not ok_acc:
        base["accent_color"] = DEFAULT_BRAND_CONFIG["accent_color"]
        base["accent_hover"] = DEFAULT_BRAND_CONFIG["accent_hover"]
    elif not is_valid_hex_color(str(raw.get("accent_hover", ""))):
        base["accent_hover"] = darken_hex(base["accent_color"])

    if not is_valid_hex_color(base["secondary_color"]):
        base["secondary_color"] = DEFAULT_BRAND_CONFIG["secondary_color"]

    return base


def resolve_effective_brand(base_brand: dict, user_override: dict | None = None) -> dict:
    """Fusiona base_brand con user_override validando contraste, título derivado y logo."""
    cfg = copy.deepcopy(DEFAULT_BRAND_CONFIG)
    if isinstance(base_brand, dict):
        for key, val in base_brand.items():
            if isinstance(val, str) and val.strip():
                cfg[key] = val.strip()

    ov = user_override if isinstance(user_override, dict) else {}
    is_custom = False

    base_name = cfg["brand_name"]
    base_sub = cfg["app_subtitle"]
    base_caption = cfg["default_caption"]

    for key in TEXT_OVERRIDE_KEYS:
        val = ov.get(key)
        if isinstance(val, str) and val.strip():
            cleaned = val.strip()
            if cleaned != cfg.get(key):
                is_custom = True
            cfg[key] = cleaned

    if (
        cfg["brand_name"] != base_name or cfg["app_subtitle"] != base_sub
    ) or (isinstance(ov.get("brand_name"), str) and ov["brand_name"].strip()) or (
        isinstance(ov.get("app_subtitle"), str) and ov["app_subtitle"].strip()
    ):
        cfg["window_title"] = f"{cfg['brand_name']} · {cfg['app_subtitle']}"
        if not (isinstance(ov.get("default_caption"), str) and ov["default_caption"].strip()):
            if cfg["default_caption"] == base_caption:
                cfg["default_caption"] = cfg["window_title"]

    ov_accent = ov.get("accent_color")
    if isinstance(ov_accent, str) and ov_accent.strip():
        cand = ov_accent.strip().upper()
        ok_acc, _ = validate_brand_accent(cand)
        if ok_acc:
            if cand.upper() != cfg["accent_color"].upper():
                is_custom = True
            cfg["accent_color"] = cand
            cfg["accent_hover"] = darken_hex(cand)

    ov_sec = ov.get("secondary_color")
    if isinstance(ov_sec, str) and is_valid_hex_color(ov_sec.strip()):
        sec_cand = ov_sec.strip().upper()
        if sec_cand != cfg["secondary_color"].upper():
            is_custom = True
        cfg["secondary_color"] = sec_cand

    custom_logo = ov.get("custom_logo_path")
    has_custom_logo = isinstance(custom_logo, str) and bool(custom_logo.strip()) and os.path.isfile(custom_logo.strip())
    cfg["custom_logo_path"] = custom_logo.strip() if has_custom_logo else None
    cfg["has_custom_logo"] = has_custom_logo
    if has_custom_logo:
        is_custom = True

    cfg["is_custom"] = is_custom
    return cfg
