"""Formateadores y validadores de payloads para códigos QR."""

import urllib.parse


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
