"""Generador de iconos geométricos monocromos para QR Studio (NightRaven)."""

import math

import customtkinter
from PIL import Image, ImageDraw

import theme


def _hex_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = theme.hex_to_rgb(hex_color)
    return (r, g, b, alpha)


def _draw_icon(name: str, color_rgba: tuple[int, int, int, int], size: int) -> Image.Image:
    """Dibuja un icono monocromo con supersampling 2x en una rejilla 24x24."""
    scale = 2
    canvas_sz = size * scale
    img = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    u = canvas_sz / 24.0
    sw = max(2, round(1.85 * u))

    def p(x: float, y: float) -> tuple[float, float]:
        return (x * u, y * u)

    def line(pts, width=sw):
        draw.line([p(x, y) for x, y in pts], fill=color_rgba, width=width, joint="curve")

    def rect(x1, y1, x2, y2, radius=0.0, fill=None, outline=True):
        coords = [x1 * u, y1 * u, x2 * u, y2 * u]
        out = color_rgba if outline else None
        if radius > 0:
            draw.rounded_rectangle(coords, radius=radius * u, fill=fill, outline=out, width=sw if outline else 0)
        else:
            draw.rectangle(coords, fill=fill, outline=out, width=sw if outline else 0)

    def ellipse(x1, y1, x2, y2, fill=None, outline=True):
        coords = [x1 * u, y1 * u, x2 * u, y2 * u]
        draw.ellipse(coords, fill=fill, outline=color_rgba if outline else None, width=sw if outline else 0)

    if name == "url":
        # Cadena / enlace diagonal
        line([(9.5, 14.5), (14.5, 9.5)])
        draw.arc([3 * u, 9 * u, 13 * u, 19 * u], start=45, end=270, fill=color_rgba, width=sw)
        draw.arc([11 * u, 5 * u, 21 * u, 15 * u], start=225, end=90, fill=color_rgba, width=sw)
    elif name == "whatsapp":
        # Burbuja de diálogo limpia
        draw.arc([4 * u, 4 * u, 20 * u, 19 * u], start=145, end=110, fill=color_rgba, width=sw)
        line([(6.3, 16.5), (4.5, 20.0), (8.8, 18.7)])
        line([(9.2, 9.8), (11.0, 12.2), (14.8, 13.8)])
    elif name == "wifi":
        # Arcos concéntricos + punto
        draw.arc([3 * u, 6 * u, 21 * u, 24 * u], start=225, end=315, fill=color_rgba, width=sw)
        draw.arc([6.5 * u, 9.5 * u, 17.5 * u, 20.5 * u], start=225, end=315, fill=color_rgba, width=sw)
        ellipse(10.8, 16.5, 13.2, 18.9, fill=color_rgba, outline=False)
    elif name == "vcard":
        # Tarjeta de identidad
        rect(3, 5, 21, 19, radius=2.2)
        ellipse(6.5, 8.2, 10.5, 12.2)
        line([(5.8, 16.0), (8.5, 13.8), (11.2, 16.0)])
        line([(13.5, 9.8), (18.5, 9.8)])
        line([(13.5, 13.6), (17.5, 13.6)])
    elif name == "email":
        # Sobre
        rect(3, 5.5, 21, 18.5, radius=2.0)
        line([(3.8, 6.6), (12.0, 13.2), (20.2, 6.6)])
    elif name == "sms":
        # Burbuja con líneas
        rect(3.5, 4.5, 20.5, 16.5, radius=2.5)
        line([(7.5, 16.5), (6.5, 20.0), (11.0, 16.5)])
        line([(7.5, 9.5), (16.5, 9.5)])
        line([(7.5, 12.6), (13.8, 12.6)])
    elif name == "phone":
        # Teléfono geométrico
        rect(6.5, 3, 17.5, 21, radius=2.4)
        line([(10.5, 18.0), (13.5, 18.0)])
        line([(10.0, 5.5), (14.0, 5.5)])
    elif name == "geo":
        # Pin de ubicación
        draw.arc([5.5 * u, 3.2 * u, 18.5 * u, 16.2 * u], start=165, end=15, fill=color_rgba, width=sw)
        line([(5.8, 11.4), (12.0, 20.8), (18.2, 11.4)])
        ellipse(9.8, 7.6, 14.2, 12.0)
    elif name == "text":
        # Líneas de documento
        line([(4.5, 6.5), (19.5, 6.5)])
        line([(4.5, 10.5), (19.5, 10.5)])
        line([(4.5, 14.5), (16.0, 14.5)])
        line([(4.5, 18.5), (12.0, 18.5)])
    elif name == "calendar":
        # Calendario
        rect(4, 5.5, 20, 20, radius=2.0)
        line([(4.2, 10.0), (19.8, 10.0)])
        line([(8.2, 3.5), (8.2, 6.8)])
        line([(15.8, 3.5), (15.8, 6.8)])
        ellipse(7.8, 13.2, 10.2, 15.6, fill=color_rgba, outline=False)
    elif name == "bitcoin":
        # Moneda / B estilizada
        ellipse(4, 4, 20, 20)
        line([(10.0, 7.2), (10.0, 16.8)])
        line([(10.0, 8.2), (14.0, 8.2), (14.8, 9.8), (14.0, 11.8), (10.0, 11.8)])
        line([(10.0, 11.8), (14.5, 11.8), (15.3, 14.0), (14.5, 16.0), (10.0, 16.0)])
    elif name == "bulk":
        # Capas apiladas
        line([(12, 4), (20, 8), (12, 12), (4, 8), (12, 4)])
        line([(4, 12), (12, 16), (20, 12)])
        line([(4, 16), (12, 20), (20, 16)])
    elif name == "upload":
        line([(12, 15.5), (12, 5)])
        line([(7.5, 9.5), (12, 5), (16.5, 9.5)])
        line([(4.5, 15.5), (4.5, 19), (19.5, 19), (19.5, 15.5)])
    elif name == "file_import":
        rect(5, 3.5, 19, 20.5, radius=1.8)
        line([(8.5, 10.0), (15.5, 10.0)])
        line([(8.5, 13.8), (15.5, 13.8)])
        line([(8.5, 17.4), (12.8, 17.4)])
    elif name == "trash":
        line([(4.5, 6.5), (19.5, 6.5)])
        line([(9.2, 6.5), (9.2, 4.2), (14.8, 4.2), (14.8, 6.5)])
        line([(6.8, 6.5), (7.6, 19.8), (16.4, 19.8), (17.2, 6.5)])
        line([(10.4, 10.0), (10.4, 16.5)])
        line([(13.6, 10.0), (13.6, 16.5)])
    elif name == "copy":
        rect(8.5, 8.5, 19.5, 19.5, radius=1.8)
        line([(5.5, 15.5), (4.5, 15.5), (4.5, 4.5), (15.5, 4.5), (15.5, 5.5)])
    elif name == "download":
        line([(12, 4.5), (12, 15.5)])
        line([(7.5, 11.2), (12, 15.8), (16.5, 11.2)])
        line([(4.5, 17.2), (4.5, 20), (19.5, 20), (19.5, 17.2)])
    elif name == "sun":
        ellipse(8.2, 8.2, 15.8, 15.8)
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            x1, y1 = 12 + 5.6 * math.cos(rad), 12 + 5.6 * math.sin(rad)
            x2, y2 = 12 + 8.3 * math.cos(rad), 12 + 8.3 * math.sin(rad)
            line([(x1, y1), (x2, y2)])
    elif name == "moon":
        draw.arc([4.8 * u, 4.8 * u, 19.2 * u, 19.2 * u], start=65, end=295, fill=color_rgba, width=sw)
        draw.arc([8.5 * u, 4.5 * u, 20.5 * u, 16.5 * u], start=110, end=250, fill=color_rgba, width=sw)
    elif name == "swap":
        line([(5, 8.5), (19, 8.5)])
        line([(15, 5), (19, 8.5), (15, 12)])
        line([(19, 15.5), (5, 15.5)])
        line([(9, 12), (5, 15.5), (9, 19)])
    elif name == "reset":
        draw.arc([4.5 * u, 4.5 * u, 19.5 * u, 19.5 * u], start=45, end=315, fill=color_rgba, width=sw)
        line([(15.5, 4.5), (19.2, 6.2), (17.2, 9.8)])
    elif name == "check":
        ellipse(3.5, 3.5, 20.5, 20.5)
        line([(7.8, 12.2), (10.8, 15.2), (16.4, 9.2)])
    elif name == "warn":
        line([(12, 4), (20.5, 19.5), (3.5, 19.5), (12, 4)])
        line([(12, 10.0), (12, 14.2)])
        ellipse(11.1, 16.2, 12.9, 18.0, fill=color_rgba, outline=False)
    elif name == "error":
        ellipse(3.5, 3.5, 20.5, 20.5)
        line([(8.8, 8.8), (15.2, 15.2)])
        line([(15.2, 8.8), (8.8, 15.2)])
    elif name == "eye":
        draw.arc([3 * u, 6 * u, 21 * u, 18 * u], start=200, end=340, fill=color_rgba, width=sw)
        draw.arc([3 * u, 6 * u, 21 * u, 18 * u], start=20, end=160, fill=color_rgba, width=sw)
        ellipse(9.6, 9.6, 14.4, 14.4)
    elif name == "eye_off":
        draw.arc([3 * u, 6 * u, 21 * u, 18 * u], start=200, end=340, fill=color_rgba, width=sw)
        draw.arc([3 * u, 6 * u, 21 * u, 18 * u], start=20, end=160, fill=color_rgba, width=sw)
        line([(4.5, 4.5), (19.5, 19.5)])
    elif name == "spark":
        line([(12, 3.5), (14, 10), (20.5, 12), (14, 14), (12, 20.5), (10, 14), (3.5, 12), (10, 10), (12, 3.5)])
    elif name == "scan":
        # Esquinas de encuadre + haz horizontal de lectura QR
        line([(4, 8.5), (4, 4), (8.5, 4)])
        line([(15.5, 4), (20, 4), (20, 8.5)])
        line([(4, 15.5), (4, 20), (8.5, 20)])
        line([(15.5, 20), (20, 20), (20, 15.5)])
        line([(6.5, 12), (17.5, 12)])
    elif name == "history":
        ellipse(3.8, 3.8, 20.2, 20.2)
        line([(12, 7.5), (12, 12.2), (15.5, 14.5)])
    elif name == "bookmark":
        line([(6.5, 4), (17.5, 4), (17.5, 20), (12, 16), (6.5, 20), (6.5, 4)])
    elif name == "brand":
        # Etiqueta / insignia de identidad de marca
        rect(4, 4.5, 20, 19.5, radius=3.0)
        line([(12, 7.8), (13.3, 10.7), (16.2, 12.0), (13.3, 13.3), (12, 16.2), (10.7, 13.3), (7.8, 12.0), (10.7, 10.7), (12, 7.8)])

    return img.resize((size, size), Image.Resampling.LANCZOS)


