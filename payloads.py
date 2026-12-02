"""Formateadores y validadores de payloads para códigos QR."""

import math
import re
import urllib.parse
from datetime import datetime

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
_BTC_LEGACY_RE = re.compile(r"^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$")
_BTC_BECH32_RE = re.compile(r"^(bc1|tb1)[a-zA-HJ-NP-Z0-9]{11,71}$", re.IGNORECASE)


def _clean_line(value: str) -> str:
    """Elimina saltos de línea y espacios extremos en campos de una sola línea."""
    if not value:
        return ""
    return value.replace("\r", " ").replace("\n", " ").strip()


def clean_phone_number(phone: str) -> str:
    """Limpia caracteres no numéricos excepto el signo +."""
    if not phone:
        return ""
    return "".join(c for c in phone if c.isdigit() or c == "+")


def format_url(url: str) -> str:
    """Formatea una URL asegurando el esquema http/https sin duplicarlo por mayúsculas."""
    if not url or not url.strip():
        return ""
    cleaned = url.strip()
    if not cleaned.lower().startswith(("http://", "https://")):
        cleaned = "https://" + cleaned
    return cleaned


def format_whatsapp(phone: str, message: str = "") -> str:
    """Genera enlace oficial de WhatsApp wa.me con mensaje codificado."""
    phone_clean = clean_phone_number(phone).lstrip("+")
    if not phone_clean:
        return ""
    if message and message.strip():
        encoded_msg = urllib.parse.quote(message.strip())
        return f"https://wa.me/{phone_clean}?text={encoded_msg}"
    return f"https://wa.me/{phone_clean}"


def format_email(to: str, subject: str = "", body: str = "") -> str:
    """Genera URI mailto:."""
    if not to or not to.strip():
        return ""
    params = []
    if subject and subject.strip():
        params.append(f"subject={urllib.parse.quote(subject.strip())}")
    if body and body.strip():
        params.append(f"body={urllib.parse.quote(body.strip())}")
    query = "&".join(params)
    target = to.strip()
    return f"mailto:{target}?{query}" if query else f"mailto:{target}"


def format_phone(phone: str) -> str:
    """Genera URI tel:."""
    clean = clean_phone_number(phone)
    return f"tel:{clean}" if clean else ""


def format_sms(phone: str, message: str = "") -> str:
    """Genera cadena SMSTO:."""
    clean = clean_phone_number(phone)
    if not clean:
        return ""
    return f"smsto:{clean}:{message.strip() if message else ''}"


def validate_geo(lat: str, lng: str) -> tuple[bool, str]:
    """Valida coordenadas geográficas (latitud [-90, 90], longitud [-180, 180])."""
    lat_s = (lat or "").strip()
    lng_s = (lng or "").strip()
    if not lat_s and not lng_s:
        return False, ""
    if not lat_s or not lng_s:
        return False, "Ingresa tanto la latitud como la longitud."
    try:
        lat_val = float(lat_s)
        lng_val = float(lng_s)
    except ValueError:
        return False, "Latitud y longitud deben ser números decimales válidos."
    if not (-90.0 <= lat_val <= 90.0):
        return False, "La latitud debe estar entre -90 y 90."
    if not (-180.0 <= lng_val <= 180.0):
        return False, "La longitud debe estar entre -180 y 180."
    return True, ""


def format_geo(lat: str, lng: str) -> str:
    """Genera URI geo:lat,lng si ambos valores están presentes."""
    lat_s = (lat or "").strip()
    lng_s = (lng or "").strip()
    if not lat_s or not lng_s:
        return ""
    return f"geo:{lat_s},{lng_s}"


def format_text(text: str) -> str:
    """Retorna texto plano sin espacios extremos."""
    return text.strip() if text and text.strip() else ""


