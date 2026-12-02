"""Módulo de importación y exportación por lotes con nombres inteligentes y cancelación."""

import csv
import os
import re
import threading
import unicodedata
from typing import Callable

import qrDinamico

_HEADER_COL0 = {"nombre", "name", "titulo", "title", "id", "archivo", "filename", "label", "etiqueta"}
_HEADER_COL1 = {"contenido", "content", "url", "texto", "text", "value", "valor", "data", "payload"}


def slugify_filename(text: str, max_len: int = 36) -> str:
    """Convierte texto o URL en un segmento seguro de nombre de archivo ASCII."""
    if not text:
        return "item"
    cleaned = text.strip()
    cleaned = re.sub(r"^https?://", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^www\.", "", cleaned, flags=re.IGNORECASE)
    normalized = unicodedata.normalize("NFKD", cleaned).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug or "item"


def parse_bulk_line(line: str) -> tuple[str | None, str]:
    """Separa opcionalmente 'nombre | contenido' o retorna (None, contenido)."""
    raw = line.strip()
    if "|" in raw:
        left, right = raw.split("|", 1)
        label = left.strip()
        payload = right.strip()
        if label and payload:
            return label, payload
    return None, raw


def parse_bulk_entries(raw_text: str) -> list[tuple[str | None, str]]:
    """Extrae entradas válidas (label_opcional, payload) de texto multi-línea."""
    entries: list[tuple[str | None, str]] = []
    for raw_line in (raw_text or "").splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        label, payload = parse_bulk_line(stripped)
        if payload:
            entries.append((label, payload))
    return entries


def import_bulk_file(path: str) -> list[tuple[str | None, str]]:
    """Importa entradas desde archivo .txt o .csv (1 o 2 columnas)."""
    entries: list[tuple[str | None, str]] = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        if path.lower().endswith(".csv"):
            reader = csv.reader(fh)
            for row_idx, row in enumerate(reader):
                cells = [c.strip() for c in row]
                non_empty = [c for c in cells if c]
                if not non_empty:
                    continue
                if len(cells) >= 2 and cells[0] and cells[1]:
                    if (
                        row_idx == 0
                        and cells[0].lower() in _HEADER_COL0
                        and cells[1].lower() in _HEADER_COL1
                    ):
                        continue
                    entries.append((cells[0], cells[1]))
                else:
                    if row_idx == 0 and non_empty[0].lower() in (_HEADER_COL0 | _HEADER_COL1):
                        continue
                    label, payload = parse_bulk_line(non_empty[0])
                    if payload:
                        entries.append((label, payload))
        else:
            for raw_line in fh:
                stripped = raw_line.strip()
                if stripped:
                    label, payload = parse_bulk_line(stripped)
                    if payload:
                        entries.append((label, payload))
    return entries


def build_unique_filename(
    index: int,
    label: str | None,
    payload: str,
    ext: str,
    used_names: set[str],
) -> str:
    """Construye un nombre único qr_001_slug.ext evitando colisiones en el lote."""
    base_slug = slugify_filename(label if label else payload)
    stem = f"qr_{index:03d}_{base_slug}"
    candidate = f"{stem}{ext}"
    suffix = 2
    while candidate.lower() in used_names:
        candidate = f"{stem}_{suffix}{ext}"
        suffix += 1
    used_names.add(candidate.lower())
    return candidate


def _save_pil(img, out_path: str, fmt: str):
    if fmt == "PDF":
        qrDinamico.flatten_rgba_to_rgb(img, matte_color="#ffffff").save(out_path, "PDF", resolution=300.0)
    elif fmt == "JPEG":
        qrDinamico.flatten_rgba_to_rgb(img, matte_color="#ffffff").save(out_path, "JPEG", quality=95)
    else:
        img.save(out_path, "PNG")


def run_bulk_export(
    entries: list[tuple[str | None, str]],
    dir_path: str,
    fmt: str,
    render_kwargs: dict,
    svg_kwargs: dict,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> dict:
    """Ejecuta la exportación de un lote completo soportando cancelación y reporte de progreso."""
    fmt_up = fmt.upper()
    ext_map = {"PNG": ".png", "JPEG": ".jpg", "SVG": ".svg", "PDF": ".pdf"}
    ext = ext_map.get(fmt_up, ".png")

    total = len(entries)
    used_names: set[str] = set()
    exported_files: list[str] = []

    for idx, (label, payload) in enumerate(entries, 1):
        if cancel_event is not None and cancel_event.is_set():
            return {
                "exported": len(exported_files),
                "total": total,
                "cancelled": True,
                "files": exported_files,
            }

        filename = build_unique_filename(idx, label, payload, ext, used_names)
        out_path = os.path.join(dir_path, filename)

        try:
            if fmt_up == "SVG":
                ok = qrDinamico.save_qr_as_svg(payload, out_path, **svg_kwargs)
                if not ok:
                    raise RuntimeError(f"No se pudo guardar {filename}")
            else:
                q_img = qrDinamico.makeQRDinamico(data=payload, **render_kwargs)
                _save_pil(q_img, out_path, fmt_up)
        except Exception as exc:
            raise RuntimeError(f"Error en la línea {idx}: {exc}") from exc

        exported_files.append(out_path)
        if on_progress is not None:
            on_progress(idx, total, filename)

    return {
        "exported": len(exported_files),
        "total": total,
        "cancelled": False,
        "files": exported_files,
    }