class IconLibrary:
    """Caché de iconos CTkImage en variantes de contraste claro/oscuro."""

    def __init__(self):
        self._cache: dict[tuple[str, str, int], customtkinter.CTkImage] = {}

    def get(self, name: str, variant: str = "surface", size: int = 16) -> customtkinter.CTkImage:
        """
        Retorna CTkImage para el icono solicitado.
        variant: 'surface' (negro en claro, blanco en oscuro),
                 'accent' (blanco en ambos modos, para botones Azure/Crimson),
                 'ok' (verde legible), 'warn' (ámbar legible), 'muted' (gris neutro).
        """
        key = (name, variant, size)
        if key in self._cache:
            return self._cache[key]

        if variant == "accent":
            light_hex, dark_hex = theme.PAPER, theme.PAPER
        elif variant == "ok":
            light_hex, dark_hex = theme.STATUS_OK_TEXT
        elif variant == "warn":
            light_hex, dark_hex = theme.STATUS_WARN_TEXT
        elif variant == "muted":
            light_hex, dark_hex = theme.TEXT_MUTED
        else:
            light_hex, dark_hex = theme.TEXT_PRIMARY

        light_img = _draw_icon(name, _hex_rgba(light_hex), size)
        dark_img = _draw_icon(name, _hex_rgba(dark_hex), size)
        ctk_img = customtkinter.CTkImage(light_image=light_img, dark_image=dark_img, size=(size, size))
        self._cache[key] = ctk_img
        return ctk_img
