"""Verificador real de decodificación QR usando zxing-cpp."""

from PIL import Image

import qrDinamico

try:
    import zxingcpp
except ImportError:  # pragma: no cover
    zxingcpp = None


def is_decoder_available() -> bool:
    """Indica si el decodificador zxing-cpp está disponible en el entorno."""
    return zxingcpp is not None


def verify_qr_image(img: Image.Image, expected_data: str | None = None) -> dict:
    """
    Intenta decodificar una imagen PIL como código QR.

    Retorna dict con llaves:
      - available (bool)
      - decoded (bool)
      - text (str)
      - matches (bool)
      - message (str)
    """
    if zxingcpp is None:
        return {
            "available": False,
            "decoded": False,
            "text": "",
            "matches": False,
            "message": "El verificador zxing-cpp no está instalado en este entorno.",
        }

    if img is None:
        return {
            "available": True,
            "decoded": False,
            "text": "",
            "matches": False,
            "message": "No hay una imagen QR generada para verificar.",
        }

    rgb_img = qrDinamico.flatten_rgba_to_rgb(img, matte_color="#ffffff")
    results = zxingcpp.read_barcodes(
        rgb_img,
        formats=zxingcpp.BarcodeFormat.QRCode,
        try_invert=True,
    )

    if not results:
        return {
            "available": True,
            "decoded": False,
            "text": "",
            "matches": False,
            "message": (
                "No se pudo decodificar el código QR. Revisa el contraste, "
                "el tamaño del logo o la escala del módulo."
            ),
        }

    decoded_text = results[0].text
    if expected_data is not None:
        matches = decoded_text == expected_data
        if matches:
            return {
                "available": True,
                "decoded": True,
                "text": decoded_text,
                "matches": True,
                "message": "Escaneo verificado: el contenido coincide al 100%.",
            }
        return {
            "available": True,
            "decoded": True,
            "text": decoded_text,
            "matches": False,
            "message": (
                f"El QR se leyó, pero su contenido difiere ({len(decoded_text)} vs {len(expected_data)} caracteres)."
            ),
        }

    return {
        "available": True,
        "decoded": True,
        "text": decoded_text,
        "matches": True,
        "message": "Código QR decodificado correctamente.",
    }