def format_wifi(ssid: str, password: str = "", security: str = "WPA", hidden: bool = False) -> str:
    """Genera cadena estándar WIFI:S:<ssid>;T:<security>;P:<password>;H:<hidden>;;."""
    if not ssid or not ssid.strip():
        return ""
    raw_sec = (security or "NOPASS").strip().upper()
    if raw_sec in ("NONE", "NOPASS", "SIN CLAVE", "SIN CLAVE (NINGUNA)"):
        sec = "NOPASS"
    elif "WPA" in raw_sec:
        sec = "WPA"
    elif "WEP" in raw_sec:
        sec = "WEP"
    else:
        sec = raw_sec

    h_str = "true" if hidden else "false"

    def escape_wifi(val: str) -> str:
        for char in ["\\", ";", ",", ":", '"']:
            val = val.replace(char, f"\\{char}")
        return val

    e_ssid = escape_wifi(ssid.strip())
    e_pass = "" if sec == "NOPASS" else escape_wifi(password or "")
    return f"WIFI:S:{e_ssid};T:{sec};P:{e_pass};H:{h_str};;"


def format_vcard(
    first_name: str,
    last_name: str = "",
    org: str = "",
    phone: str = "",
    email: str = "",
    url: str = "",
) -> str:
    """Genera ficha de contacto en formato vCard 3.0 o cadena vacía si no hay datos."""
    fn = _clean_line(first_name)
    ln = _clean_line(last_name)
    org_c = _clean_line(org)
    phone_c = clean_phone_number(phone)
    email_c = _clean_line(email)
    url_c = format_url(url) if url and url.strip() else ""

    if not any([fn, ln, org_c, phone_c, email_c, url_c]):
        return ""

    full_name = f"{fn} {ln}".strip()
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{ln};{fn};;;",
        f"FN:{full_name}",
    ]
    if org_c:
        lines.append(f"ORG:{org_c}")
    if phone_c:
        lines.append(f"TEL;TYPE=CELL:{phone_c}")
    if email_c:
        lines.append(f"EMAIL:{email_c}")
    if url_c:
        lines.append(f"URL:{url_c}")
    lines.append("END:VCARD")
    return "\n".join(lines)


def _normalize_ical_datetime(raw_dt: str) -> str:
    """Normaliza fecha ISO a formato básico RFC 5545 (YYYYMMDDTHHMMSS)."""
    cleaned = raw_dt.strip().replace("-", "").replace(":", "").replace(" ", "T")
    if len(cleaned) == 13 and "T" in cleaned:
        cleaned += "00"
    return cleaned


