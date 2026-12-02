"""Persistencia local atómica para preferencias, presets personalizados e historial."""

import copy
import json
import os
import sys
import uuid
from datetime import datetime

from PIL import Image

SCHEMA_VERSION = 1
MAX_HISTORY_ITEMS = 20

DEFAULT_SETTINGS = {
    "schema_version": SCHEMA_VERSION,
    "appearance_mode": "Dark",
    "payload_type": "URL",
    "export_format": "PNG",
    "target_resolution": "1200px",
    "design": {},
    "brand_override": {},
}


def get_default_storage_dir() -> str:
    """Retorna la ruta estándar de datos de usuario según el sistema operativo."""
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "NightRavenQRStudio")
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
        return os.path.join(appdata, "NightRavenQRStudio")
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(xdg, "nightraven-qr-studio")


class StudioStorage:
    """Gestiona settings.json, custom_presets.json y history.json con escritura atómica."""

    def __init__(self, base_dir: str | None = None):
        self.base_dir = base_dir or get_default_storage_dir()
        self.settings_path = os.path.join(self.base_dir, "settings.json")
        self.presets_path = os.path.join(self.base_dir, "custom_presets.json")
        self.history_path = os.path.join(self.base_dir, "history.json")

    def _read_json(self, path: str, default: dict) -> dict:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass
        return copy.deepcopy(default)

    def _write_json_atomic(self, path: str, payload: dict) -> None:
        os.makedirs(self.base_dir, exist_ok=True)
        tmp_path = f"{path}.{uuid.uuid4().hex}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
        except OSError:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

    # -----------------------------------------------------------------
    # PREFERENCIAS GENERALES
    # -----------------------------------------------------------------
    def load_settings(self) -> dict:
        """Carga preferencias de usuario con valores por defecto seguros."""
        raw = self._read_json(self.settings_path, DEFAULT_SETTINGS)
        merged = copy.deepcopy(DEFAULT_SETTINGS)
        for key in ("appearance_mode", "payload_type", "export_format", "target_resolution"):
            if isinstance(raw.get(key), str) and raw[key].strip():
                merged[key] = raw[key]
        if isinstance(raw.get("design"), dict):
            merged["design"] = copy.deepcopy(raw["design"])
        if isinstance(raw.get("brand_override"), dict):
            merged["brand_override"] = copy.deepcopy(raw["brand_override"])
        return merged

    def save_settings(self, settings: dict) -> None:
        """Guarda preferencias de usuario en settings.json."""
        payload = copy.deepcopy(DEFAULT_SETTINGS)
        if isinstance(settings, dict):
            for key in ("appearance_mode", "payload_type", "export_format", "target_resolution"):
                if isinstance(settings.get(key), str) and settings[key].strip():
                    payload[key] = settings[key]
            if isinstance(settings.get("design"), dict):
                payload["design"] = copy.deepcopy(settings["design"])
            if isinstance(settings.get("brand_override"), dict):
                payload["brand_override"] = copy.deepcopy(settings["brand_override"])
        payload["schema_version"] = SCHEMA_VERSION
        self._write_json_atomic(self.settings_path, payload)

    def save_custom_brand_logo(self, source_path: str) -> str:
        """Valida y guarda atómicamente el logotipo personalizado de marca en PNG RGBA."""
        if not source_path or not os.path.isfile(source_path):
            raise FileNotFoundError("No se encontró el archivo de logotipo seleccionado.")
        os.makedirs(self.base_dir, exist_ok=True)
        target_path = os.path.join(self.base_dir, "custom_brand_logo.png")
        tmp_path = f"{target_path}.{uuid.uuid4().hex}.tmp"
        try:
            with Image.open(source_path) as im:
                rgba = im.convert("RGBA")
                rgba.save(tmp_path, format="PNG")
            os.replace(tmp_path, target_path)
            return target_path
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

    def clear_custom_brand_logo(self) -> None:
        """Elimina el logotipo personalizado guardado localmente si existe."""
        target_path = os.path.join(self.base_dir, "custom_brand_logo.png")
        if os.path.exists(target_path):
            try:
                os.remove(target_path)
            except OSError:
                pass

    # -----------------------------------------------------------------
    # PRESETS PERSONALIZADOS
    # -----------------------------------------------------------------
    def list_custom_presets(self) -> dict[str, dict]:
        """Retorna el diccionario {nombre: diseño} de presets personalizados."""
        raw = self._read_json(self.presets_path, {"schema_version": SCHEMA_VERSION, "presets": {}})
        presets = raw.get("presets")
        if not isinstance(presets, dict):
            return {}
        return {str(k): copy.deepcopy(v) for k, v in presets.items() if isinstance(k, str) and isinstance(v, dict)}

    def save_custom_preset(
        self,
        name: str,
        design: dict,
        protected_names: set[str] | None = None,
    ) -> str:
        """Guarda o actualiza un preset personalizado validando nombre y nombres base reservados."""
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValueError("Ingresa un nombre para el preset.")
        if protected_names:
            reserved = {p.strip().lower() for p in protected_names}
            if cleaned.lower() in reserved:
                raise ValueError(f"'{cleaned}' es un preset base reservado. Elige otro nombre.")

        presets = self.list_custom_presets()
        presets[cleaned] = copy.deepcopy(design)
        self._write_json_atomic(
            self.presets_path,
            {"schema_version": SCHEMA_VERSION, "presets": presets},
        )
        return cleaned

    def delete_custom_preset(self, name: str) -> bool:
        """Elimina un preset personalizado por nombre."""
        presets = self.list_custom_presets()
        if name not in presets:
            return False
        del presets[name]
        self._write_json_atomic(
            self.presets_path,
            {"schema_version": SCHEMA_VERSION, "presets": presets},
        )
        return True

    # -----------------------------------------------------------------
    # HISTORIAL DE GENERACIÓN
    # -----------------------------------------------------------------
    def list_history(self, query: str = "") -> list[dict]:
        """Lista el historial reciente (más nuevo primero), filtrado por query opcional."""
        raw = self._read_json(self.history_path, {"schema_version": SCHEMA_VERSION, "items": []})
        items = raw.get("items")
        if not isinstance(items, list):
            return []
        valid = [copy.deepcopy(it) for it in items if isinstance(it, dict) and it.get("id")]
        q = (query or "").strip().lower()
        if not q:
            return valid
        return [
            it
            for it in valid
            if q in str(it.get("payload_type", "")).lower()
            or q in str(it.get("summary", "")).lower()
            or q in str(it.get("timestamp", "")).lower()
        ]

    def add_history_entry(
        self,
        payload_type: str,
        summary: str,
        form_data: dict,
        design: dict,
    ) -> dict:
        """Agrega una entrada al historial, deduplicando consecutivas y limitando a 20 elementos."""
        items = self.list_history()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        clean_summary = (summary or "").strip()

        if items and items[0].get("payload_type") == payload_type and items[0].get("summary") == clean_summary:
            entry = items[0]
            entry["timestamp"] = now_str
            entry["form_data"] = copy.deepcopy(form_data)
            entry["design"] = copy.deepcopy(design)
        else:
            entry = {
                "id": uuid.uuid4().hex[:10],
                "timestamp": now_str,
                "payload_type": payload_type,
                "summary": clean_summary,
                "form_data": copy.deepcopy(form_data),
                "design": copy.deepcopy(design),
            }
            items.insert(0, entry)

        items = items[:MAX_HISTORY_ITEMS]
        self._write_json_atomic(
            self.history_path,
            {"schema_version": SCHEMA_VERSION, "items": items},
        )
        return copy.deepcopy(entry)

    def delete_history_entry(self, entry_id: str) -> bool:
        """Elimina una entrada específica del historial por id."""
        items = self.list_history()
        filtered = [it for it in items if it.get("id") != entry_id]
        if len(filtered) == len(items):
            return False
        self._write_json_atomic(
            self.history_path,
            {"schema_version": SCHEMA_VERSION, "items": filtered},
        )
        return True

    def clear_history(self) -> None:
        """Vacía completamente el historial."""
        self._write_json_atomic(
            self.history_path,
            {"schema_version": SCHEMA_VERSION, "items": []},
        )