def format_vcalendar(title: str, location: str = "", start_iso: str = "", end_iso: str = "") -> str:
    """Genera evento vCalendar RFC 5545 compatible con iOS y Android."""
    title_c = _clean_line(title)
    if not title_c:
        return ""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "BEGIN:VEVENT",
        f"SUMMARY:{title_c}",
    ]
    loc_c = _clean_line(location)
    if loc_c:
        lines.append(f"LOCATION:{loc_c}")
    if start_iso and start_iso.strip():
        lines.append(f"DTSTART:{_normalize_ical_datetime(start_iso)}")
    if end_iso and end_iso.strip():
        lines.append(f"DTEND:{_normalize_ical_datetime(end_iso)}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\n".join(lines)


def format_bitcoin(address: str, amount: str = "", label: str = "") -> str:
    """Genera URI bitcoin:."""
    if not address or not address.strip():
        return ""
    params = []
    if amount and amount.strip():
        params.append(f"amount={amount.strip()}")
    if label and label.strip():
        params.append(f"label={urllib.parse.quote(label.strip())}")
    query = "&".join(params)
    addr = address.strip()
    return f"bitcoin:{addr}?{query}" if query else f"bitcoin:{addr}"


def validate_url(url: str) -> tuple[bool, str]:
    """Valida una URL verificando esquema/dominio válido y ausencia de espacios."""
    cleaned = (url or "").strip()
    if not cleaned:
        return True, ""
    if any(ch.isspace() for ch in cleaned):
        return False, "La URL no debe contener espacios."
    try:
        parsed = urllib.parse.urlparse(format_url(cleaned))
        host = parsed.hostname or ""
    except ValueError:
        return False, "La URL ingresada no tiene un formato válido."
    if not host or host.startswith(".") or host.endswith(".") or ".." in host:
        return False, "URL no válida: incluye un dominio válido (ej. https://ejemplo.com)."
    if host.lower() != "localhost" and "." not in host:
        return False, "URL no válida: incluye un dominio válido (ej. https://ejemplo.com)."
    return True, ""


def validate_email(email: str) -> tuple[bool, str]:
    """Valida formato básico usuario@dominio.tld para correos electrónicos."""
    cleaned = (email or "").strip()
    if not cleaned:
        return True, ""
    if not _EMAIL_RE.match(cleaned):
        return False, "Correo electrónico no válido (ej. nombre@dominio.com)."
    return True, ""


def validate_phone(phone: str) -> tuple[bool, str]:
    """Valida cantidad mínima y máxima de dígitos en un número telefónico."""
    cleaned = (phone or "").strip()
    if not cleaned:
        return True, ""
    digits = sum(1 for c in cleaned if c.isdigit())
    if not (7 <= digits <= 15):
        return False, "Ingresa un teléfono válido (7 a 15 dígitos, ej. +5215512345678)."
    return True, ""


def validate_wifi(ssid: str, password: str, security: str) -> tuple[bool, str]:
    """Valida longitud mínima de clave Wi-Fi según el cifrado elegido."""
    if not (ssid or "").strip():
        return True, ""
    raw_sec = (security or "NOPASS").strip().upper()
    if raw_sec in ("NONE", "NOPASS", "SIN CLAVE", "SIN CLAVE (NINGUNA)"):
        sec = "NOPASS"
    elif "WPA" in raw_sec:
        sec = "WPA"
    elif "WEP" in raw_sec:
        sec = "WEP"
    else:
        sec = raw_sec

    pw = password or ""
    if sec == "WPA" and 0 < len(pw) < 8:
        return False, "WPA/WPA2 requiere al menos 8 caracteres en la contraseña."
    if sec == "WEP" and pw and len(pw) not in (5, 10, 13, 26):
        return False, "WEP requiere 5 o 13 caracteres (o 10/26 dígitos hex)."
    return True, ""


def validate_vcalendar_dates(start_iso: str, end_iso: str) -> tuple[bool, str]:
    """Valida fechas ISO de inicio y fin para eventos vCalendar."""
    start_s = (start_iso or "").strip()
    end_s = (end_iso or "").strip()
    start_dt = None
    end_dt = None
    try:
        if start_s:
            start_dt = datetime.fromisoformat(start_s)
        if end_s:
            end_dt = datetime.fromisoformat(end_s)
    except ValueError:
        return False, "Formato de fecha inválido. Usa YYYY-MM-DDTHH:MM."
    if start_dt and end_dt and end_dt < start_dt:
        return False, "La fecha de fin no puede ser anterior a la de inicio."
    return True, ""


def validate_bitcoin(address: str, amount: str = "") -> tuple[bool, str]:
    """Valida formato de dirección Bitcoin (Legacy/Bech32) y monto positivo."""
    addr = (address or "").strip()
    if not addr:
        return True, ""
    if not (_BTC_LEGACY_RE.match(addr) or _BTC_BECH32_RE.match(addr)):
        return False, "Dirección Bitcoin no válida (debe iniciar con 1, 3 o bc1)."
    amt_s = (amount or "").strip()
    if amt_s:
        try:
            val = float(amt_s)
        except ValueError:
            return False, "El monto BTC debe ser un número mayor que 0."
        if not math.isfinite(val) or val <= 0.0:
            return False, "El monto BTC debe ser un número mayor que 0."
    return True, ""


def validate_vcard(phone: str = "", email: str = "", url: str = "") -> tuple[bool, str, str]:
    """Valida los campos estructurados de vCard devolviendo (ok, mensaje, campo)."""
    if (phone or "").strip():
        ok, err = validate_phone(phone)
        if not ok:
            return False, err, "phone"
    if (email or "").strip():
        ok, err = validate_email(email)
        if not ok:
            return False, err, "email"
    if (url or "").strip():
        ok, err = validate_url(url)
        if not ok:
            return False, err, "url"
    return True, "", ""
