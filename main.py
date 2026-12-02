"""Interfaz gráfica principal de NightRaven · QR Studio."""

import copy
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog

import customtkinter
from PIL import Image, ImageTk

try:
    from PIL import ImageGrab
except ImportError:
    ImageGrab = None

import brand
import bulk_export
import icons
import payloads
import qrDinamico
import storage
import theme
import verifier

# Modo oscuro Obsidian por defecto (conmutador a modo claro disponible en UI)
customtkinter.set_appearance_mode("Dark")
customtkinter.set_default_color_theme("blue")


def get_asset_path(relative_path: str) -> str:
    """Obtiene la ruta absoluta del recurso, compatible con PyInstaller y entorno local."""
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


PAYLOAD_CATALOG = [
    ("URL", "URL", "url"),
    ("WhatsApp", "WhatsApp", "whatsapp"),
    ("Wi-Fi", "Wi-Fi", "wifi"),
    ("vCard", "vCard", "vcard"),
    ("Correo", "Email", "email"),
    ("SMS", "SMS", "sms"),
    ("Teléfono", "Phone", "phone"),
    ("Ubicación", "Geo", "geo"),
    ("Texto", "Text", "text"),
    ("Evento", "Calendar", "calendar"),
    ("Bitcoin", "Bitcoin", "bitcoin"),
    ("Masivo", "Bulk", "bulk"),
]

SAMPLE_DATA = {
    "URL": {"url": "https://ejemplo.com"},
    "WhatsApp": {"phone": "+5215512345678", "message": "Hola, quisiera más información."},
    "Wi-Fi": {"ssid": "Red_Oficina", "password": "ClaveSegura2026", "sec": "WPA / WPA2", "hidden": False},
    "vCard": {
        "first_name": "Ana",
        "last_name": "López",
        "org": "Estudio Ejemplo",
        "phone": "+5215512345678",
        "email": "contacto@ejemplo.com",
        "url": "https://ejemplo.com",
    },
    "Email": {
        "to": "contacto@ejemplo.com",
        "subject": "Solicitud de información",
        "body": "Hola, me gustaría recibir detalles del proyecto.",
    },
    "SMS": {"phone": "+5215512345678", "message": "Hola, confirmo mi asistencia."},
    "Phone": {"phone": "+5215512345678"},
    "Geo": {"lat": "19.432608", "lng": "-99.133209"},
    "Text": {"text": "Código QR generado con NightRaven QR Studio."},
    "Calendar": {
        "title": "Revisión de Proyecto",
        "location": "Sala Principal",
        "start": "2026-11-15T10:00",
        "end": "2026-11-15T11:00",
    },
    "Bitcoin": {
        "address": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
        "amount": "0.005",
        "label": "Donación",
    },
    "Bulk": {
        "bulk_text": "https://ejemplo.com/item-1\nhttps://ejemplo.com/item-2\nhttps://ejemplo.com/item-3"
    },
}

BRAND_LABELS = {
    "whatsapp": "WhatsApp",
    "instagram": "Instagram",
    "facebook": "Facebook",
    "wifi": "Wi-Fi",
    "mail": "Correo",
    "phone": "Teléfono",
    "link": "Enlace",
}


class QRStudioApp(customtkinter.CTk):
    """Aplicación de escritorio NightRaven · QR Studio."""

    def __init__(self, storage_dir: str | None = None):
        super().__init__()

        self.storage = storage.StudioStorage(base_dir=storage_dir)
        self.base_brand = brand.load_base_brand(get_asset_path("brand.json"))
        self.brand_override = {}
        self.brand_cfg = brand.resolve_effective_brand(self.base_brand, self.brand_override)
        self.appearance_mode = "Dark"
        self.fonts = theme.FontResolver()
        self.icons = icons.IconLibrary()

        self.title(self.brand_cfg["window_title"])
        self.geometry("1180x780")
        self.minsize(980, 680)
        self.configure(fg_color=theme.BG_APP)

        self._load_app_icon()

        # Estado de contenido y diseño (preset inicial: NightRaven)
        initial = theme.PRESET_THEMES["NightRaven"]
        self.current_payload_type = "URL"
        self.active_preset_name = "NightRaven"
        self.active_studio_tab = "Estilo"

        self.module_color = initial["module"]
        self.back_color = initial["back"]
        self.finder_frame_color = initial["fframe"]
        self.finder_center_color = initial["fcenter"]
        self.logo_background_color = theme.PAPER
        self.gradient_type_label = tk.StringVar(value="Sólido")
        self.module_color_end = theme.AZURE
        self.logo_pad_shape_label = tk.StringVar(value="Cuadrado redondeado")
        self.frame_style_label = tk.StringVar(value="Sin marco")
        self.frame_color = theme.AZURE
        self.frame_text = tk.StringVar(value="ESCANEA AQUÍ")

        self.module_shape_label = tk.StringVar(value=theme.MODULE_SHAPE_REVERSE[initial["mshape"]])
        self.finder_frame_label = tk.StringVar(value=theme.FINDER_FRAME_REVERSE[initial["ffshape"]])
        self.finder_center_label = tk.StringVar(value=theme.FINDER_CENTER_REVERSE[initial["fcshape"]])
        self.error_correction_label = tk.StringVar(value="H · 30%")
        self.logo_ratio = tk.DoubleVar(value=0.22)
        self.export_format = tk.StringVar(value="PNG")

        self.logo_background_pad = tk.BooleanVar(value=True)
        self.module_scale = tk.DoubleVar(value=1.0)
        self.card_corner_radius = tk.DoubleVar(value=0.0)
        self.target_resolution = tk.StringVar(value="1200px")
        self.canvas_padding_px = tk.IntVar(value=40)

        self.use_top_heading = tk.BooleanVar(value=False)
        self.top_heading_text = tk.StringVar(value="Escanea aquí")
        self.top_heading_color = theme.OBSIDIAN
        self.top_heading_size = tk.IntVar(value=24)

        self.use_bottom_caption = tk.BooleanVar(value=False)
        self.bottom_caption_text = tk.StringVar(value="NightRaven · QR Studio")
        self.bottom_caption_color = theme.AZURE
        self.bottom_caption_size = tk.IntVar(value=20)
        self.qr_font_label = tk.StringVar(value="Inter / Sans-Serif")

        self.logo_path = None
        self.current_qr_img = None
        self.form_entries = {}
        self.form_sec = None
        self.wifi_hidden_var = tk.BooleanVar(value=False)
        self._wifi_pw_visible = False

        self._render_after_id = None
        self._toast_after_id = None
        self._brand_mark_image = None
        self._quick_brand_mark_image = None
        self._app_icon_photo = None
        self._qr_ctk_image = None
        self._nightraven_logo_active = False
        self._bulk_thread = None
        self._bulk_cancel_event = None
        self._bulk_queue = None
        self._bulk_poll_after_id = None
        self._bulk_running = False
        self.history_window = None
        self.brand_window = None
        self.custom_preset_btns = {}
        self._last_invalid_fields: set[str] = set()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._setup_layout()
        self._build_topbar()
        self._build_sidebar()
        self._build_preview_panel()
        self._bind_shortcuts()

        self._switch_payload_tab("URL")
        self._switch_studio_tab("Estilo")
        self._restore_saved_settings()
        self._rebuild_custom_presets_ui()
        self._refresh_contextual_states()
        self._render_qr_preview()

    # -----------------------------------------------------------------
    # INICIALIZACIÓN DE ICONOS Y ESTRUCTURA
    # -----------------------------------------------------------------
    def _load_app_icon(self):
        try:
            ico_path = get_asset_path("media/favicon.ico")
            if sys.platform == "win32" and os.path.exists(ico_path):
                self.iconbitmap(ico_path)
            app_icon_path = get_asset_path("media/app-icon.png")
            if not os.path.exists(app_icon_path):
                app_icon_path = get_asset_path("media/brand/renders/nightraven-mark-dark.png")
            if os.path.exists(app_icon_path):
                pil_ico = Image.open(app_icon_path).convert("RGBA")
                self._app_icon_photo = ImageTk.PhotoImage(pil_ico)
                self.wm_iconphoto(True, self._app_icon_photo)
        except Exception:
            pass

    def _accent_color(self) -> str:
        return self.brand_cfg.get("accent_color", theme.AZURE)

    def _accent_hover(self) -> str:
        return self.brand_cfg.get("accent_hover", theme.AZURE_HOVER)

    def _load_brand_mark_ctk(self, size: tuple[int, int] = (36, 36)) -> customtkinter.CTkImage | None:
        if self.brand_cfg.get("has_custom_logo") and self.brand_cfg.get("custom_logo_path"):
            custom_path = self.brand_cfg["custom_logo_path"]
            try:
                custom_im = Image.open(custom_path).convert("RGBA")
                img = customtkinter.CTkImage(light_image=custom_im, dark_image=custom_im, size=size)
                if size == (36, 36):
                    self._brand_mark_image = img
                else:
                    self._quick_brand_mark_image = img
                return img
            except Exception:
                return None

        dark_path = get_asset_path(self.brand_cfg.get("logo_dark_path", "media/brand/renders/nightraven-mark-dark.png"))
        light_path = get_asset_path(self.brand_cfg.get("logo_light_path", "media/brand/renders/nightraven-mark-light.png"))
        if not (os.path.exists(dark_path) and os.path.exists(light_path)):
            return None
        try:
            dark_im = Image.open(dark_path).convert("RGBA")
            light_im = Image.open(light_path).convert("RGBA")
            img = customtkinter.CTkImage(
                light_image=light_im,
                dark_image=dark_im,
                size=size,
            )
            if size == (36, 36):
                self._brand_mark_image = img
            else:
                self._quick_brand_mark_image = img
            return img
        except Exception:
            return None

    def _setup_layout(self):
        self.grid_columnconfigure(0, weight=6, minsize=540)
        self.grid_columnconfigure(1, weight=4, minsize=380)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

    def _bind_shortcuts(self):
        mod = "Command" if sys.platform == "darwin" else "Control"
        self.bind_all(f"<{mod}-s>", lambda _e: self._save_qr_action())
        self.bind_all(f"<{mod}-Shift-C>", lambda _e: self._copy_to_clipboard_action())
        self.bind_all(f"<{mod}-Shift-c>", lambda _e: self._copy_to_clipboard_action())

    # -----------------------------------------------------------------
    # TOPBAR DE MARCA Y CONMUTADOR CLARO / OSCURO
    # -----------------------------------------------------------------
    def _build_topbar(self):
        topbar = customtkinter.CTkFrame(
            self,
            fg_color=theme.BG_PANEL,
            corner_radius=theme.RADIUS_PANEL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        topbar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(14, 8))
        topbar.grid_columnconfigure(1, weight=1)

        # Contenedor del mark con área libre >= 10%
        mark_ctk = self._load_brand_mark_ctk(size=(36, 36))
        mark_box = customtkinter.CTkFrame(topbar, fg_color="transparent")
        mark_box.grid(row=0, column=0, padx=(14, 10), pady=8)

        self.topbar_mark_lbl = customtkinter.CTkLabel(mark_box, text="", image=mark_ctk)
        self.topbar_mark_lbl.pack(padx=4, pady=4)

        brand_text = customtkinter.CTkFrame(topbar, fg_color="transparent")
        brand_text.grid(row=0, column=1, sticky="w", pady=8)

        self.topbar_title_lbl = customtkinter.CTkLabel(
            brand_text,
            text=self.brand_cfg["window_title"],
            font=self.fonts.font("title"),
            text_color=theme.TEXT_PRIMARY,
        )
        self.topbar_title_lbl.pack(anchor="w")

        self.topbar_sub_lbl = customtkinter.CTkLabel(
            brand_text,
            text=self.brand_cfg["topbar_tagline"],
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_SECONDARY,
        )
        self.topbar_sub_lbl.pack(anchor="w")

        actions_box = customtkinter.CTkFrame(topbar, fg_color="transparent")
        actions_box.grid(row=0, column=2, padx=(8, 14), pady=8)

        self.brand_btn = customtkinter.CTkButton(
            actions_box,
            text="Marca",
            image=self.icons.get("brand", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._open_brand_window,
        )
        self.brand_btn.pack(side="left", padx=(0, 8))

        self.history_btn = customtkinter.CTkButton(
            actions_box,
            text="Historial",
            image=self.icons.get("history", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._open_history_window,
        )
        self.history_btn.pack(side="left", padx=(0, 8))

        self.reset_design_btn = customtkinter.CTkButton(
            actions_box,
            text="Restablecer diseño",
            image=self.icons.get("reset", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._reset_design_action,
        )
        self.reset_design_btn.pack(side="left", padx=(0, 8))

        self.theme_toggle_btn = customtkinter.CTkButton(
            actions_box,
            text="Tema claro",
            image=self.icons.get("sun", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._toggle_appearance_mode,
        )
        self.theme_toggle_btn.pack(side="left")

    def _set_appearance_mode(self, mode: str, notify: bool = True, persist: bool = True):
        if mode == "Light":
            self.appearance_mode = "Light"
            customtkinter.set_appearance_mode("Light")
            self.theme_toggle_btn.configure(
                text="Tema oscuro",
                image=self.icons.get("moon", "surface", 15),
            )
            if notify:
                self._show_toast("Tema claro activado", level="info")
        else:
            self.appearance_mode = "Dark"
            customtkinter.set_appearance_mode("Dark")
            self.theme_toggle_btn.configure(
                text="Tema claro",
                image=self.icons.get("sun", "surface", 15),
            )
            if notify:
                self._show_toast("Tema oscuro Obsidian activado", level="info")
        if persist:
            self._save_current_settings()

    def _toggle_appearance_mode(self):
        target = "Light" if self.appearance_mode == "Dark" else "Dark"
        self._set_appearance_mode(target, notify=True, persist=True)

    # -----------------------------------------------------------------
    # PANEL IZQUIERDO: 01 CONTENIDO + 02 ESTUDIO DE DISEÑO
    # -----------------------------------------------------------------
    def _build_sidebar(self):
        self.sidebar_scroll = customtkinter.CTkScrollableFrame(
            self,
            corner_radius=theme.RADIUS_PANEL,
            fg_color=theme.BG_PANEL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.sidebar_scroll.grid(row=1, column=0, sticky="nsew", padx=(16, 8), pady=(0, 14))

        # --- SECCIÓN 01: CONTENIDO ---
        sec1_hdr = customtkinter.CTkFrame(self.sidebar_scroll, fg_color="transparent")
        sec1_hdr.pack(fill="x", padx=12, pady=(12, 8))

        sec1_badge = customtkinter.CTkLabel(
            sec1_hdr,
            text="01",
            font=self.fonts.font("mono_bold"),
            text_color=theme.TEXT_ACCENT,
        )
        sec1_badge.pack(side="left", padx=(0, 6))

        sec1_title = customtkinter.CTkLabel(
            sec1_hdr,
            text="TIPO DE CONTENIDO",
            font=self.fonts.font("section"),
            text_color=theme.TEXT_PRIMARY,
        )
        sec1_title.pack(side="left")

        sample_btn = customtkinter.CTkButton(
            sec1_hdr,
            text="Cargar ejemplo",
            image=self.icons.get("spark", "surface", 14),
            compound="left",
            font=self.fonts.font("label"),
            height=28,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._load_sample_for_current_tab,
        )
        sample_btn.pack(side="right")

        # Cuadrícula 4x3 de tipos de contenido
        self.payload_buttons_frame = customtkinter.CTkFrame(
            self.sidebar_scroll,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.payload_buttons_frame.pack(fill="x", padx=12, pady=(0, 10))

        self.payload_btn_dict = {}
        self.payload_icon_map = {}
        for idx, (display_name, p_type, icon_name) in enumerate(PAYLOAD_CATALOG):
            r, c = idx // 4, idx % 4
            self.payload_icon_map[p_type] = icon_name
            btn = customtkinter.CTkButton(
                self.payload_buttons_frame,
                text=display_name,
                image=self.icons.get(icon_name, "surface", 15),
                compound="left",
                anchor="w",
                font=self.fonts.font("label"),
                height=theme.CONTROL_HEIGHT,
                corner_radius=theme.RADIUS_CONTROL,
                fg_color=theme.BG_CONTROL,
                hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=lambda pt=p_type: self._switch_payload_tab(pt),
            )
            btn.grid(row=r, column=c, padx=5, pady=5, sticky="ew")
            self.payload_buttons_frame.grid_columnconfigure(c, weight=1)
            self.payload_btn_dict[p_type] = btn

        # Formulario dinámico
        self.payload_form_frame = customtkinter.CTkFrame(
            self.sidebar_scroll,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.payload_form_frame.pack(fill="x", padx=12, pady=(0, 8))

        # Banner de validación preventiva inline (oculto salvo error de campo)
        self.form_validation_banner = customtkinter.CTkFrame(
            self.sidebar_scroll,
            fg_color=theme.STATUS_ERR_BG,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.STATUS_ERR_BORDER,
        )
        val_inner = customtkinter.CTkFrame(self.form_validation_banner, fg_color="transparent")
        val_inner.pack(fill="x", padx=10, pady=7)
        customtkinter.CTkLabel(
            val_inner,
            text="",
            image=self.icons.get("error", "accent", 15),
        ).pack(side="left", padx=(0, 8))
        self.form_validation_lbl = customtkinter.CTkLabel(
            val_inner,
            text="",
            font=self.fonts.font("label"),
            text_color=theme.STATUS_ERR_TEXT,
            anchor="w",
            justify="left",
            wraplength=460,
        )
        self.form_validation_lbl.pack(side="left", fill="x", expand=True)

        # --- SECCIÓN 02: ESTUDIO DE DISEÑO ---
        sec2_hdr = customtkinter.CTkFrame(self.sidebar_scroll, fg_color="transparent")
        sec2_hdr.pack(fill="x", padx=12, pady=(4, 8))

        sec2_badge = customtkinter.CTkLabel(
            sec2_hdr,
            text="02",
            font=self.fonts.font("mono_bold"),
            text_color=theme.TEXT_ACCENT,
        )
        sec2_badge.pack(side="left", padx=(0, 6))

        sec2_title = customtkinter.CTkLabel(
            sec2_hdr,
            text="ESTUDIO DE DISEÑO",
            font=self.fonts.font("section"),
            text_color=theme.TEXT_PRIMARY,
        )
        sec2_title.pack(side="left")

        studio_container = customtkinter.CTkFrame(
            self.sidebar_scroll,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        studio_container.pack(fill="x", padx=12, pady=(0, 14))

        # Barra segmentada accesible (4 pestañas)
        seg_bar = customtkinter.CTkFrame(
            studio_container,
            fg_color=theme.BG_INPUT,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        seg_bar.pack(fill="x", padx=12, pady=(12, 10))

        self.studio_tab_btns = {}
        self.studio_tab_frames = {}
        tab_names = ["Estilo", "Colores", "Logo", "Texto y Salida"]
        for col, t_name in enumerate(tab_names):
            seg_bar.grid_columnconfigure(col, weight=1)
            btn = customtkinter.CTkButton(
                seg_bar,
                text=t_name,
                font=self.fonts.font("label"),
                height=32,
                corner_radius=theme.RADIUS_CONTROL - 1,
                fg_color="transparent",
                hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=lambda n=t_name: self._switch_studio_tab(n),
            )
            btn.grid(row=0, column=col, padx=3, pady=3, sticky="ew")
            self.studio_tab_btns[t_name] = btn

            pane = customtkinter.CTkFrame(studio_container, fg_color="transparent")
            self.studio_tab_frames[t_name] = pane

        self._build_tab_style(self.studio_tab_frames["Estilo"])
        self._build_tab_colors(self.studio_tab_frames["Colores"])
        self._build_tab_logo(self.studio_tab_frames["Logo"])
        self._build_tab_text_output(self.studio_tab_frames["Texto y Salida"])

    def _switch_studio_tab(self, tab_name: str):
        self.active_studio_tab = tab_name
        for name, btn in self.studio_tab_btns.items():
            if name == tab_name:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=theme.BG_CONTROL_HOVER,
                    text_color=theme.TEXT_PRIMARY,
                )
        for name, frame in self.studio_tab_frames.items():
            if name == tab_name:
                frame.pack(fill="x", padx=12, pady=(0, 12))
            else:
                frame.pack_forget()

    def _build_tab_style(self, parent):
        presets_lbl = customtkinter.CTkLabel(
            parent,
            text="Presets rápidos",
            font=self.fonts.font("body_bold"),
            text_color=theme.TEXT_PRIMARY,
        )
        presets_lbl.pack(anchor="w", pady=(2, 6))

        presets_grid = customtkinter.CTkFrame(parent, fg_color="transparent")
        presets_grid.pack(fill="x", pady=(0, 12))

        self.preset_btns = {}
        for idx, p_name in enumerate(theme.PRESET_THEMES.keys()):
            r, c = idx // 4, idx % 4
            presets_grid.grid_columnconfigure(c, weight=1)
            btn = customtkinter.CTkButton(
                presets_grid,
                text=p_name,
                font=self.fonts.font("label"),
                height=32,
                corner_radius=theme.RADIUS_CONTROL,
                fg_color=theme.BG_CONTROL,
                hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=lambda n=p_name: self._apply_preset_theme(n),
            )
            btn.grid(row=r, column=c, padx=3, pady=3, sticky="ew")
            self.preset_btns[p_name] = btn
        self._refresh_preset_highlight()

        # Mis presets personalizados
        custom_hdr = customtkinter.CTkFrame(parent, fg_color="transparent")
        custom_hdr.pack(fill="x", pady=(0, 6))
        customtkinter.CTkLabel(
            custom_hdr,
            text="Mis presets",
            font=self.fonts.font("body_bold"),
            text_color=theme.TEXT_PRIMARY,
        ).pack(side="left")

        save_preset_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        save_preset_row.pack(fill="x", pady=(0, 8))
        save_preset_row.grid_columnconfigure(0, weight=1)

        self.custom_preset_entry = customtkinter.CTkEntry(
            save_preset_row,
            placeholder_text="Nombre del preset...",
            height=32,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        self.custom_preset_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.save_custom_preset_btn = customtkinter.CTkButton(
            save_preset_row,
            text="Guardar",
            image=self.icons.get("bookmark", "surface", 14),
            compound="left",
            font=self.fonts.font("label"),
            width=102,
            height=32,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._save_custom_preset_action,
        )
        self.save_custom_preset_btn.grid(row=0, column=1)

        self.custom_presets_frame = customtkinter.CTkFrame(parent, fg_color="transparent")
        self.custom_presets_frame.pack(fill="x", pady=(0, 12))

        # Forma de módulos
        mshape_lbl = customtkinter.CTkLabel(
            parent,
            text="Forma de módulos",
            font=self.fonts.font("body_bold"),
            text_color=theme.TEXT_PRIMARY,
        )
        mshape_lbl.pack(anchor="w", pady=(0, 4))

        mshape_menu = customtkinter.CTkOptionMenu(
            parent,
            values=list(theme.MODULE_SHAPE_MAP.keys()),
            variable=self.module_shape_label,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._on_manual_style_changed(),
        )
        mshape_menu.pack(fill="x", pady=(0, 10))

        # Ojos de búsqueda
        finders_grid = customtkinter.CTkFrame(parent, fg_color="transparent")
        finders_grid.pack(fill="x", pady=(0, 12))
        finders_grid.grid_columnconfigure((0, 1), weight=1)

        ff_lbl = customtkinter.CTkLabel(
            finders_grid,
            text="Marco de ojos",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        )
        ff_lbl.grid(row=0, column=0, sticky="w", padx=(0, 4), pady=(0, 4))
        ff_menu = customtkinter.CTkOptionMenu(
            finders_grid,
            values=list(theme.FINDER_FRAME_MAP.keys()),
            variable=self.finder_frame_label,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._on_manual_style_changed(),
        )
        ff_menu.grid(row=1, column=0, sticky="ew", padx=(0, 4))

        fc_lbl = customtkinter.CTkLabel(
            finders_grid,
            text="Centro de ojos",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        )
        fc_lbl.grid(row=0, column=1, sticky="w", padx=(4, 0), pady=(0, 4))
        fc_menu = customtkinter.CTkOptionMenu(
            finders_grid,
            values=list(theme.FINDER_CENTER_MAP.keys()),
            variable=self.finder_center_label,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._on_manual_style_changed(),
        )
        fc_menu.grid(row=1, column=1, sticky="ew", padx=(4, 0))

        # Sliders con lectura en vivo
        sliders_grid = customtkinter.CTkFrame(parent, fg_color="transparent")
        sliders_grid.pack(fill="x")
        sliders_grid.grid_columnconfigure((0, 1), weight=1)

        mod_hdr = customtkinter.CTkFrame(sliders_grid, fg_color="transparent")
        mod_hdr.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        customtkinter.CTkLabel(
            mod_hdr, text="Escala de módulo", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).pack(side="left")
        self.mod_scale_val_lbl = customtkinter.CTkLabel(
            mod_hdr, text="1.00×", font=self.fonts.font("mono_bold"), text_color=theme.TEXT_ACCENT
        )
        self.mod_scale_val_lbl.pack(side="right")

        mod_slider = customtkinter.CTkSlider(
            sliders_grid,
            from_=0.5,
            to=1.0,
            number_of_steps=20,
            variable=self.module_scale,
            progress_color=theme.AZURE,
            button_color=theme.AZURE,
            button_hover_color=theme.AZURE_HOVER,
            command=self._on_module_scale_moved,
        )
        mod_slider.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(4, 0))

        rad_hdr = customtkinter.CTkFrame(sliders_grid, fg_color="transparent")
        rad_hdr.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        customtkinter.CTkLabel(
            rad_hdr, text="Radio de tarjeta", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).pack(side="left")
        self.card_radius_val_lbl = customtkinter.CTkLabel(
            rad_hdr, text="0%", font=self.fonts.font("mono_bold"), text_color=theme.TEXT_ACCENT
        )
        self.card_radius_val_lbl.pack(side="right")

        rad_slider = customtkinter.CTkSlider(
            sliders_grid,
            from_=0.0,
            to=20.0,
            number_of_steps=20,
            variable=self.card_corner_radius,
            progress_color=theme.AZURE,
            button_color=theme.AZURE,
            button_hover_color=theme.AZURE_HOVER,
            command=self._on_card_radius_moved,
        )
        rad_slider.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(4, 0))

    def _build_tab_colors(self, parent):
        info_lbl = customtkinter.CTkLabel(
            parent,
            text="Selecciona cada color y valida que la relación WCAG frente al fondo sea ≥ 4.5:1.",
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_SECONDARY,
            wraplength=520,
            justify="left",
        )
        info_lbl.pack(anchor="w", pady=(2, 10))

        color_grid = customtkinter.CTkFrame(parent, fg_color="transparent")
        color_grid.pack(fill="x", pady=(0, 10))
        color_grid.grid_columnconfigure((0, 1), weight=1)

        self.color_btns = {}
        color_specs = [
            ("module", "Módulos", self.module_color, 0, 0),
            ("back", "Fondo", self.back_color, 0, 1),
            ("fframe", "Marco de ojos", self.finder_frame_color, 1, 0),
            ("fcenter", "Centro de ojos", self.finder_center_color, 1, 1),
        ]
        for target, title_txt, hex_val, r, c in color_specs:
            btn = customtkinter.CTkButton(
                color_grid,
                text=f"{title_txt}  {hex_val.upper()}",
                font=self.fonts.font("mono_bold"),
                height=42,
                corner_radius=theme.RADIUS_CONTROL,
                border_width=1,
                border_color=theme.BORDER_STRONG,
                fg_color=hex_val,
                hover_color=hex_val,
                text_color=theme.readable_text_on(hex_val),
                command=lambda t=target: self._choose_color(t),
            )
            btn.grid(row=r, column=c, padx=4, pady=4, sticky="ew")
            self.color_btns[target] = (title_txt, btn)

        grad_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        grad_row.pack(fill="x", pady=(2, 8))
        grad_row.grid_columnconfigure((0, 1), weight=1)

        customtkinter.CTkLabel(
            grad_row,
            text="Modo de color de módulos",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=4, pady=(0, 4))

        customtkinter.CTkOptionMenu(
            grad_row,
            values=list(theme.GRADIENT_TYPE_MAP.keys()),
            variable=self.gradient_type_label,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._on_gradient_changed(),
        ).grid(row=1, column=0, padx=4, sticky="ew")

        self.btn_color_module_end = customtkinter.CTkButton(
            grad_row,
            text=f"Color final  {self.module_color_end.upper()}",
            font=self.fonts.font("mono_bold"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self.module_color_end,
            hover_color=self.module_color_end,
            text_color=theme.readable_text_on(self.module_color_end),
            command=lambda: self._choose_color("module_end"),
        )
        self.btn_color_module_end.grid(row=1, column=1, padx=4, sticky="ew")

        actions_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        actions_row.pack(fill="x", pady=(4, 0))
        actions_row.grid_columnconfigure((0, 1), weight=1)

        swap_btn = customtkinter.CTkButton(
            actions_row,
            text="Intercambiar módulos / fondo",
            image=self.icons.get("swap", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._swap_module_back_colors,
        )
        swap_btn.grid(row=0, column=0, padx=(0, 4), sticky="ew")

        self.apply_brand_palette_btn = customtkinter.CTkButton(
            actions_row,
            text=f"Aplicar paleta {self.brand_cfg['brand_name']}",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._apply_active_brand_palette,
        )
        self.apply_brand_palette_btn.grid(row=0, column=1, padx=(4, 0), sticky="ew")

    def _build_tab_logo(self, parent):
        top_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        top_row.pack(fill="x", pady=(2, 8))

        upload_btn = customtkinter.CTkButton(
            top_row,
            text="Subir imagen",
            image=self.icons.get("upload", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._upload_custom_logo,
        )
        upload_btn.pack(side="left", padx=(0, 6))

        paste_btn = customtkinter.CTkButton(
            top_row,
            text="Pegar logo",
            image=self.icons.get("copy", "surface", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._paste_logo_from_clipboard,
        )
        paste_btn.pack(side="left", padx=(0, 6))

        self.remove_logo_btn = customtkinter.CTkButton(
            top_row,
            text="Quitar logo",
            image=self.icons.get("trash", "accent", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.CRIMSON,
            hover_color=theme.CRIMSON_HOVER,
            text_color=theme.TEXT_ON_ACCENT,
            command=self._remove_logo,
        )
        self.remove_logo_btn.pack(side="left")

        self.logo_status_lbl = customtkinter.CTkLabel(
            top_row,
            text="Sin logo seleccionado",
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_MUTED,
        )
        self.logo_status_lbl.pack(side="right")

        # Marcas rápidas integradas
        brands_lbl = customtkinter.CTkLabel(
            parent,
            text="Iconos rápidos",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        )
        brands_lbl.pack(anchor="w", pady=(4, 4))

        brands_frame = customtkinter.CTkFrame(parent, fg_color="transparent")
        brands_frame.pack(fill="x", pady=(0, 10))

        self.brand_logo_entries = []
        self.quick_brand_logo_btn = None
        # Botón rápido del mark de marca activa (NightRaven o logo personalizado)
        quick_ctk = self._load_brand_mark_ctk(size=(22, 22))
        nr_dark = get_asset_path(self.brand_cfg.get("logo_dark_path", "media/brand/renders/nightraven-mark-dark.png"))
        nr_light = get_asset_path(self.brand_cfg.get("logo_light_path", "media/brand/renders/nightraven-mark-light.png"))
        if quick_ctk is not None:
            self.quick_brand_logo_btn = customtkinter.CTkButton(
                brands_frame,
                image=quick_ctk,
                text="",
                width=40,
                height=38,
                corner_radius=theme.RADIUS_CONTROL,
                border_width=1,
                border_color=theme.BORDER_SUBTLE,
                fg_color=theme.BG_INPUT,
                hover_color=theme.BG_CONTROL_HOVER,
                command=self._set_nightraven_brand_logo,
            )
            self.quick_brand_logo_btn.pack(side="left", padx=3)
            init_paths = (
                {self.brand_cfg["custom_logo_path"]}
                if self.brand_cfg.get("has_custom_logo")
                else {nr_light, nr_dark}
            )
            self.brand_logo_entries.append((self.quick_brand_logo_btn, init_paths))

        brand_list = ["whatsapp", "instagram", "facebook", "wifi", "mail", "phone", "link"]
        for b_name in brand_list:
            b_path = get_asset_path(f"media/brands/{b_name}.png")
            if os.path.exists(b_path):
                try:
                    pil_b = Image.open(b_path).convert("RGBA")
                    ctk_b = customtkinter.CTkImage(light_image=pil_b, dark_image=pil_b, size=(22, 22))
                    b_btn = customtkinter.CTkButton(
                        brands_frame,
                        image=ctk_b,
                        text="",
                        width=40,
                        height=38,
                        corner_radius=theme.RADIUS_CONTROL,
                        border_width=1,
                        border_color=theme.BORDER_SUBTLE,
                        fg_color=theme.BG_INPUT,
                        hover_color=theme.BG_CONTROL_HOVER,
                        command=lambda p=b_path, k=b_name: self._set_brand_logo(p, k),
                    )
                    b_btn.pack(side="left", padx=3)
                    self.brand_logo_entries.append((b_btn, {b_path}))
                except Exception:
                    pass

        # Fondo protector y color
        pad_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        pad_row.pack(fill="x", pady=(2, 8))

        self.logo_pad_switch = customtkinter.CTkSwitch(
            pad_row,
            text="Fondo protector del logo",
            variable=self.logo_background_pad,
            font=self.fonts.font("body_bold"),
            text_color=theme.TEXT_PRIMARY,
            progress_color=theme.AZURE,
            command=self._on_logo_pad_toggled,
        )
        self.logo_pad_switch.pack(side="left")

        self.btn_color_logo_bg = customtkinter.CTkButton(
            pad_row,
            text=f"Fondo {self.logo_background_color.upper()}",
            font=self.fonts.font("mono_bold"),
            width=140,
            height=32,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self.logo_background_color,
            hover_color=self.logo_background_color,
            text_color=theme.readable_text_on(self.logo_background_color),
            command=lambda: self._choose_color("logobg"),
        )
        self.btn_color_logo_bg.pack(side="right")

        pad_shape_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        pad_shape_row.pack(fill="x", pady=(0, 8))
        pad_shape_row.grid_columnconfigure(1, weight=1)
        customtkinter.CTkLabel(
            pad_shape_row,
            text="Forma del fondo",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        ).grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.logo_pad_shape_menu = customtkinter.CTkOptionMenu(
            pad_shape_row,
            values=list(theme.LOGO_PAD_SHAPE_MAP.keys()),
            variable=self.logo_pad_shape_label,
            height=32,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._render_qr_preview(),
        )
        self.logo_pad_shape_menu.grid(row=0, column=1, sticky="ew")

        # Proporción de logo
        ratio_hdr = customtkinter.CTkFrame(parent, fg_color="transparent")
        ratio_hdr.pack(fill="x")
        customtkinter.CTkLabel(
            ratio_hdr,
            text="Proporción del logo central",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        ).pack(side="left")
        self.logo_ratio_val_lbl = customtkinter.CTkLabel(
            ratio_hdr, text="22%", font=self.fonts.font("mono_bold"), text_color=theme.TEXT_ACCENT
        )
        self.logo_ratio_val_lbl.pack(side="right")

        self.logo_ratio_slider = customtkinter.CTkSlider(
            parent,
            from_=0.05,
            to=0.35,
            number_of_steps=30,
            variable=self.logo_ratio,
            progress_color=theme.AZURE,
            button_color=theme.AZURE,
            button_hover_color=theme.AZURE_HOVER,
            command=self._on_logo_ratio_moved,
        )
        self.logo_ratio_slider.pack(fill="x", pady=(4, 2))

    def _build_tab_text_output(self, parent):
        # Encabezado superior
        head_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        head_row.pack(fill="x", pady=(2, 4))

        head_switch = customtkinter.CTkSwitch(
            head_row,
            text="Encabezado superior",
            variable=self.use_top_heading,
            font=self.fonts.font("body_bold"),
            text_color=theme.TEXT_PRIMARY,
            progress_color=theme.AZURE,
            command=self._on_text_toggle_changed,
        )
        head_switch.pack(side="left")

        self.head_size_lbl = customtkinter.CTkLabel(
            head_row, text="24 pt", font=self.fonts.font("mono_bold"), text_color=theme.TEXT_ACCENT
        )
        self.head_size_lbl.pack(side="right", padx=(8, 0))

        self.btn_color_head = customtkinter.CTkButton(
            head_row,
            text=self.top_heading_color.upper(),
            font=self.fonts.font("mono_bold"),
            width=98,
            height=28,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self.top_heading_color,
            hover_color=self.top_heading_color,
            text_color=theme.readable_text_on(self.top_heading_color),
            command=lambda: self._choose_color("head"),
        )
        self.btn_color_head.pack(side="right")

        head_ctrl = customtkinter.CTkFrame(parent, fg_color="transparent")
        head_ctrl.pack(fill="x", pady=(0, 10))
        head_ctrl.grid_columnconfigure(0, weight=3)
        head_ctrl.grid_columnconfigure(1, weight=2)

        self.head_entry = customtkinter.CTkEntry(
            head_ctrl,
            textvariable=self.top_heading_text,
            placeholder_text="Texto superior...",
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        self.head_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.head_entry.bind("<KeyRelease>", lambda _e: self._schedule_render_preview())

        self.head_sz_slider = customtkinter.CTkSlider(
            head_ctrl,
            from_=12,
            to=48,
            number_of_steps=36,
            variable=self.top_heading_size,
            progress_color=theme.AZURE,
            button_color=theme.AZURE,
            button_hover_color=theme.AZURE_HOVER,
            command=self._on_head_size_moved,
        )
        self.head_sz_slider.grid(row=0, column=1, sticky="ew")

        # Leyenda inferior
        cap_row = customtkinter.CTkFrame(parent, fg_color="transparent")
        cap_row.pack(fill="x", pady=(2, 4))

        cap_switch = customtkinter.CTkSwitch(
            cap_row,
            text="Leyenda inferior",
            variable=self.use_bottom_caption,
            font=self.fonts.font("body_bold"),
            text_color=theme.TEXT_PRIMARY,
            progress_color=theme.AZURE,
            command=self._on_text_toggle_changed,
        )
        cap_switch.pack(side="left")

        self.cap_size_lbl = customtkinter.CTkLabel(
            cap_row, text="20 pt", font=self.fonts.font("mono_bold"), text_color=theme.TEXT_ACCENT
        )
        self.cap_size_lbl.pack(side="right", padx=(8, 0))

        self.btn_color_cap = customtkinter.CTkButton(
            cap_row,
            text=self.bottom_caption_color.upper(),
            font=self.fonts.font("mono_bold"),
            width=98,
            height=28,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self.bottom_caption_color,
            hover_color=self.bottom_caption_color,
            text_color=theme.readable_text_on(self.bottom_caption_color),
            command=lambda: self._choose_color("cap"),
        )
        self.btn_color_cap.pack(side="right")

        cap_ctrl = customtkinter.CTkFrame(parent, fg_color="transparent")
        cap_ctrl.pack(fill="x", pady=(0, 10))
        cap_ctrl.grid_columnconfigure(0, weight=3)
        cap_ctrl.grid_columnconfigure(1, weight=2)

        self.cap_entry = customtkinter.CTkEntry(
            cap_ctrl,
            textvariable=self.bottom_caption_text,
            placeholder_text="Texto inferior...",
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        self.cap_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.cap_entry.bind("<KeyRelease>", lambda _e: self._schedule_render_preview())

        self.cap_sz_slider = customtkinter.CTkSlider(
            cap_ctrl,
            from_=12,
            to=48,
            number_of_steps=36,
            variable=self.bottom_caption_size,
            progress_color=theme.AZURE,
            button_color=theme.AZURE,
            button_hover_color=theme.AZURE_HOVER,
            command=self._on_cap_size_moved,
        )
        self.cap_sz_slider.grid(row=0, column=1, sticky="ew")

        # Marco decorativo ("Scan Me")
        frame_hdr = customtkinter.CTkFrame(parent, fg_color="transparent")
        frame_hdr.pack(fill="x", pady=(2, 4))
        customtkinter.CTkLabel(
            frame_hdr, text="Marco decorativo", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).pack(side="left")
        self.btn_color_frame = customtkinter.CTkButton(
            frame_hdr,
            text=f"Marco {self.frame_color.upper()}",
            font=self.fonts.font("mono_bold"),
            width=126,
            height=28,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self.frame_color,
            hover_color=self.frame_color,
            text_color=theme.readable_text_on(self.frame_color),
            command=lambda: self._choose_color("frame"),
        )
        self.btn_color_frame.pack(side="right")

        frame_ctrl = customtkinter.CTkFrame(parent, fg_color="transparent")
        frame_ctrl.pack(fill="x", pady=(0, 10))
        frame_ctrl.grid_columnconfigure((0, 1), weight=1)

        customtkinter.CTkOptionMenu(
            frame_ctrl,
            values=list(theme.FRAME_STYLE_MAP.keys()),
            variable=self.frame_style_label,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._on_frame_style_changed(),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.frame_text_entry = customtkinter.CTkEntry(
            frame_ctrl,
            textvariable=self.frame_text,
            placeholder_text="ESCANEA AQUÍ",
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        self.frame_text_entry.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.frame_text_entry.bind("<KeyRelease>", lambda _e: self._schedule_render_preview())

        # Tipografía y resolución
        cfg_grid = customtkinter.CTkFrame(parent, fg_color="transparent")
        cfg_grid.pack(fill="x", pady=(2, 10))
        cfg_grid.grid_columnconfigure((0, 1), weight=1)

        customtkinter.CTkLabel(
            cfg_grid, text="Tipografía del QR", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=(0, 4))
        customtkinter.CTkOptionMenu(
            cfg_grid,
            values=list(theme.QR_FONT_MAP.keys()),
            variable=self.qr_font_label,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._render_qr_preview(),
        ).grid(row=1, column=0, sticky="ew", padx=(0, 6))

        customtkinter.CTkLabel(
            cfg_grid, text="Resolución de salida", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).grid(row=0, column=1, sticky="w", padx=(6, 0), pady=(0, 4))
        customtkinter.CTkOptionMenu(
            cfg_grid,
            values=["300px", "600px", "1200px", "2400px"],
            variable=self.target_resolution,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("mono"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._update_telemetry_pill(),
        ).grid(row=1, column=1, sticky="ew", padx=(6, 0))

        # Margen exterior
        pad_hdr = customtkinter.CTkFrame(parent, fg_color="transparent")
        pad_hdr.pack(fill="x")
        customtkinter.CTkLabel(
            pad_hdr, text="Margen exterior", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).pack(side="left")
        self.pad_val_lbl = customtkinter.CTkLabel(
            pad_hdr, text="40 px", font=self.fonts.font("mono_bold"), text_color=theme.TEXT_ACCENT
        )
        self.pad_val_lbl.pack(side="right")

        pad_slider = customtkinter.CTkSlider(
            parent,
            from_=0,
            to=80,
            number_of_steps=16,
            variable=self.canvas_padding_px,
            progress_color=theme.AZURE,
            button_color=theme.AZURE,
            button_hover_color=theme.AZURE_HOVER,
            command=self._on_padding_moved,
        )
        pad_slider.pack(fill="x", pady=(4, 10))

        # Corrección de errores (segmentado custom accesible)
        customtkinter.CTkLabel(
            parent,
            text="Corrección de errores",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        ).pack(anchor="w", pady=(0, 4))

        ec_bar = customtkinter.CTkFrame(
            parent,
            fg_color=theme.BG_INPUT,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        ec_bar.pack(fill="x")

        self.ec_btns = {}
        for col, ec_opt in enumerate(theme.ERROR_CORRECTION_OPTIONS):
            ec_bar.grid_columnconfigure(col, weight=1)
            btn = customtkinter.CTkButton(
                ec_bar,
                text=ec_opt,
                font=self.fonts.font("mono_bold"),
                height=32,
                corner_radius=theme.RADIUS_CONTROL - 1,
                fg_color="transparent",
                hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=lambda val=ec_opt: self._set_error_correction(val),
            )
            btn.grid(row=0, column=col, padx=3, pady=3, sticky="ew")
            self.ec_btns[ec_opt] = btn
        self._refresh_ec_buttons()

    # -----------------------------------------------------------------
    # PANEL DERECHO: VISTA PREVIA, TELEMETRÍA, TOAST Y EXPORTACIÓN
    # -----------------------------------------------------------------
    def _build_preview_panel(self):
        self.preview_panel = customtkinter.CTkFrame(
            self,
            corner_radius=theme.RADIUS_PANEL,
            fg_color=theme.BG_PANEL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.preview_panel.grid(row=1, column=1, sticky="nsew", padx=(8, 16), pady=(0, 14))

        # Cabecera de vista previa + píldora técnica
        prev_hdr = customtkinter.CTkFrame(self.preview_panel, fg_color="transparent")
        prev_hdr.pack(fill="x", padx=16, pady=(14, 8))

        customtkinter.CTkLabel(
            prev_hdr,
            text="VISTA PREVIA",
            font=self.fonts.font("section"),
            text_color=theme.TEXT_PRIMARY,
        ).pack(side="left")

        self.telemetry_pill = customtkinter.CTkLabel(
            prev_hdr,
            text="URL · 1200px · EC H",
            font=self.fonts.font("mono"),
            text_color=theme.TEXT_SECONDARY,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CONTROL,
            padx=10,
            pady=4,
        )
        self.telemetry_pill.pack(side="right")

        # Tarjeta de escenario del QR / estado vacío
        self.qr_card = customtkinter.CTkFrame(
            self.preview_panel,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.qr_card.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        self.qr_image_label = customtkinter.CTkLabel(self.qr_card, text="")

        # Estado vacío / validación amigable
        self.empty_state_frame = customtkinter.CTkFrame(self.qr_card, fg_color="transparent")
        customtkinter.CTkLabel(
            self.empty_state_frame,
            text="",
            image=self.icons.get("url", "muted", 32),
        ).pack(pady=(0, 8))
        self.empty_title_lbl = customtkinter.CTkLabel(
            self.empty_state_frame,
            text="Ingresa contenido para generar tu QR",
            font=self.fonts.font("subtitle"),
            text_color=theme.TEXT_PRIMARY,
        )
        self.empty_title_lbl.pack(pady=(0, 4))
        self.empty_desc_lbl = customtkinter.CTkLabel(
            self.empty_state_frame,
            text="Completa los campos del tipo seleccionado o carga un ejemplo rápido.",
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_SECONDARY,
            wraplength=280,
            justify="center",
        )
        self.empty_desc_lbl.pack(pady=(0, 12))
        self.empty_sample_btn = customtkinter.CTkButton(
            self.empty_state_frame,
            text="Cargar ejemplo",
            image=self.icons.get("spark", "accent", 15),
            compound="left",
            font=self.fonts.font("label"),
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.AZURE,
            hover_color=theme.AZURE_HOVER,
            text_color=theme.TEXT_ON_ACCENT,
            command=self._load_sample_for_current_tab,
        )
        self.empty_sample_btn.pack()

        # Indicador WCAG de 3 niveles (icono + texto + ratio)
        self.contrast_badge = customtkinter.CTkFrame(
            self.preview_panel,
            fg_color=theme.STATUS_OK_BG,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.STATUS_OK_BORDER,
            height=36,
        )
        self.contrast_badge.pack(fill="x", padx=16, pady=(0, 8))
        self.contrast_badge.pack_propagate(False)

        self.contrast_icon_lbl = customtkinter.CTkLabel(
            self.contrast_badge,
            text="",
            image=self.icons.get("check", "ok", 16),
        )
        self.contrast_icon_lbl.pack(side="left", padx=(10, 6))

        self.contrast_text_lbl = customtkinter.CTkLabel(
            self.contrast_badge,
            text="Contraste óptimo",
            font=self.fonts.font("label"),
            text_color=theme.STATUS_OK_TEXT,
        )
        self.contrast_text_lbl.pack(side="left")

        self.contrast_ratio_lbl = customtkinter.CTkLabel(
            self.contrast_badge,
            text="17.7:1",
            font=self.fonts.font("mono_bold"),
            text_color=theme.STATUS_OK_TEXT,
        )
        self.contrast_ratio_lbl.pack(side="right", padx=(6, 10))

        # Barra Toast inline no bloqueante (oculta hasta que haya evento)
        self.toast_frame = customtkinter.CTkFrame(
            self.preview_panel,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.toast_icon_lbl = customtkinter.CTkLabel(self.toast_frame, text="")
        self.toast_icon_lbl.pack(side="left", padx=(10, 6), pady=6)
        self.toast_msg_lbl = customtkinter.CTkLabel(
            self.toast_frame,
            text="",
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_PRIMARY,
            wraplength=290,
            justify="left",
        )
        self.toast_msg_lbl.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=6)

        # Barra de progreso de exportación masiva (oculta por defecto)
        self.bulk_progress_frame = customtkinter.CTkFrame(
            self.preview_panel,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        bulk_top = customtkinter.CTkFrame(self.bulk_progress_frame, fg_color="transparent")
        bulk_top.pack(fill="x", padx=10, pady=(8, 4))
        self.bulk_progress_lbl = customtkinter.CTkLabel(
            bulk_top,
            text="Exportando 0 / 0...",
            font=self.fonts.font("mono_bold"),
            text_color=theme.TEXT_PRIMARY,
        )
        self.bulk_progress_lbl.pack(side="left")
        self.bulk_cancel_btn = customtkinter.CTkButton(
            bulk_top,
            text="Cancelar",
            font=self.fonts.font("label"),
            width=84,
            height=26,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.CRIMSON,
            hover_color=theme.CRIMSON_HOVER,
            text_color=theme.TEXT_ON_ACCENT,
            command=self._cancel_bulk_export,
        )
        self.bulk_cancel_btn.pack(side="right")
        self.bulk_progress_bar = customtkinter.CTkProgressBar(
            self.bulk_progress_frame,
            height=8,
            corner_radius=4,
            progress_color=theme.AZURE,
            fg_color=theme.BG_CONTROL,
        )
        self.bulk_progress_bar.pack(fill="x", padx=10, pady=(0, 8))
        self.bulk_progress_bar.set(0)

        # Botones de acción y exportación
        self.actions_frame = customtkinter.CTkFrame(self.preview_panel, fg_color="transparent")
        self.actions_frame.pack(fill="x", padx=16, pady=(4, 8))

        quick_grid = customtkinter.CTkFrame(self.actions_frame, fg_color="transparent")
        quick_grid.pack(fill="x", pady=(0, 8))
        quick_grid.grid_columnconfigure((0, 1), weight=1)

        self.copy_btn = customtkinter.CTkButton(
            quick_grid,
            text="Copiar imagen",
            image=self.icons.get("copy", "surface", 16),
            compound="left",
            font=self.fonts.font("body_bold"),
            height=theme.CTA_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._copy_to_clipboard_action,
        )
        self.copy_btn.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.scan_btn = customtkinter.CTkButton(
            quick_grid,
            text="Probar escaneo",
            image=self.icons.get("scan", "surface", 16),
            compound="left",
            font=self.fonts.font("body_bold"),
            height=theme.CTA_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._verify_scan_action,
        )
        self.scan_btn.grid(row=0, column=1, padx=(6, 0), sticky="ew")

        export_grid = customtkinter.CTkFrame(self.actions_frame, fg_color="transparent")
        export_grid.pack(fill="x")
        export_grid.grid_columnconfigure(0, weight=2)
        export_grid.grid_columnconfigure(1, weight=3)

        self.fmt_menu = customtkinter.CTkOptionMenu(
            export_grid,
            values=["PNG", "SVG", "PDF", "JPEG"],
            variable=self.export_format,
            height=theme.CTA_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("mono_bold"),
            fg_color=theme.BG_INPUT,
            button_color=theme.BG_CONTROL,
            button_hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=lambda _v: self._on_export_format_changed(),
        )
        self.fmt_menu.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.save_btn = customtkinter.CTkButton(
            export_grid,
            text="Guardar QR",
            image=self.icons.get("download", "accent", 16),
            compound="left",
            font=self.fonts.font("body_bold"),
            height=theme.CTA_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=self._accent_color(),
            hover_color=self._accent_hover(),
            text_color=theme.TEXT_ON_ACCENT,
            command=self._save_qr_action,
        )
        self.save_btn.grid(row=0, column=1, padx=(6, 0), sticky="ew")

        # Pie editorial normativo (Manual §01 o firma personalizada)
        self.footer_lbl = customtkinter.CTkLabel(
            self.preview_panel,
            text=self.brand_cfg["footer_signature"],
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_MUTED,
        )
        self.footer_lbl.pack(pady=(2, 12))

    # -----------------------------------------------------------------
    # FORMULARIOS DINÁMICOS DE PAYLOAD
    # -----------------------------------------------------------------
    def _switch_payload_tab(self, payload_type: str):
        self.current_payload_type = payload_type
        self.form_entries = {}
        self.form_sec = None

        for _disp, pt, icon_name in PAYLOAD_CATALOG:
            btn = self.payload_btn_dict[pt]
            if pt == payload_type:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                    image=self.icons.get(icon_name, "accent", 15),
                )
            else:
                btn.configure(
                    fg_color=theme.BG_CONTROL,
                    hover_color=theme.BG_CONTROL_HOVER,
                    text_color=theme.TEXT_PRIMARY,
                    image=self.icons.get(icon_name, "surface", 15),
                )

        for widget in self.payload_form_frame.winfo_children():
            widget.destroy()

        if payload_type == "URL":
            self._add_form_entry("URL del sitio web", "url", "https://ejemplo.com")
        elif payload_type == "WhatsApp":
            self._add_form_entry("Número de teléfono (con código de país)", "phone", "+5215512345678")
            self._add_form_textbox("Mensaje predeterminado (opcional)", "message", "Hola, quisiera más información.")
        elif payload_type == "Wi-Fi":
            self._add_form_entry("Nombre de la red (SSID)", "ssid", "MiRedWiFi")
            self._add_wifi_password_field()
            wifi_opts = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
            wifi_opts.pack(fill="x", padx=12, pady=(2, 10))
            wifi_opts.grid_columnconfigure(0, weight=1)
            self.form_sec = customtkinter.CTkOptionMenu(
                wifi_opts,
                values=list(theme.WIFI_SECURITY_MAP.keys()),
                height=theme.CONTROL_HEIGHT,
                corner_radius=theme.RADIUS_CONTROL,
                font=self.fonts.font("body"),
                fg_color=theme.BG_INPUT,
                button_color=theme.BG_CONTROL,
                button_hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=lambda _v: self._on_wifi_security_changed(),
            )
            self.form_sec.grid(row=0, column=0, sticky="ew", padx=(0, 10))
            self.wifi_hidden_var.set(False)
            hidden_chk = customtkinter.CTkCheckBox(
                wifi_opts,
                text="Red oculta",
                variable=self.wifi_hidden_var,
                font=self.fonts.font("body"),
                text_color=theme.TEXT_PRIMARY,
                fg_color=theme.AZURE,
                hover_color=theme.AZURE_HOVER,
                command=self._render_qr_preview,
            )
            hidden_chk.grid(row=0, column=1, sticky="e")
        elif payload_type == "vCard":
            grid = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
            grid.pack(fill="x", padx=12, pady=(8, 4))
            grid.grid_columnconfigure((0, 1), weight=1)
            self._add_grid_entry(grid, "Nombre", "first_name", "Ana", 0, 0)
            self._add_grid_entry(grid, "Apellido", "last_name", "López", 0, 1)
            self._add_grid_entry(grid, "Organización", "org", "Estudio Ejemplo", 2, 0)
            self._add_grid_entry(grid, "Teléfono móvil", "phone", "+5215512345678", 2, 1)
            self._add_grid_entry(grid, "Correo electrónico", "email", "contacto@ejemplo.com", 4, 0)
            self._add_grid_entry(grid, "Sitio web (opcional)", "url", "https://ejemplo.com", 4, 1)
            customtkinter.CTkFrame(self.payload_form_frame, height=6, fg_color="transparent").pack()
        elif payload_type == "Email":
            self._add_form_entry("Destinatario", "to", "contacto@ejemplo.com")
            self._add_form_entry("Asunto (opcional)", "subject", "Consulta sobre servicios")
            self._add_form_textbox("Mensaje (opcional)", "body", "Hola, me gustaría recibir más información.")
        elif payload_type == "SMS":
            self._add_form_entry("Número de teléfono", "phone", "+5215512345678")
            self._add_form_textbox("Mensaje SMS (opcional)", "message", "Hola.")
        elif payload_type == "Phone":
            self._add_form_entry("Número de teléfono", "phone", "+5215512345678")
        elif payload_type == "Geo":
            geo_grid = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
            geo_grid.pack(fill="x", padx=12, pady=(8, 10))
            geo_grid.grid_columnconfigure((0, 1), weight=1)
            self._add_grid_entry(geo_grid, "Latitud (-90 a 90)", "lat", "19.432608", 0, 0)
            self._add_grid_entry(geo_grid, "Longitud (-180 a 180)", "lng", "-99.133209", 0, 1)
        elif payload_type == "Text":
            self._add_form_textbox("Texto libre", "text", "Escribe cualquier nota o mensaje aquí...", height=96)
        elif payload_type == "Calendar":
            cal_grid = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
            cal_grid.pack(fill="x", padx=12, pady=(8, 10))
            cal_grid.grid_columnconfigure((0, 1), weight=1)
            self._add_grid_entry(cal_grid, "Título del evento", "title", "Revisión de Proyecto", 0, 0)
            self._add_grid_entry(cal_grid, "Ubicación (opcional)", "location", "Sala Principal", 0, 1)
            self._add_grid_entry(cal_grid, "Inicio (YYYY-MM-DDTHH:MM)", "start", "2026-11-15T10:00", 2, 0)
            self._add_grid_entry(cal_grid, "Fin (YYYY-MM-DDTHH:MM)", "end", "2026-11-15T11:00", 2, 1)
        elif payload_type == "Bitcoin":
            self._add_form_entry("Dirección Bitcoin", "address", "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
            btc_grid = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
            btc_grid.pack(fill="x", padx=12, pady=(0, 10))
            btc_grid.grid_columnconfigure((0, 1), weight=1)
            self._add_grid_entry(btc_grid, "Monto BTC (opcional)", "amount", "0.005", 0, 0)
            self._add_grid_entry(btc_grid, "Etiqueta (opcional)", "label", "Donación", 0, 1)
        elif payload_type == "Bulk":
            hdr = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
            hdr.pack(fill="x", padx=12, pady=(10, 4))
            customtkinter.CTkLabel(
                hdr,
                text="Un elemento por línea (URLs o texto)",
                font=self.fonts.font("label"),
                text_color=theme.TEXT_SECONDARY,
            ).pack(side="left")

            self.bulk_count_lbl = customtkinter.CTkLabel(
                hdr,
                text="0 elementos",
                font=self.fonts.font("mono_bold"),
                text_color=theme.TEXT_ACCENT,
            )
            self.bulk_count_lbl.pack(side="right", padx=(8, 0))

            import_btn = customtkinter.CTkButton(
                hdr,
                text="Importar TXT / CSV",
                image=self.icons.get("file_import", "surface", 14),
                compound="left",
                font=self.fonts.font("label"),
                height=28,
                corner_radius=theme.RADIUS_CONTROL,
                fg_color=theme.BG_CONTROL,
                hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=self._import_bulk_file,
            )
            import_btn.pack(side="right")

            txt_box = customtkinter.CTkTextbox(
                self.payload_form_frame,
                height=104,
                corner_radius=theme.RADIUS_CONTROL,
                border_width=1,
                border_color=theme.BORDER_STRONG,
                fg_color=theme.BG_INPUT,
                text_color=theme.TEXT_PRIMARY,
                font=self.fonts.font("mono"),
            )
            txt_box.pack(fill="x", padx=12, pady=(0, 10))
            txt_box.bind("<KeyRelease>", lambda _e: self._on_bulk_text_changed())
            self.form_entries["bulk_text"] = txt_box

        self._refresh_contextual_states()
        self._update_telemetry_pill()
        self._render_qr_preview()

    def _add_form_entry(self, label_txt: str, key: str, placeholder: str = ""):
        lbl = customtkinter.CTkLabel(
            self.payload_form_frame,
            text=label_txt,
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        )
        lbl.pack(anchor="w", padx=12, pady=(10, 4))
        entry = customtkinter.CTkEntry(
            self.payload_form_frame,
            placeholder_text=placeholder,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        entry.pack(fill="x", padx=12, pady=(0, 10))
        entry.bind("<KeyRelease>", lambda _e: self._schedule_render_preview())
        self.form_entries[key] = entry

    def _add_grid_entry(self, parent, label_txt: str, key: str, placeholder: str, row: int, col: int):
        padx = (0, 6) if col == 0 else (6, 0)
        lbl = customtkinter.CTkLabel(
            parent,
            text=label_txt,
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        )
        lbl.grid(row=row, column=col, sticky="w", padx=padx, pady=(2, 3))
        entry = customtkinter.CTkEntry(
            parent,
            placeholder_text=placeholder,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        entry.grid(row=row + 1, column=col, sticky="ew", padx=padx, pady=(0, 6))
        entry.bind("<KeyRelease>", lambda _e: self._schedule_render_preview())
        self.form_entries[key] = entry

    def _add_form_textbox(self, label_txt: str, key: str, placeholder: str = "", height: int = 68):
        lbl = customtkinter.CTkLabel(
            self.payload_form_frame,
            text=label_txt,
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        )
        lbl.pack(anchor="w", padx=12, pady=(4, 4))
        txt = customtkinter.CTkTextbox(
            self.payload_form_frame,
            height=height,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=theme.BG_INPUT,
            text_color=theme.TEXT_PRIMARY,
            font=self.fonts.font("body"),
        )
        txt.pack(fill="x", padx=12, pady=(0, 10))
        txt.bind("<KeyRelease>", lambda _e: self._schedule_render_preview())
        self.form_entries[key] = txt

    def _add_wifi_password_field(self):
        customtkinter.CTkLabel(
            self.payload_form_frame,
            text="Contraseña",
            font=self.fonts.font("label"),
            text_color=theme.TEXT_SECONDARY,
        ).pack(anchor="w", padx=12, pady=(0, 4))

        pw_row = customtkinter.CTkFrame(self.payload_form_frame, fg_color="transparent")
        pw_row.pack(fill="x", padx=12, pady=(0, 8))
        pw_row.grid_columnconfigure(0, weight=1)

        self._wifi_pw_visible = False
        pw_entry = customtkinter.CTkEntry(
            pw_row,
            placeholder_text="Clave de acceso",
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        pw_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        pw_entry.bind("<KeyRelease>", lambda _e: self._on_wifi_pw_keyrelease())
        self.form_entries["password"] = pw_entry

        self.wifi_pw_toggle_btn = customtkinter.CTkButton(
            pw_row,
            text="",
            image=self.icons.get("eye", "surface", 16),
            width=40,
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            command=self._toggle_wifi_password_visibility,
        )
        self.wifi_pw_toggle_btn.grid(row=0, column=1)

    def _on_wifi_pw_keyrelease(self):
        pw_entry = self.form_entries.get("password")
        if pw_entry:
            has_text = bool(pw_entry.get())
            desired_show = "" if (self._wifi_pw_visible or not has_text) else "*"
            if pw_entry.cget("show") != desired_show:
                pw_entry.configure(show=desired_show)
        self._schedule_render_preview()

    def _toggle_wifi_password_visibility(self):
        self._wifi_pw_visible = not self._wifi_pw_visible
        pw_entry = self.form_entries.get("password")
        if pw_entry:
            has_text = bool(pw_entry.get())
            pw_entry.configure(show="" if (self._wifi_pw_visible or not has_text) else "*")
        icon_name = "eye_off" if self._wifi_pw_visible else "eye"
        self.wifi_pw_toggle_btn.configure(image=self.icons.get(icon_name, "surface", 16))

    def _on_wifi_security_changed(self):
        pw_entry = self.form_entries.get("password")
        if self.form_sec and pw_entry:
            sec_code = theme.WIFI_SECURITY_MAP.get(self.form_sec.get(), "WPA")
            if sec_code == "NOPASS":
                pw_entry.configure(state="disabled", fg_color=theme.BG_DISABLED)
            else:
                pw_entry.configure(state="normal", fg_color=theme.BG_INPUT)
        self._render_qr_preview()

    def _on_bulk_text_changed(self):
        self._refresh_contextual_states()
        self._schedule_render_preview()

    def _import_bulk_file(self):
        path = filedialog.askopenfilename(
            title="Importar lista de elementos (TXT o CSV)",
            filetypes=[("Texto o CSV", "*.txt *.csv"), ("Todos los archivos", "*.*")],
        )
        if not path:
            return
        try:
            entries = bulk_export.import_bulk_file(path)
            txt_widget = self.form_entries.get("bulk_text")
            if txt_widget and entries:
                lines_fmt = [f"{lbl} | {val}" if lbl else val for lbl, val in entries]
                txt_widget.delete("1.0", "end")
                txt_widget.insert("1.0", "\n".join(lines_fmt))
                self._on_bulk_text_changed()
                self._show_toast(f"{len(entries)} elementos importados correctamente.", level="ok")
            elif not entries:
                self._show_toast("El archivo seleccionado no contiene líneas válidas.", level="warn")
        except Exception as exc:
            self._show_toast(f"No se pudo leer el archivo: {exc}", level="error")

    def _load_sample_for_current_tab(self):
        sample = SAMPLE_DATA.get(self.current_payload_type, {})
        for key, val in sample.items():
            if key == "sec" and self.form_sec:
                self.form_sec.set(val)
                self._on_wifi_security_changed()
                continue
            if key == "hidden":
                self.wifi_hidden_var.set(bool(val))
                continue
            widget = self.form_entries.get(key)
            if not widget:
                continue
            if isinstance(widget, customtkinter.CTkTextbox):
                widget.delete("1.0", "end")
                widget.insert("1.0", str(val))
            else:
                widget.configure(state="normal")
                widget.delete(0, "end")
                widget.insert(0, str(val))
        if self.current_payload_type == "Wi-Fi":
            self._on_wifi_pw_keyrelease()
        self._refresh_contextual_states()
        self._render_qr_preview()
        self._show_toast("Datos de ejemplo cargados.", level="info")

    # -----------------------------------------------------------------
    # LÓGICA DE PAYLOAD, RENDERIZADO Y TELEMETRÍA
    # -----------------------------------------------------------------
    def _get_form_value(self, key: str) -> str:
        widget = self.form_entries.get(key)
        if not widget:
            return ""
        if isinstance(widget, customtkinter.CTkTextbox):
            return widget.get("1.0", "end-1c").strip()
        return widget.get().strip()

    def _get_bulk_entries(self) -> list[tuple[str | None, str]]:
        return bulk_export.parse_bulk_entries(self._get_form_value("bulk_text"))

    def _get_bulk_lines(self) -> list[str]:
        return [payload for _lbl, payload in self._get_bulk_entries()]

    def _evaluate_payload_and_validation(self) -> tuple[str, str, set[str]]:
        """Retorna (payload_str, validation_error, invalid_field_keys)."""
        pt = self.current_payload_type
        if pt == "URL":
            raw_url = self._get_form_value("url")
            ok, err = payloads.validate_url(raw_url)
            if not ok:
                return "", err, {"url"}
            return payloads.format_url(raw_url), "", set()
        if pt == "WhatsApp":
            phone = self._get_form_value("phone")
            ok, err = payloads.validate_phone(phone)
            if not ok:
                return "", err, {"phone"}
            return payloads.format_whatsapp(phone, self._get_form_value("message")), "", set()
        if pt == "Wi-Fi":
            ssid = self._get_form_value("ssid")
            pw = self._get_form_value("password")
            sec_label = self.form_sec.get() if self.form_sec else "WPA / WPA2"
            sec_code = theme.WIFI_SECURITY_MAP.get(sec_label, "WPA")
            ok, err = payloads.validate_wifi(ssid, pw, sec_code)
            if not ok:
                return "", err, {"password"}
            return (
                payloads.format_wifi(ssid, pw, sec_code, hidden=self.wifi_hidden_var.get()),
                "",
                set(),
            )
        if pt == "vCard":
            phone = self._get_form_value("phone")
            email = self._get_form_value("email")
            url = self._get_form_value("url")
            ok, err, bad_key = payloads.validate_vcard(phone, email, url)
            if not ok:
                return "", err, {bad_key} if bad_key else set()
            return (
                payloads.format_vcard(
                    self._get_form_value("first_name"),
                    self._get_form_value("last_name"),
                    self._get_form_value("org"),
                    phone,
                    email,
                    url,
                ),
                "",
                set(),
            )
        if pt == "Email":
            to = self._get_form_value("to")
            ok, err = payloads.validate_email(to)
            if not ok:
                return "", err, {"to"}
            return (
                payloads.format_email(to, self._get_form_value("subject"), self._get_form_value("body")),
                "",
                set(),
            )
        if pt == "SMS":
            phone = self._get_form_value("phone")
            ok, err = payloads.validate_phone(phone)
            if not ok:
                return "", err, {"phone"}
            return payloads.format_sms(phone, self._get_form_value("message")), "", set()
        if pt == "Phone":
            phone = self._get_form_value("phone")
            ok, err = payloads.validate_phone(phone)
            if not ok:
                return "", err, {"phone"}
            return payloads.format_phone(phone), "", set()
        if pt == "Geo":
            lat = self._get_form_value("lat")
            lng = self._get_form_value("lng")
            if not lat and not lng:
                return "", "", set()
            ok, err = payloads.validate_geo(lat, lng)
            if not ok:
                return "", err, {"lat", "lng"}
            return payloads.format_geo(lat, lng), "", set()
        if pt == "Text":
            return payloads.format_text(self._get_form_value("text")), "", set()
        if pt == "Calendar":
            start_s = self._get_form_value("start")
            end_s = self._get_form_value("end")
            ok, err = payloads.validate_vcalendar_dates(start_s, end_s)
            if not ok:
                return "", err, {"start", "end"}
            return (
                payloads.format_vcalendar(
                    self._get_form_value("title"),
                    self._get_form_value("location"),
                    start_s,
                    end_s,
                ),
                "",
                set(),
            )
        if pt == "Bitcoin":
            addr = self._get_form_value("address")
            amt = self._get_form_value("amount")
            ok, err = payloads.validate_bitcoin(addr, amt)
            if not ok:
                bad_field = "amount" if "monto" in err.lower() else "address"
                return "", err, {bad_field}
            return (
                payloads.format_bitcoin(addr, amt, self._get_form_value("label")),
                "",
                set(),
            )
        if pt == "Bulk":
            lines = self._get_bulk_lines()
            return (lines[0] if lines else ""), "", set()
        return "", "", set()

    def _get_current_payload_state(self) -> tuple[str, str]:
        """Retorna (payload_str, validation_error)."""
        payload_str, err, _fields = self._evaluate_payload_and_validation()
        return payload_str, err

    def _apply_form_validation_feedback(self, err_msg: str, invalid_fields: set[str]):
        self._last_invalid_fields = set(invalid_fields)
        for key, widget in self.form_entries.items():
            try:
                widget.configure(border_color=theme.CRIMSON if key in invalid_fields else theme.BORDER_STRONG)
            except Exception:
                pass
        if err_msg:
            self.form_validation_lbl.configure(text=err_msg)
            self.form_validation_banner.pack(fill="x", padx=12, pady=(0, 12), after=self.payload_form_frame)
        else:
            self.form_validation_banner.pack_forget()

    def _build_render_kwargs(self, target_resolution: int | None) -> dict:
        ec_code = theme.ERROR_CORRECTION_LABEL_TO_CODE.get(self.error_correction_label.get(), "H")
        top_txt = self.top_heading_text.get().strip() if self.use_top_heading.get() else ""
        bot_txt = self.bottom_caption_text.get().strip() if self.use_bottom_caption.get() else ""
        grad_code = theme.GRADIENT_TYPE_MAP.get(self.gradient_type_label.get(), "none")
        pad_shape = theme.LOGO_PAD_SHAPE_MAP.get(self.logo_pad_shape_label.get(), "rounded")
        frame_code = theme.FRAME_STYLE_MAP.get(self.frame_style_label.get(), "none")
        return {
            "logo_path": self.logo_path,
            "back_color": self.back_color,
            "module_color": self.module_color,
            "finder_frame_color": self.finder_frame_color,
            "finder_center_color": self.finder_center_color,
            "logo_background_color": self.logo_background_color,
            "module_shape": theme.MODULE_SHAPE_MAP.get(self.module_shape_label.get(), "square"),
            "finder_frame_shape": theme.FINDER_FRAME_MAP.get(self.finder_frame_label.get(), "square"),
            "finder_center_shape": theme.FINDER_CENTER_MAP.get(self.finder_center_label.get(), "square"),
            "error_correction": ec_code,
            "logo_ratio": self.logo_ratio.get(),
            "logo_background_pad": self.logo_background_pad.get(),
            "logo_pad_shape": pad_shape,
            "module_scale": self.module_scale.get(),
            "card_corner_radius": self.card_corner_radius.get(),
            "top_heading": top_txt,
            "top_heading_color": self.top_heading_color,
            "top_heading_size": self.top_heading_size.get(),
            "bottom_caption": bot_txt,
            "bottom_caption_color": self.bottom_caption_color,
            "bottom_caption_size": self.bottom_caption_size.get(),
            "font_family": theme.QR_FONT_MAP.get(self.qr_font_label.get(), "Sans-Serif"),
            "target_resolution": target_resolution,
            "canvas_padding_px": self.canvas_padding_px.get(),
            "gradient_type": grad_code,
            "module_color_end": self.module_color_end if grad_code != "none" else None,
            "frame_style": frame_code,
            "frame_color": self.frame_color,
            "frame_text": self.frame_text.get().strip(),
        }

    def _schedule_render_preview(self, delay_ms: int = 60):
        if self._render_after_id is not None:
            self.after_cancel(self._render_after_id)
        self._render_after_id = self.after(delay_ms, self._render_qr_preview)

    def _render_qr_preview(self):
        self._render_after_id = None
        data_str, validation_err, invalid_fields = self._evaluate_payload_and_validation()
        self._apply_form_validation_feedback(validation_err, invalid_fields)

        if not validation_err and data_str:
            try:
                kwargs = self._build_render_kwargs(target_resolution=480)
                self.current_qr_img = qrDinamico.makeQRDinamico(data=data_str, **kwargs)
            except ValueError as exc:
                validation_err = str(exc)
                self.current_qr_img = None

        if validation_err or not data_str or self.current_qr_img is None:
            self.current_qr_img = None
            self._qr_ctk_image = None
            self.qr_image_label.pack_forget()
            self.empty_state_frame.pack(expand=True, padx=24, pady=24)
            if validation_err:
                self.empty_title_lbl.configure(text="No se pudo generar el código QR")
                self.empty_desc_lbl.configure(text=validation_err)
            else:
                self.empty_title_lbl.configure(text="Ingresa contenido para generar tu QR")
                self.empty_desc_lbl.configure(
                    text="Completa los campos del tipo seleccionado o carga un ejemplo rápido."
                )
        else:
            preview_pil = self.current_qr_img.copy()
            preview_pil.thumbnail((310, 310), Image.Resampling.LANCZOS)
            self._qr_ctk_image = customtkinter.CTkImage(
                light_image=preview_pil,
                dark_image=preview_pil,
                size=preview_pil.size,
            )
            self.empty_state_frame.pack_forget()
            self.qr_image_label.configure(image=self._qr_ctk_image)
            self.qr_image_label.pack(expand=True, padx=16, pady=16)

        self._update_contrast_badge()
        self._update_telemetry_pill()
        self._refresh_contextual_states()

    def _update_contrast_badge(self):
        grad_code = theme.GRADIENT_TYPE_MAP.get(self.gradient_type_label.get(), "none")
        ratio = qrDinamico.calculate_effective_contrast(
            self.module_color,
            self.back_color,
            gradient_type=grad_code,
            module_color_end=self.module_color_end,
        )
        ratio_txt = f"{ratio:.1f}:1"

        has_logo = bool(self.logo_path and os.path.exists(self.logo_path))
        ec_code = theme.ERROR_CORRECTION_LABEL_TO_CODE.get(self.error_correction_label.get(), "H")
        logo_warn = qrDinamico.assess_logo_scannability(has_logo, self.logo_ratio.get(), ec_code)

        if ratio < 4.5:
            self.contrast_badge.configure(fg_color=theme.STATUS_ERR_BG, border_color=theme.STATUS_ERR_BORDER)
            self.contrast_icon_lbl.configure(image=self.icons.get("error", "accent", 16))
            self.contrast_text_lbl.configure(
                text="Bajo contraste · Difícil de escanear", text_color=theme.STATUS_ERR_TEXT
            )
            self.contrast_ratio_lbl.configure(text=ratio_txt, text_color=theme.STATUS_ERR_TEXT)
        elif logo_warn:
            self.contrast_badge.configure(fg_color=theme.STATUS_WARN_BG, border_color=theme.STATUS_WARN_BORDER)
            self.contrast_icon_lbl.configure(image=self.icons.get("warn", "warn", 16))
            self.contrast_text_lbl.configure(text=logo_warn, text_color=theme.STATUS_WARN_TEXT)
            self.contrast_ratio_lbl.configure(text=ratio_txt, text_color=theme.STATUS_WARN_TEXT)
        elif ratio >= 7.0:
            self.contrast_badge.configure(fg_color=theme.STATUS_OK_BG, border_color=theme.STATUS_OK_BORDER)
            self.contrast_icon_lbl.configure(image=self.icons.get("check", "ok", 16))
            self.contrast_text_lbl.configure(text="Contraste óptimo", text_color=theme.STATUS_OK_TEXT)
            self.contrast_ratio_lbl.configure(text=ratio_txt, text_color=theme.STATUS_OK_TEXT)
        else:
            self.contrast_badge.configure(fg_color=theme.STATUS_WARN_BG, border_color=theme.STATUS_WARN_BORDER)
            self.contrast_icon_lbl.configure(image=self.icons.get("warn", "warn", 16))
            self.contrast_text_lbl.configure(text="Contraste aceptable", text_color=theme.STATUS_WARN_TEXT)
            self.contrast_ratio_lbl.configure(text=ratio_txt, text_color=theme.STATUS_WARN_TEXT)

    def _on_export_format_changed(self):
        self._update_telemetry_pill()
        self._refresh_contextual_states()

    def _update_telemetry_pill(self):
        ec_code = theme.ERROR_CORRECTION_LABEL_TO_CODE.get(self.error_correction_label.get(), "H")
        fmt = self.export_format.get().upper()
        res = "Vector" if fmt == "SVG" else self.target_resolution.get()
        self.telemetry_pill.configure(text=f"{self.current_payload_type} · {res} · EC {ec_code}")

    # -----------------------------------------------------------------
    # MANEJADORES DE CONTROLES DEL ESTUDIO DE DISEÑO
    # -----------------------------------------------------------------
    def _on_manual_style_changed(self):
        self.active_preset_name = None
        self._refresh_preset_highlight()
        self._render_qr_preview()

    def _on_module_scale_moved(self, val):
        self.mod_scale_val_lbl.configure(text=f"{float(val):.2f}×")
        self._schedule_render_preview()

    def _on_card_radius_moved(self, val):
        self.card_radius_val_lbl.configure(text=f"{int(round(float(val)))}%")
        self._schedule_render_preview()

    def _on_logo_ratio_moved(self, val):
        self.logo_ratio_val_lbl.configure(text=f"{int(round(float(val) * 100))}%")
        self._schedule_render_preview()

    def _on_head_size_moved(self, val):
        self.head_size_lbl.configure(text=f"{int(round(float(val)))} pt")
        self._schedule_render_preview()

    def _on_cap_size_moved(self, val):
        self.cap_size_lbl.configure(text=f"{int(round(float(val)))} pt")
        self._schedule_render_preview()

    def _on_padding_moved(self, val):
        self.pad_val_lbl.configure(text=f"{int(round(float(val)))} px")
        self._schedule_render_preview()

    def _on_logo_pad_toggled(self):
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _on_text_toggle_changed(self):
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _on_gradient_changed(self):
        self.active_preset_name = None
        self._refresh_preset_highlight()
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _on_frame_style_changed(self):
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _set_error_correction(self, ec_opt: str):
        self.error_correction_label.set(ec_opt)
        self._refresh_ec_buttons()
        self._update_telemetry_pill()
        self._render_qr_preview()

    def _refresh_ec_buttons(self):
        selected = self.error_correction_label.get()
        for opt, btn in self.ec_btns.items():
            if opt == selected:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                )
            else:
                btn.configure(fg_color="transparent", hover_color=theme.BG_CONTROL_HOVER, text_color=theme.TEXT_PRIMARY)

    def _refresh_preset_highlight(self):
        for name, btn in self.preset_btns.items():
            if name == self.active_preset_name:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                )
            else:
                btn.configure(fg_color=theme.BG_CONTROL, hover_color=theme.BG_CONTROL_HOVER, text_color=theme.TEXT_PRIMARY)
        for name, btn in self.custom_preset_btns.items():
            if name == self.active_preset_name:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                )
            else:
                btn.configure(fg_color=theme.BG_CONTROL, hover_color=theme.BG_CONTROL_HOVER, text_color=theme.TEXT_PRIMARY)

    def _refresh_color_buttons(self):
        mapping = {
            "module": self.module_color,
            "back": self.back_color,
            "fframe": self.finder_frame_color,
            "fcenter": self.finder_center_color,
        }
        for key, hex_val in mapping.items():
            title_txt, btn = self.color_btns[key]
            btn.configure(
                text=f"{title_txt}  {hex_val.upper()}",
                fg_color=hex_val,
                hover_color=hex_val,
                text_color=theme.readable_text_on(hex_val),
            )
        self.btn_color_logo_bg.configure(
            text=f"Fondo {self.logo_background_color.upper()}",
            fg_color=self.logo_background_color,
            hover_color=self.logo_background_color,
            text_color=theme.readable_text_on(self.logo_background_color),
        )
        self.btn_color_head.configure(
            text=self.top_heading_color.upper(),
            fg_color=self.top_heading_color,
            hover_color=self.top_heading_color,
            text_color=theme.readable_text_on(self.top_heading_color),
        )
        self.btn_color_cap.configure(
            text=self.bottom_caption_color.upper(),
            fg_color=self.bottom_caption_color,
            hover_color=self.bottom_caption_color,
            text_color=theme.readable_text_on(self.bottom_caption_color),
        )
        self.btn_color_module_end.configure(
            text=f"Color final  {self.module_color_end.upper()}",
            fg_color=self.module_color_end,
            hover_color=self.module_color_end,
            text_color=theme.readable_text_on(self.module_color_end),
        )
        self.btn_color_frame.configure(
            text=f"Marco {self.frame_color.upper()}",
            fg_color=self.frame_color,
            hover_color=self.frame_color,
            text_color=theme.readable_text_on(self.frame_color),
        )

    def _refresh_contextual_states(self):
        # Estado de degradado
        grad_on = theme.GRADIENT_TYPE_MAP.get(self.gradient_type_label.get(), "none") != "none"
        self.btn_color_module_end.configure(state="normal" if grad_on else "disabled")

        # Estado de logo
        has_logo = bool(self.logo_path and os.path.exists(self.logo_path))
        self.remove_logo_btn.configure(
            state="normal" if has_logo else "disabled",
            fg_color=theme.CRIMSON if has_logo else theme.BG_CONTROL,
            text_color=theme.TEXT_ON_ACCENT if has_logo else theme.TEXT_DISABLED,
        )
        self.logo_pad_switch.configure(state="normal" if has_logo else "disabled")
        self.logo_ratio_slider.configure(state="normal" if has_logo else "disabled")
        pad_color_active = has_logo and self.logo_background_pad.get()
        self.btn_color_logo_bg.configure(state="normal" if pad_color_active else "disabled")
        self.logo_pad_shape_menu.configure(state="normal" if pad_color_active else "disabled")

        for b_btn, paths in self.brand_logo_entries:
            if self.logo_path in paths:
                b_btn.configure(border_color=self._accent_color(), border_width=2)
            else:
                b_btn.configure(border_color=theme.BORDER_SUBTLE, border_width=1)

        # Estado de encabezado / leyenda / marco decorativo
        head_on = self.use_top_heading.get()
        self.head_entry.configure(
            state="normal" if head_on else "disabled",
            fg_color=theme.BG_INPUT if head_on else theme.BG_DISABLED,
        )
        self.head_sz_slider.configure(state="normal" if head_on else "disabled")
        self.btn_color_head.configure(state="normal" if head_on else "disabled")

        cap_on = self.use_bottom_caption.get()
        self.cap_entry.configure(
            state="normal" if cap_on else "disabled",
            fg_color=theme.BG_INPUT if cap_on else theme.BG_DISABLED,
        )
        self.cap_sz_slider.configure(state="normal" if cap_on else "disabled")
        self.btn_color_cap.configure(state="normal" if cap_on else "disabled")

        frame_on = theme.FRAME_STYLE_MAP.get(self.frame_style_label.get(), "none") != "none"
        self.btn_color_frame.configure(state="normal" if frame_on else "disabled")
        self.frame_text_entry.configure(
            state="normal" if frame_on else "disabled",
            fg_color=theme.BG_INPUT if frame_on else theme.BG_DISABLED,
        )

        # Estado de Bulk
        if self.current_payload_type == "Bulk":
            count = len(self._get_bulk_entries())
            if hasattr(self, "bulk_count_lbl") and self.bulk_count_lbl.winfo_exists():
                self.bulk_count_lbl.configure(text=f"{count} elemento{'s' if count != 1 else ''}")
            if self._bulk_running:
                self.save_btn.configure(state="disabled", text="Exportando lote...")
            else:
                self.save_btn.configure(
                    state="normal", text=f"Exportar lote ({count})" if count else "Exportar lote"
                )
        else:
            self.save_btn.configure(
                state="disabled" if self._bulk_running else "normal",
                text="Guardar QR",
            )

    def _choose_color(self, target: str):
        initial_map = {
            "module": self.module_color,
            "module_end": self.module_color_end,
            "back": self.back_color,
            "fframe": self.finder_frame_color,
            "fcenter": self.finder_center_color,
            "logobg": self.logo_background_color,
            "head": self.top_heading_color,
            "cap": self.bottom_caption_color,
            "frame": self.frame_color,
        }
        color = colorchooser.askcolor(color=initial_map.get(target, theme.OBSIDIAN), title="Selecciona un color")
        if color and color[1]:
            hex_c = color[1]
            if target == "module":
                self.module_color = hex_c
                self.active_preset_name = None
            elif target == "module_end":
                self.module_color_end = hex_c
                self.active_preset_name = None
            elif target == "back":
                self.back_color = hex_c
                self.active_preset_name = None
                self._sync_nightraven_logo_variant()
            elif target == "fframe":
                self.finder_frame_color = hex_c
                self.active_preset_name = None
            elif target == "fcenter":
                self.finder_center_color = hex_c
                self.active_preset_name = None
            elif target == "logobg":
                self.logo_background_color = hex_c
            elif target == "head":
                self.top_heading_color = hex_c
            elif target == "cap":
                self.bottom_caption_color = hex_c
            elif target == "frame":
                self.frame_color = hex_c

            self._refresh_preset_highlight()
            self._refresh_color_buttons()
            self._render_qr_preview()

    def _swap_module_back_colors(self):
        self.module_color, self.back_color = self.back_color, self.module_color
        self.active_preset_name = None
        self._sync_nightraven_logo_variant()
        self._refresh_preset_highlight()
        self._refresh_color_buttons()
        self._render_qr_preview()
        self._show_toast("Colores de módulos y fondo intercambiados.", level="info")

    def _apply_preset_theme(self, name: str):
        preset = theme.PRESET_THEMES.get(name)
        if not preset:
            return
        self.active_preset_name = name
        self.module_color = preset["module"]
        self.back_color = preset["back"]
        self.finder_frame_color = preset["fframe"]
        self.finder_center_color = preset["fcenter"]
        self.gradient_type_label.set("Sólido")
        self._sync_nightraven_logo_variant()

        self.module_shape_label.set(theme.MODULE_SHAPE_REVERSE.get(preset["mshape"], "Cuadrado"))
        self.finder_frame_label.set(theme.FINDER_FRAME_REVERSE.get(preset["ffshape"], "Cuadrado"))
        self.finder_center_label.set(theme.FINDER_CENTER_REVERSE.get(preset["fcshape"], "Cuadrado"))

        self._refresh_preset_highlight()
        self._refresh_color_buttons()
        self._refresh_contextual_states()
        self._render_qr_preview()
        self._save_current_settings()

    # -----------------------------------------------------------------
    # PERSISTENCIA: PREFERENCIAS, PRESETS PERSONALIZADOS E HISTORIAL
    # -----------------------------------------------------------------
    def _collect_design_snapshot(self) -> dict:
        ec_code = theme.ERROR_CORRECTION_LABEL_TO_CODE.get(self.error_correction_label.get(), "H")
        logo_path = self.logo_path if (self.logo_path and os.path.exists(self.logo_path)) else None
        return {
            "active_preset_name": self.active_preset_name,
            "module_color": self.module_color,
            "back_color": self.back_color,
            "finder_frame_color": self.finder_frame_color,
            "finder_center_color": self.finder_center_color,
            "logo_background_color": self.logo_background_color,
            "module_shape": theme.MODULE_SHAPE_MAP.get(self.module_shape_label.get(), "rounded"),
            "finder_frame_shape": theme.FINDER_FRAME_MAP.get(self.finder_frame_label.get(), "soft_square"),
            "finder_center_shape": theme.FINDER_CENTER_MAP.get(self.finder_center_label.get(), "soft_square"),
            "error_correction": ec_code,
            "logo_ratio": round(float(self.logo_ratio.get()), 4),
            "logo_background_pad": bool(self.logo_background_pad.get()),
            "module_scale": round(float(self.module_scale.get()), 4),
            "card_corner_radius": round(float(self.card_corner_radius.get()), 2),
            "canvas_padding_px": int(self.canvas_padding_px.get()),
            "use_top_heading": bool(self.use_top_heading.get()),
            "top_heading_text": self.top_heading_text.get(),
            "top_heading_color": self.top_heading_color,
            "top_heading_size": int(self.top_heading_size.get()),
            "use_bottom_caption": bool(self.use_bottom_caption.get()),
            "bottom_caption_text": self.bottom_caption_text.get(),
            "bottom_caption_color": self.bottom_caption_color,
            "bottom_caption_size": int(self.bottom_caption_size.get()),
            "font_family": theme.QR_FONT_MAP.get(self.qr_font_label.get(), "Sans-Serif"),
            "gradient_type": theme.GRADIENT_TYPE_MAP.get(self.gradient_type_label.get(), "none"),
            "module_color_end": self.module_color_end,
            "logo_pad_shape": theme.LOGO_PAD_SHAPE_MAP.get(self.logo_pad_shape_label.get(), "rounded"),
            "frame_style": theme.FRAME_STYLE_MAP.get(self.frame_style_label.get(), "none"),
            "frame_color": self.frame_color,
            "frame_text": self.frame_text.get(),
            "logo_path": logo_path,
            "nightraven_logo_active": bool(self._nightraven_logo_active),
        }

    def _apply_design_snapshot(self, design: dict):
        if not isinstance(design, dict) or not design:
            return
        self.active_preset_name = design.get("active_preset_name")
        for attr in (
            "module_color",
            "module_color_end",
            "back_color",
            "finder_frame_color",
            "finder_center_color",
            "logo_background_color",
            "top_heading_color",
            "bottom_caption_color",
            "frame_color",
        ):
            val = design.get(attr)
            if isinstance(val, str) and val.startswith("#"):
                setattr(self, attr, val)

        mshape = design.get("module_shape")
        if mshape in theme.MODULE_SHAPE_REVERSE:
            self.module_shape_label.set(theme.MODULE_SHAPE_REVERSE[mshape])
        ffshape = design.get("finder_frame_shape")
        if ffshape in theme.FINDER_FRAME_REVERSE:
            self.finder_frame_label.set(theme.FINDER_FRAME_REVERSE[ffshape])
        fcshape = design.get("finder_center_shape")
        if fcshape in theme.FINDER_CENTER_REVERSE:
            self.finder_center_label.set(theme.FINDER_CENTER_REVERSE[fcshape])

        grad_code = design.get("gradient_type", "none")
        if grad_code in theme.GRADIENT_TYPE_REVERSE:
            self.gradient_type_label.set(theme.GRADIENT_TYPE_REVERSE[grad_code])
        pad_shape = design.get("logo_pad_shape", "rounded")
        if pad_shape in theme.LOGO_PAD_SHAPE_REVERSE:
            self.logo_pad_shape_label.set(theme.LOGO_PAD_SHAPE_REVERSE[pad_shape])
        frame_code = design.get("frame_style", "none")
        if frame_code in theme.FRAME_STYLE_REVERSE:
            self.frame_style_label.set(theme.FRAME_STYLE_REVERSE[frame_code])
        if isinstance(design.get("frame_text"), str):
            self.frame_text.set(design["frame_text"])

        ec_code = str(design.get("error_correction", "")).upper()
        for opt, code in theme.ERROR_CORRECTION_LABEL_TO_CODE.items():
            if code == ec_code:
                self.error_correction_label.set(opt)
                break

        if isinstance(design.get("module_scale"), (int, float)):
            val = max(0.5, min(1.0, float(design["module_scale"])))
            self.module_scale.set(val)
            self.mod_scale_val_lbl.configure(text=f"{val:.2f}×")

        if isinstance(design.get("card_corner_radius"), (int, float)):
            val = max(0.0, min(20.0, float(design["card_corner_radius"])))
            self.card_corner_radius.set(val)
            self.card_radius_val_lbl.configure(text=f"{int(round(val))}%")

        if isinstance(design.get("logo_ratio"), (int, float)):
            val = max(0.05, min(0.35, float(design["logo_ratio"])))
            self.logo_ratio.set(val)
            self.logo_ratio_val_lbl.configure(text=f"{int(round(val * 100))}%")

        if "logo_background_pad" in design:
            self.logo_background_pad.set(bool(design["logo_background_pad"]))

        if isinstance(design.get("canvas_padding_px"), (int, float)):
            val = max(0, min(80, int(round(float(design["canvas_padding_px"])))))
            self.canvas_padding_px.set(val)
            self.pad_val_lbl.configure(text=f"{val} px")

        if "use_top_heading" in design:
            self.use_top_heading.set(bool(design["use_top_heading"]))
        if isinstance(design.get("top_heading_text"), str):
            self.top_heading_text.set(design["top_heading_text"])
        if isinstance(design.get("top_heading_size"), (int, float)):
            val = max(12, min(48, int(round(float(design["top_heading_size"])))))
            self.top_heading_size.set(val)
            self.head_size_lbl.configure(text=f"{val} pt")

        if "use_bottom_caption" in design:
            self.use_bottom_caption.set(bool(design["use_bottom_caption"]))
        if isinstance(design.get("bottom_caption_text"), str):
            self.bottom_caption_text.set(design["bottom_caption_text"])
        if isinstance(design.get("bottom_caption_size"), (int, float)):
            val = max(12, min(48, int(round(float(design["bottom_caption_size"])))))
            self.bottom_caption_size.set(val)
            self.cap_size_lbl.configure(text=f"{val} pt")

        ffam = design.get("font_family")
        if ffam in theme.QR_FONT_REVERSE:
            self.qr_font_label.set(theme.QR_FONT_REVERSE[ffam])

        self._nightraven_logo_active = bool(design.get("nightraven_logo_active", False))
        lp = design.get("logo_path")
        if self._nightraven_logo_active:
            self._sync_nightraven_logo_variant()
            self.logo_status_lbl.configure(
                text=f"Icono: {self.brand_cfg['brand_name']}", text_color=theme.TEXT_PRIMARY
            )
        elif isinstance(lp, str) and os.path.exists(lp):
            self.logo_path = lp
            short = os.path.basename(lp)
            if len(short) > 24:
                short = short[:21] + "..."
            self.logo_status_lbl.configure(text=short, text_color=theme.TEXT_PRIMARY)
        else:
            self.logo_path = None
            self.logo_status_lbl.configure(text="Sin logo seleccionado", text_color=theme.TEXT_MUTED)

        self._refresh_preset_highlight()
        self._refresh_color_buttons()
        self._refresh_ec_buttons()
        self._refresh_contextual_states()
        self._update_telemetry_pill()

    def _collect_form_data(self) -> dict:
        data = {}
        for key, widget in self.form_entries.items():
            if isinstance(widget, customtkinter.CTkTextbox):
                data[key] = widget.get("1.0", "end-1c")
            else:
                data[key] = widget.get()
        if self.current_payload_type == "Wi-Fi":
            if self.form_sec:
                data["sec"] = self.form_sec.get()
            data["hidden"] = bool(self.wifi_hidden_var.get())
        return data

    def _apply_form_data(self, payload_type: str, form_data: dict):
        valid_types = {pt for _disp, pt, _ico in PAYLOAD_CATALOG}
        if payload_type in valid_types:
            self._switch_payload_tab(payload_type)
        if isinstance(form_data, dict):
            for key, val in form_data.items():
                if key == "sec" and self.form_sec and isinstance(val, str):
                    if val in theme.WIFI_SECURITY_MAP:
                        self.form_sec.set(val)
                        self._on_wifi_security_changed()
                    continue
                if key == "hidden":
                    self.wifi_hidden_var.set(bool(val))
                    continue
                widget = self.form_entries.get(key)
                if not widget:
                    continue
                if isinstance(widget, customtkinter.CTkTextbox):
                    widget.delete("1.0", "end")
                    widget.insert("1.0", str(val))
                else:
                    widget.configure(state="normal")
                    widget.delete(0, "end")
                    widget.insert(0, str(val))
            if payload_type == "Wi-Fi":
                self._on_wifi_pw_keyrelease()
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _restore_saved_settings(self):
        settings = self.storage.load_settings()
        saved_ov = settings.get("brand_override")
        if isinstance(saved_ov, dict):
            self.brand_override = copy.deepcopy(saved_ov)
            self._apply_brand_identity(rerender=False)
        saved_mode = settings.get("appearance_mode", "Dark")
        if saved_mode in ("Light", "Dark"):
            self._set_appearance_mode(saved_mode, notify=False, persist=False)
        saved_fmt = settings.get("export_format", "PNG")
        if saved_fmt in ("PNG", "SVG", "PDF", "JPEG"):
            self.export_format.set(saved_fmt)
        saved_res = settings.get("target_resolution", "1200px")
        if saved_res in ("300px", "600px", "1200px", "2400px"):
            self.target_resolution.set(saved_res)
        saved_pt = settings.get("payload_type", "URL")
        valid_types = {pt for _disp, pt, _ico in PAYLOAD_CATALOG}
        if saved_pt in valid_types and saved_pt != self.current_payload_type:
            self._switch_payload_tab(saved_pt)
        saved_design = settings.get("design", {})
        if not saved_design:
            self.bottom_caption_text.set(self.brand_cfg["default_caption"])
        self._apply_design_snapshot(saved_design)

    def _save_current_settings(self):
        try:
            self.storage.save_settings(
                {
                    "appearance_mode": self.appearance_mode,
                    "payload_type": self.current_payload_type,
                    "export_format": self.export_format.get(),
                    "target_resolution": self.target_resolution.get(),
                    "design": self._collect_design_snapshot(),
                    "brand_override": self.brand_override,
                }
            )
        except OSError:
            pass

    def _rebuild_custom_presets_ui(self):
        for child in self.custom_presets_frame.winfo_children():
            child.destroy()
        self.custom_preset_btns = {}

        custom = self.storage.list_custom_presets()
        if not custom:
            customtkinter.CTkLabel(
                self.custom_presets_frame,
                text="Guarda tu combinación actual para reutilizarla en 1 clic.",
                font=self.fonts.font("caption"),
                text_color=theme.TEXT_MUTED,
            ).pack(anchor="w")
            return

        for idx, name in enumerate(custom.keys()):
            r, c = idx // 3, idx % 3
            self.custom_presets_frame.grid_columnconfigure(c, weight=1)
            chip = customtkinter.CTkFrame(
                self.custom_presets_frame,
                fg_color=theme.BG_CONTROL,
                corner_radius=theme.RADIUS_CONTROL,
            )
            chip.grid(row=r, column=c, padx=3, pady=3, sticky="ew")
            chip.grid_columnconfigure(0, weight=1)

            apply_btn = customtkinter.CTkButton(
                chip,
                text=name,
                font=self.fonts.font("label"),
                height=30,
                corner_radius=theme.RADIUS_CONTROL,
                fg_color=theme.BG_CONTROL,
                hover_color=theme.BG_CONTROL_HOVER,
                text_color=theme.TEXT_PRIMARY,
                command=lambda n=name: self._apply_custom_preset(n),
            )
            apply_btn.grid(row=0, column=0, sticky="ew")

            del_btn = customtkinter.CTkButton(
                chip,
                text="×",
                width=26,
                height=30,
                font=self.fonts.font("body_bold"),
                corner_radius=theme.RADIUS_CONTROL,
                fg_color="transparent",
                hover_color=theme.CRIMSON,
                text_color=theme.TEXT_SECONDARY,
                command=lambda n=name: self._delete_custom_preset(n),
            )
            del_btn.grid(row=0, column=1, padx=(0, 2))
            self.custom_preset_btns[name] = apply_btn

        self._refresh_preset_highlight()

    def _save_custom_preset_action(self):
        raw_name = self.custom_preset_entry.get().strip()
        try:
            saved_name = self.storage.save_custom_preset(
                raw_name,
                self._collect_design_snapshot(),
                protected_names=set(theme.PRESET_THEMES.keys()),
            )
            self.active_preset_name = saved_name
            self.custom_preset_entry.delete(0, "end")
            self._rebuild_custom_presets_ui()
            self._save_current_settings()
            self._show_toast(f"Preset '{saved_name}' guardado.", level="ok")
        except Exception as exc:
            self._show_toast(str(exc), level="warn")

    def _apply_custom_preset(self, name: str):
        custom = self.storage.list_custom_presets()
        design = custom.get(name)
        if not design:
            return
        design_copy = dict(design)
        design_copy["active_preset_name"] = name
        self._apply_design_snapshot(design_copy)
        self._render_qr_preview()
        self._save_current_settings()
        self._show_toast(f"Preset '{name}' aplicado.", level="info")

    def _delete_custom_preset(self, name: str):
        if self.storage.delete_custom_preset(name):
            if self.active_preset_name == name:
                self.active_preset_name = None
            self._rebuild_custom_presets_ui()
            self._show_toast(f"Preset '{name}' eliminado.", level="info")

    def _record_history(self, summary_override: str | None = None):
        data_str, _err = self._get_current_payload_state()
        raw_summary = summary_override if summary_override is not None else data_str
        first_line = (raw_summary or "").splitlines()[0] if raw_summary else ""
        if len(first_line) > 72:
            first_line = first_line[:69] + "..."
        if not first_line:
            return
        try:
            self.storage.add_history_entry(
                payload_type=self.current_payload_type,
                summary=first_line,
                form_data=self._collect_form_data(),
                design=self._collect_design_snapshot(),
            )
            if self.history_window is not None and self.history_window.winfo_exists():
                self._refresh_history_list()
        except OSError:
            pass

    def _apply_brand_identity(self, rerender: bool = True):
        """Aplica la identidad efectiva (brand.json + override local) en toda la UI en vivo."""
        self.brand_cfg = brand.resolve_effective_brand(self.base_brand, self.brand_override)
        self.title(self.brand_cfg["window_title"])
        self.topbar_title_lbl.configure(text=self.brand_cfg["window_title"])
        self.topbar_sub_lbl.configure(text=self.brand_cfg["topbar_tagline"])
        self.footer_lbl.configure(text=self.brand_cfg["footer_signature"])
        self.apply_brand_palette_btn.configure(text=f"Aplicar paleta {self.brand_cfg['brand_name']}")
        self.save_btn.configure(fg_color=self._accent_color(), hover_color=self._accent_hover())

        mark_ctk = self._load_brand_mark_ctk(size=(36, 36))
        self.topbar_mark_lbl.configure(image=mark_ctk)

        if self.quick_brand_logo_btn is not None:
            quick_ctk = self._load_brand_mark_ctk(size=(22, 22))
            self.quick_brand_logo_btn.configure(image=quick_ctk)
            nr_dark = get_asset_path(
                self.brand_cfg.get("logo_dark_path", "media/brand/renders/nightraven-mark-dark.png")
            )
            nr_light = get_asset_path(
                self.brand_cfg.get("logo_light_path", "media/brand/renders/nightraven-mark-light.png")
            )
            quick_paths = (
                {self.brand_cfg["custom_logo_path"]}
                if self.brand_cfg.get("has_custom_logo")
                else {nr_light, nr_dark}
            )
            if self.brand_logo_entries and self.brand_logo_entries[0][0] is self.quick_brand_logo_btn:
                self.brand_logo_entries[0] = (self.quick_brand_logo_btn, quick_paths)

        for _disp, pt, icon_name in PAYLOAD_CATALOG:
            btn = self.payload_btn_dict[pt]
            if pt == self.current_payload_type:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                    image=self.icons.get(icon_name, "accent", 15),
                )
        for name, btn in self.studio_tab_btns.items():
            if name == self.active_studio_tab:
                btn.configure(
                    fg_color=self._accent_color(),
                    hover_color=self._accent_hover(),
                    text_color=theme.TEXT_ON_ACCENT,
                )

        if self._nightraven_logo_active:
            self._sync_nightraven_logo_variant()
            self.logo_status_lbl.configure(
                text=f"Icono: {self.brand_cfg['brand_name']}", text_color=theme.TEXT_PRIMARY
            )

        self._refresh_ec_buttons()
        self._refresh_preset_highlight()
        self._refresh_contextual_states()
        if rerender:
            self._render_qr_preview()

    def _apply_active_brand_palette(self):
        if not self.brand_cfg.get("is_custom"):
            self._apply_preset_theme("NightRaven")
            return
        self.active_preset_name = None
        self.module_color = theme.OBSIDIAN
        self.back_color = theme.PAPER
        self.finder_frame_color = self._accent_color()
        self.finder_center_color = self.brand_cfg.get("secondary_color", theme.CRIMSON)
        self.gradient_type_label.set("Sólido")
        self._sync_nightraven_logo_variant()
        self.module_shape_label.set("Redondeado fluido")
        self.finder_frame_label.set("Cuadrado suave")
        self.finder_center_label.set("Cuadrado suave")
        self._refresh_preset_highlight()
        self._refresh_color_buttons()
        self._refresh_contextual_states()
        self._render_qr_preview()
        self._save_current_settings()
        self._show_toast(f"Paleta {self.brand_cfg['brand_name']} aplicada.", level="info")

    def _open_brand_window(self):
        if self.brand_window is not None and self.brand_window.winfo_exists():
            self.brand_window.lift()
            self.brand_window.focus()
            return

        win = customtkinter.CTkToplevel(self)
        win.title(f"Personalizar marca · {self.brand_cfg['window_title']}")
        win.geometry("540x610")
        win.minsize(480, 540)
        win.configure(fg_color=theme.BG_APP)
        self.brand_window = win

        self._brand_draft_accent = self.brand_cfg["accent_color"]
        self._brand_draft_secondary = self.brand_cfg["secondary_color"]
        self._brand_draft_logo_src = (
            self.brand_cfg["custom_logo_path"] if self.brand_cfg.get("has_custom_logo") else None
        )
        self._brand_preview_ctk = None

        hdr = customtkinter.CTkFrame(win, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))
        customtkinter.CTkLabel(
            hdr,
            text="Personalizar marca",
            font=self.fonts.font("subtitle"),
            text_color=theme.TEXT_PRIMARY,
        ).pack(anchor="w")
        customtkinter.CTkLabel(
            hdr,
            text="Adapta título, pie, logotipo y color de acento sin alterar los activos base de NightRaven.",
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_SECONDARY,
            wraplength=490,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        body = customtkinter.CTkScrollableFrame(
            win,
            fg_color=theme.BG_PANEL,
            corner_radius=theme.RADIUS_PANEL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        body.pack(fill="both", expand=True, padx=16, pady=(4, 10))

        self._brand_vars = {
            "brand_name": tk.StringVar(value=self.brand_cfg["brand_name"]),
            "app_subtitle": tk.StringVar(value=self.brand_cfg["app_subtitle"]),
            "topbar_tagline": tk.StringVar(value=self.brand_cfg["topbar_tagline"]),
            "footer_signature": tk.StringVar(value=self.brand_cfg["footer_signature"]),
        }

        text_specs = [
            ("Nombre de marca", "brand_name", "Ej. Mi Estudio"),
            ("Subtítulo de aplicación", "app_subtitle", "Ej. QR Studio"),
            ("Descripción en barra superior", "topbar_tagline", "Ej. Generador de códigos QR"),
            ("Firma editorial al pie", "footer_signature", "Ej. Tu Nombre · Tu Marca"),
        ]
        for label_txt, key, ph in text_specs:
            customtkinter.CTkLabel(
                body, text=label_txt, font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
            ).pack(anchor="w", padx=12, pady=(8, 3))
            customtkinter.CTkEntry(
                body,
                textvariable=self._brand_vars[key],
                placeholder_text=ph,
                height=theme.CONTROL_HEIGHT,
                corner_radius=theme.RADIUS_CONTROL,
                font=self.fonts.font("body"),
                fg_color=theme.BG_INPUT,
                border_color=theme.BORDER_STRONG,
                text_color=theme.TEXT_PRIMARY,
            ).pack(fill="x", padx=12)

        # Logotipo personalizado
        customtkinter.CTkLabel(
            body, text="Logotipo propio (barra y acceso rápido)", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).pack(anchor="w", padx=12, pady=(12, 4))

        logo_row = customtkinter.CTkFrame(
            body,
            fg_color=theme.BG_CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        logo_row.pack(fill="x", padx=12, pady=(0, 8))

        self.brand_logo_thumb_lbl = customtkinter.CTkLabel(logo_row, text="", width=40, height=40)
        self.brand_logo_thumb_lbl.pack(side="left", padx=(10, 8), pady=8)

        self.brand_logo_name_lbl = customtkinter.CTkLabel(
            logo_row, text="", font=self.fonts.font("caption"), text_color=theme.TEXT_PRIMARY
        )
        self.brand_logo_name_lbl.pack(side="left", fill="x", expand=True)

        customtkinter.CTkButton(
            logo_row,
            text="Subir logo",
            font=self.fonts.font("label"),
            width=92,
            height=30,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._choose_custom_brand_logo,
        ).pack(side="left", padx=(4, 4), pady=8)

        self.brand_clear_logo_btn = customtkinter.CTkButton(
            logo_row,
            text="Quitar",
            font=self.fonts.font("label"),
            width=72,
            height=30,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.CRIMSON,
            hover_color=theme.CRIMSON_HOVER,
            text_color=theme.TEXT_ON_ACCENT,
            command=self._clear_draft_brand_logo,
        )
        self.brand_clear_logo_btn.pack(side="left", padx=(0, 10), pady=8)
        self._refresh_brand_logo_preview()

        # Colores de acento y secundario
        color_row = customtkinter.CTkFrame(body, fg_color="transparent")
        color_row.pack(fill="x", padx=12, pady=(6, 4))
        color_row.grid_columnconfigure((0, 1), weight=1)

        customtkinter.CTkLabel(
            color_row, text="Color de acento", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=(0, 4))
        customtkinter.CTkLabel(
            color_row, text="Color secundario", font=self.fonts.font("label"), text_color=theme.TEXT_SECONDARY
        ).grid(row=0, column=1, sticky="w", padx=(6, 0), pady=(0, 4))

        self.brand_accent_btn = customtkinter.CTkButton(
            color_row,
            text=self._brand_draft_accent.upper(),
            font=self.fonts.font("mono_bold"),
            height=38,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self._brand_draft_accent,
            hover_color=self._brand_draft_accent,
            text_color=theme.readable_text_on(self._brand_draft_accent),
            command=lambda: self._pick_brand_color("accent"),
        )
        self.brand_accent_btn.grid(row=1, column=0, sticky="ew", padx=(0, 6))

        self.brand_secondary_btn = customtkinter.CTkButton(
            color_row,
            text=self._brand_draft_secondary.upper(),
            font=self.fonts.font("mono_bold"),
            height=38,
            corner_radius=theme.RADIUS_CONTROL,
            border_width=1,
            border_color=theme.BORDER_STRONG,
            fg_color=self._brand_draft_secondary,
            hover_color=self._brand_draft_secondary,
            text_color=theme.readable_text_on(self._brand_draft_secondary),
            command=lambda: self._pick_brand_color("secondary"),
        )
        self.brand_secondary_btn.grid(row=1, column=1, sticky="ew", padx=(6, 0))

        self.brand_wcag_lbl = customtkinter.CTkLabel(
            body,
            text="",
            font=self.fonts.font("caption"),
            text_color=theme.TEXT_SECONDARY,
        )
        self.brand_wcag_lbl.pack(anchor="w", padx=12, pady=(4, 10))
        self._update_brand_wcag_label()

        # Acciones del modal
        foot = customtkinter.CTkFrame(win, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(0, 14))

        customtkinter.CTkButton(
            foot,
            text="Restablecer a NightRaven",
            image=self.icons.get("reset", "surface", 14),
            compound="left",
            font=self.fonts.font("label"),
            height=36,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.BG_CONTROL,
            hover_color=theme.BG_CONTROL_HOVER,
            text_color=theme.TEXT_PRIMARY,
            command=self._reset_brand_override,
        ).pack(side="left")

        customtkinter.CTkButton(
            foot,
            text="Guardar marca",
            image=self.icons.get("check", "accent", 14),
            compound="left",
            font=self.fonts.font("body_bold"),
            height=36,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=self._accent_color(),
            hover_color=self._accent_hover(),
            text_color=theme.TEXT_ON_ACCENT,
            command=self._save_brand_override,
        ).pack(side="right")

    def _refresh_brand_logo_preview(self):
        if not hasattr(self, "brand_logo_thumb_lbl") or not self.brand_logo_thumb_lbl.winfo_exists():
            return
        src = self._brand_draft_logo_src
        has_custom = bool(src and os.path.isfile(src))
        if has_custom:
            try:
                im = Image.open(src).convert("RGBA")
                self._brand_preview_ctk = customtkinter.CTkImage(light_image=im, dark_image=im, size=(34, 34))
                self.brand_logo_thumb_lbl.configure(image=self._brand_preview_ctk)
                short = os.path.basename(src)
                if len(short) > 22:
                    short = short[:19] + "..."
                self.brand_logo_name_lbl.configure(text=short, text_color=theme.TEXT_PRIMARY)
            except Exception:
                has_custom = False
        if not has_custom:
            fallback = self._load_brand_mark_ctk(size=(34, 34))
            self.brand_logo_thumb_lbl.configure(image=fallback)
            self.brand_logo_name_lbl.configure(
                text=f"Usando logotipo base ({self.base_brand['brand_name']})",
                text_color=theme.TEXT_MUTED,
            )
        self.brand_clear_logo_btn.configure(
            state="normal" if has_custom else "disabled",
            fg_color=theme.CRIMSON if has_custom else theme.BG_CONTROL,
            text_color=theme.TEXT_ON_ACCENT if has_custom else theme.TEXT_DISABLED,
        )

    def _choose_custom_brand_logo(self):
        path = filedialog.askopenfilename(
            title="Selecciona el logotipo de tu marca",
            filetypes=[("Imágenes compatibles", "*.png *.jpg *.jpeg *.webp")],
        )
        if not path:
            return
        try:
            with Image.open(path) as im:
                im.verify()
        except Exception:
            self._show_toast("El logotipo seleccionado no es válido.", level="error")
            return
        self._brand_draft_logo_src = path
        self._refresh_brand_logo_preview()

    def _clear_draft_brand_logo(self):
        self._brand_draft_logo_src = None
        self._refresh_brand_logo_preview()

    def _pick_brand_color(self, target: str):
        cur = self._brand_draft_accent if target == "accent" else self._brand_draft_secondary
        picked = colorchooser.askcolor(color=cur, title="Selecciona un color de marca")
        if picked and picked[1]:
            hex_c = picked[1].upper()
            if target == "accent":
                self._brand_draft_accent = hex_c
                self.brand_accent_btn.configure(
                    text=hex_c,
                    fg_color=hex_c,
                    hover_color=hex_c,
                    text_color=theme.readable_text_on(hex_c),
                )
                self._update_brand_wcag_label()
            else:
                self._brand_draft_secondary = hex_c
                self.brand_secondary_btn.configure(
                    text=hex_c,
                    fg_color=hex_c,
                    hover_color=hex_c,
                    text_color=theme.readable_text_on(hex_c),
                )

    def _update_brand_wcag_label(self):
        if not hasattr(self, "brand_wcag_lbl") or not self.brand_wcag_lbl.winfo_exists():
            return
        ratio = theme.contrast_ratio_hex(self._brand_draft_accent, theme.PAPER)
        ok, _err = brand.validate_brand_accent(self._brand_draft_accent)
        if ok:
            self.brand_wcag_lbl.configure(
                text=f"Contraste sobre texto blanco: {ratio:.1f}:1 · WCAG AA válido",
                text_color=theme.STATUS_OK_TEXT,
            )
        else:
            self.brand_wcag_lbl.configure(
                text=f"Contraste insuficiente: {ratio:.1f}:1 (mínimo requerido: 4.5:1)",
                text_color=(theme.CRIMSON, "#FCA5A5"),
            )

    def _save_brand_override(self):
        ok, err = brand.validate_brand_accent(self._brand_draft_accent)
        if not ok:
            self._show_toast(err, level="error")
            return

        src_logo = self._brand_draft_logo_src
        persisted_logo = None
        existing_custom_path = os.path.join(self.storage.base_dir, "custom_brand_logo.png")
        if src_logo and os.path.isfile(src_logo):
            if os.path.abspath(src_logo) == os.path.abspath(existing_custom_path):
                persisted_logo = existing_custom_path
            else:
                try:
                    persisted_logo = self.storage.save_custom_brand_logo(src_logo)
                except Exception:
                    self._show_toast("No se pudo guardar el logotipo personalizado.", level="error")
                    return
        else:
            self.storage.clear_custom_brand_logo()

        ov = {
            "brand_name": self._brand_vars["brand_name"].get().strip() or self.base_brand["brand_name"],
            "app_subtitle": self._brand_vars["app_subtitle"].get().strip() or self.base_brand["app_subtitle"],
            "topbar_tagline": self._brand_vars["topbar_tagline"].get().strip() or self.base_brand["topbar_tagline"],
            "footer_signature": (
                self._brand_vars["footer_signature"].get().strip() or self.base_brand["footer_signature"]
            ),
            "accent_color": self._brand_draft_accent.upper(),
            "secondary_color": self._brand_draft_secondary.upper(),
        }
        if persisted_logo:
            ov["custom_logo_path"] = persisted_logo

        self.brand_override = ov
        self._apply_brand_identity(rerender=True)
        self._save_current_settings()
        if self.brand_window is not None and self.brand_window.winfo_exists():
            self.brand_window.destroy()
            self.brand_window = None
        self._show_toast(f"Marca '{self.brand_cfg['brand_name']}' aplicada.", level="ok")

    def _reset_brand_override(self):
        self.brand_override = {}
        self.storage.clear_custom_brand_logo()
        self._apply_brand_identity(rerender=True)
        self._save_current_settings()
        if self.brand_window is not None and self.brand_window.winfo_exists():
            self.brand_window.destroy()
            self.brand_window = None
        self._show_toast("Identidad restablecida a NightRaven.", level="info")

    def _open_history_window(self):
        if self.history_window is not None and self.history_window.winfo_exists():
            self.history_window.lift()
            self.history_window.focus()
            self._refresh_history_list()
            return

        win = customtkinter.CTkToplevel(self)
        win.title(f"Historial reciente · {self.brand_cfg['window_title']}")
        win.geometry("560x520")
        win.minsize(460, 380)
        win.configure(fg_color=theme.BG_APP)
        self.history_window = win

        hdr = customtkinter.CTkFrame(win, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 8))
        customtkinter.CTkLabel(
            hdr,
            text="Historial reciente",
            font=self.fonts.font("subtitle"),
            text_color=theme.TEXT_PRIMARY,
        ).pack(side="left")
        self.history_count_lbl = customtkinter.CTkLabel(
            hdr,
            text="0 elementos",
            font=self.fonts.font("mono"),
            text_color=theme.TEXT_MUTED,
        )
        self.history_count_lbl.pack(side="right")

        self.history_search_entry = customtkinter.CTkEntry(
            win,
            placeholder_text="Buscar por tipo o contenido...",
            height=theme.CONTROL_HEIGHT,
            corner_radius=theme.RADIUS_CONTROL,
            font=self.fonts.font("body"),
            fg_color=theme.BG_INPUT,
            border_color=theme.BORDER_STRONG,
            text_color=theme.TEXT_PRIMARY,
        )
        self.history_search_entry.pack(fill="x", padx=16, pady=(0, 10))
        self.history_search_entry.bind("<KeyRelease>", lambda _e: self._refresh_history_list())

        self.history_scroll = customtkinter.CTkScrollableFrame(
            win,
            fg_color=theme.BG_PANEL,
            corner_radius=theme.RADIUS_PANEL,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        self.history_scroll.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        foot = customtkinter.CTkFrame(win, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(0, 14))
        self.history_clear_btn = customtkinter.CTkButton(
            foot,
            text="Limpiar historial",
            image=self.icons.get("trash", "accent", 14),
            compound="left",
            font=self.fonts.font("label"),
            height=34,
            corner_radius=theme.RADIUS_CONTROL,
            fg_color=theme.CRIMSON,
            hover_color=theme.CRIMSON_HOVER,
            text_color=theme.TEXT_ON_ACCENT,
            command=self._clear_history_action,
        )
        self.history_clear_btn.pack(side="right")

        self._refresh_history_list()

    def _refresh_history_list(self):
        if self.history_window is None or not self.history_window.winfo_exists():
            return
        for child in self.history_scroll.winfo_children():
            child.destroy()

        query = self.history_search_entry.get().strip()
        items = self.storage.list_history(query=query)
        total = len(self.storage.list_history())
        self.history_count_lbl.configure(text=f"{total} elemento{'s' if total != 1 else ''}")
        self.history_clear_btn.configure(
            state="normal" if total > 0 else "disabled",
            fg_color=theme.CRIMSON if total > 0 else theme.BG_CONTROL,
            text_color=theme.TEXT_ON_ACCENT if total > 0 else theme.TEXT_DISABLED,
        )

        if not items:
            msg = (
                "No hay coincidencias con la búsqueda."
                if query
                else "Aún no hay códigos guardados en tu historial. Copia o exporta un QR para registrarlo."
            )
            customtkinter.CTkLabel(
                self.history_scroll,
                text=msg,
                font=self.fonts.font("caption"),
                text_color=theme.TEXT_MUTED,
                wraplength=420,
                justify="center",
            ).pack(pady=36, padx=20)
            return

        for entry in items:
            card = customtkinter.CTkFrame(
                self.history_scroll,
                fg_color=theme.BG_CARD,
                corner_radius=theme.RADIUS_CARD,
                border_width=1,
                border_color=theme.BORDER_SUBTLE,
            )
            card.pack(fill="x", padx=6, pady=4)
            card.grid_columnconfigure(0, weight=1)

            meta_row = customtkinter.CTkFrame(card, fg_color="transparent")
            meta_row.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=(8, 2))
            customtkinter.CTkLabel(
                meta_row,
                text=entry.get("payload_type", "URL"),
                font=self.fonts.font("mono_bold"),
                text_color=theme.TEXT_ACCENT,
            ).pack(side="left")
            customtkinter.CTkLabel(
                meta_row,
                text=entry.get("timestamp", ""),
                font=self.fonts.font("mono"),
                text_color=theme.TEXT_MUTED,
            ).pack(side="right")

            customtkinter.CTkLabel(
                card,
                text=entry.get("summary", ""),
                font=self.fonts.font("body"),
                text_color=theme.TEXT_PRIMARY,
                anchor="w",
                wraplength=340,
                justify="left",
            ).grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))

            btn_box = customtkinter.CTkFrame(card, fg_color="transparent")
            btn_box.grid(row=1, column=1, sticky="e", padx=(4, 10), pady=(0, 8))
            eid = entry["id"]
            customtkinter.CTkButton(
                btn_box,
                text="Cargar",
                font=self.fonts.font("label"),
                width=74,
                height=30,
                corner_radius=theme.RADIUS_CONTROL,
                fg_color=self._accent_color(),
                hover_color=self._accent_hover(),
                text_color=theme.TEXT_ON_ACCENT,
                command=lambda item=entry: self._load_history_item(item),
            ).pack(side="left", padx=(0, 4))
            customtkinter.CTkButton(
                btn_box,
                text="",
                image=self.icons.get("trash", "surface", 14),
                width=30,
                height=30,
                corner_radius=theme.RADIUS_CONTROL,
                fg_color=theme.BG_CONTROL,
                hover_color=theme.CRIMSON,
                command=lambda item_id=eid: self._delete_history_item(item_id),
            ).pack(side="left")

    def _load_history_item(self, entry: dict):
        self._apply_design_snapshot(entry.get("design", {}))
        self._apply_form_data(entry.get("payload_type", "URL"), entry.get("form_data", {}))
        self._save_current_settings()
        self._show_toast("Elemento del historial restaurado.", level="ok")

    def _delete_history_item(self, entry_id: str):
        if self.storage.delete_history_entry(entry_id):
            self._refresh_history_list()

    def _clear_history_action(self):
        self.storage.clear_history()
        self._refresh_history_list()
        self._show_toast("Historial limpiado.", level="info")

    def _reset_design_action(self):
        self._nightraven_logo_active = False
        self.logo_path = None
        self._apply_preset_theme("NightRaven")
        self.module_scale.set(1.0)
        self.mod_scale_val_lbl.configure(text="1.00×")
        self.card_corner_radius.set(0.0)
        self.card_radius_val_lbl.configure(text="0%")
        self.logo_ratio.set(0.22)
        self.logo_ratio_val_lbl.configure(text="22%")
        self.logo_background_pad.set(True)
        self.logo_background_color = theme.PAPER
        self.logo_pad_shape_label.set("Cuadrado redondeado")
        self.logo_status_lbl.configure(text="Sin logo seleccionado", text_color=theme.TEXT_MUTED)
        self.gradient_type_label.set("Sólido")
        self.module_color_end = theme.AZURE
        self.frame_style_label.set("Sin marco")
        self.frame_color = theme.AZURE
        self.frame_text.set("ESCANEA AQUÍ")
        self.use_top_heading.set(False)
        self.top_heading_text.set("Escanea aquí")
        self.top_heading_color = theme.OBSIDIAN
        self.top_heading_size.set(24)
        self.head_size_lbl.configure(text="24 pt")
        self.use_bottom_caption.set(False)
        self.bottom_caption_text.set(self.brand_cfg["default_caption"])
        self.bottom_caption_color = self._accent_color()
        self.bottom_caption_size.set(20)
        self.cap_size_lbl.configure(text="20 pt")
        self.qr_font_label.set("Inter / Sans-Serif")
        self.target_resolution.set("1200px")
        self.canvas_padding_px.set(40)
        self.pad_val_lbl.configure(text="40 px")
        self._set_error_correction("H · 30%")
        self._refresh_color_buttons()
        self._refresh_contextual_states()
        self._update_telemetry_pill()
        self._render_qr_preview()
        self._show_toast("Diseño restablecido a valores NightRaven.", level="info")

    def _upload_custom_logo(self):
        path = filedialog.askopenfilename(
            title="Selecciona un logotipo para el centro del QR",
            filetypes=[("Imágenes compatibles", "*.png *.jpg *.jpeg *.webp")],
        )
        if not path:
            return
        try:
            with Image.open(path) as test_im:
                test_im.verify()
        except Exception:
            self._show_toast("La imagen seleccionada no es válida o está dañada.", level="error")
            return
        self._nightraven_logo_active = False
        self.logo_path = path
        short_name = os.path.basename(path)
        if len(short_name) > 24:
            short_name = short_name[:21] + "..."
        self.logo_status_lbl.configure(text=short_name, text_color=theme.TEXT_PRIMARY)
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _grab_clipboard_logo_image(self) -> Image.Image | None:
        if ImageGrab is None:
            return None
        try:
            clip = ImageGrab.grabclipboard()
        except Exception:
            return None
        if isinstance(clip, Image.Image):
            return clip.convert("RGBA")
        if isinstance(clip, list):
            for candidate in clip:
                if isinstance(candidate, str) and os.path.isfile(candidate):
                    try:
                        with Image.open(candidate) as im:
                            return im.convert("RGBA")
                    except Exception:
                        continue
        return None

    def _paste_logo_from_clipboard(self):
        img = self._grab_clipboard_logo_image()
        if img is None:
            self._show_toast("No se encontró una imagen en el portapapeles.", level="warn")
            return
        os.makedirs(self.storage.base_dir, exist_ok=True)
        target_path = os.path.join(self.storage.base_dir, "clipboard_logo.png")
        tmp_path = f"{target_path}.tmp"
        img.save(tmp_path, format="PNG")
        os.replace(tmp_path, target_path)
        self._nightraven_logo_active = False
        self.logo_path = target_path
        self.logo_status_lbl.configure(text="Logo del portapapeles", text_color=theme.TEXT_PRIMARY)
        self._refresh_contextual_states()
        self._render_qr_preview()
        self._show_toast("Logo pegado desde el portapapeles.", level="ok")

    def _set_brand_logo(self, path: str, brand_key: str):
        self._nightraven_logo_active = False
        self.logo_path = path
        label = BRAND_LABELS.get(brand_key, brand_key)
        self.logo_status_lbl.configure(text=f"Icono: {label}", text_color=theme.TEXT_PRIMARY)
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _sync_nightraven_logo_variant(self):
        if not self._nightraven_logo_active:
            return
        if self.brand_cfg.get("has_custom_logo") and self.brand_cfg.get("custom_logo_path"):
            self.logo_path = self.brand_cfg["custom_logo_path"]
            return
        is_light_qr_bg = theme.readable_text_on(self.back_color) == theme.OBSIDIAN
        rel = (
            self.brand_cfg.get("logo_light_path", "media/brand/renders/nightraven-mark-light.png")
            if is_light_qr_bg
            else self.brand_cfg.get("logo_dark_path", "media/brand/renders/nightraven-mark-dark.png")
        )
        self.logo_path = get_asset_path(rel)

    def _set_nightraven_brand_logo(self):
        self._nightraven_logo_active = True
        self._sync_nightraven_logo_variant()
        self.logo_status_lbl.configure(
            text=f"Icono: {self.brand_cfg['brand_name']}", text_color=theme.TEXT_PRIMARY
        )
        self._refresh_contextual_states()
        self._render_qr_preview()

    def _remove_logo(self):
        self._nightraven_logo_active = False
        self.logo_path = None
        self.logo_status_lbl.configure(text="Sin logo seleccionado", text_color=theme.TEXT_MUTED)
        self._refresh_contextual_states()
        self._render_qr_preview()

    # -----------------------------------------------------------------
    # NOTIFICACIONES TOAST INLINE Y EXPORTACIÓN
    # -----------------------------------------------------------------
    def _show_toast(self, message: str, level: str = "info"):
        if self._toast_after_id is not None:
            self.after_cancel(self._toast_after_id)
            self._toast_after_id = None

        if level == "ok":
            bg, border, fg = theme.STATUS_OK_BG, theme.STATUS_OK_BORDER, theme.STATUS_OK_TEXT
            icon_img = self.icons.get("check", "ok", 16)
            duration = 3500
        elif level == "warn":
            bg, border, fg = theme.STATUS_WARN_BG, theme.STATUS_WARN_BORDER, theme.STATUS_WARN_TEXT
            icon_img = self.icons.get("warn", "warn", 16)
            duration = 4200
        elif level == "error":
            bg, border, fg = theme.STATUS_ERR_BG, theme.STATUS_ERR_BORDER, theme.STATUS_ERR_TEXT
            icon_img = self.icons.get("error", "accent", 16)
            duration = 5000
        else:
            bg, border, fg = theme.BG_CARD, theme.BORDER_STRONG, theme.TEXT_PRIMARY
            icon_img = self.icons.get("spark", "surface", 16)
            duration = 3200

        self.toast_frame.configure(fg_color=bg, border_color=border)
        self.toast_icon_lbl.configure(image=icon_img)
        self.toast_msg_lbl.configure(text=message, text_color=fg)
        self.toast_frame.pack(fill="x", padx=16, pady=(0, 6), before=self.actions_frame)

        self._toast_after_id = self.after(duration, self._hide_toast)

    def _hide_toast(self):
        self._toast_after_id = None
        self.toast_frame.pack_forget()

    def _parse_target_resolution(self) -> int:
        try:
            return int(self.target_resolution.get().replace("px", ""))
        except Exception:
            return 1200

    def _save_pil_to_path(self, img: Image.Image, save_path: str, fmt: str):
        if fmt == "PDF":
            qrDinamico.flatten_rgba_to_rgb(img, matte_color=theme.PAPER).save(save_path, "PDF", resolution=300.0)
        elif fmt == "JPEG":
            qrDinamico.flatten_rgba_to_rgb(img, matte_color=theme.PAPER).save(save_path, "JPEG", quality=95)
        else:
            img.save(save_path, "PNG")

    def _copy_to_clipboard_action(self):
        data_str, validation_err = self._get_current_payload_state()
        if validation_err:
            self._show_toast(validation_err, level="warn")
            return
        if not data_str:
            self._show_toast("Primero ingresa contenido para copiar el código QR.", level="warn")
            return
        try:
            res_px = self._parse_target_resolution()
            full_img = qrDinamico.makeQRDinamico(data=data_str, **self._build_render_kwargs(res_px))
            if qrDinamico.copy_image_to_clipboard(full_img):
                self._record_history()
                self._save_current_settings()
                self._show_toast(f"Código QR ({res_px}px) copiado al portapapeles.", level="ok")
            else:
                self._show_toast("No se pudo copiar la imagen al portapapeles.", level="error")
        except Exception as exc:
            self._show_toast(f"Error al copiar: {exc}", level="error")

    def _verify_scan_action(self):
        data_str, validation_err = self._get_current_payload_state()
        if validation_err:
            self._show_toast(validation_err, level="warn")
            return
        if not data_str:
            self._show_toast("Primero ingresa contenido para probar el escaneo.", level="warn")
            return
        try:
            test_img = qrDinamico.makeQRDinamico(data=data_str, **self._build_render_kwargs(600))
            report = verifier.verify_qr_image(test_img, expected_data=data_str)
            if not report["available"]:
                self._show_toast(report["message"], level="warn")
            elif report["matches"]:
                self._show_toast(report["message"], level="ok")
            elif report["decoded"]:
                self._show_toast(report["message"], level="warn")
            else:
                self._show_toast(report["message"], level="error")
        except Exception as exc:
            self._show_toast(f"No se pudo verificar el escaneo: {exc}", level="error")

    def _cancel_bulk_export(self):
        if self._bulk_cancel_event is not None:
            self._bulk_cancel_event.set()
            self.bulk_cancel_btn.configure(state="disabled")
            self.bulk_progress_lbl.configure(text="Cancelando lote...")

    def _on_close(self):
        self._save_current_settings()
        if self._bulk_cancel_event is not None:
            self._bulk_cancel_event.set()
        if self._bulk_poll_after_id is not None:
            self.after_cancel(self._bulk_poll_after_id)
            self._bulk_poll_after_id = None
        if self.history_window is not None and self.history_window.winfo_exists():
            self.history_window.destroy()
        self.destroy()

    def _start_bulk_export_thread(self, entries: list[tuple[str | None, str]], dir_path: str, fmt: str):
        self._bulk_running = True
        self._bulk_cancel_event = threading.Event()
        self._bulk_queue = queue.Queue()
        total = len(entries)
        self.bulk_progress_bar.set(0)
        self.bulk_progress_lbl.configure(text=f"Exportando 0 / {total}...")
        self.bulk_cancel_btn.configure(state="normal")
        self.bulk_progress_frame.pack(fill="x", padx=16, pady=(0, 6), before=self.actions_frame)
        self._refresh_contextual_states()

        res_px = self._parse_target_resolution()
        render_kwargs = self._build_render_kwargs(res_px)
        svg_kwargs = self._build_render_kwargs(None)
        cancel_ev = self._bulk_cancel_event
        msg_queue = self._bulk_queue

        def on_progress(done: int, tot: int, _fname: str):
            msg_queue.put(("progress", done, tot))

        def _worker():
            try:
                summary = bulk_export.run_bulk_export(
                    entries=entries,
                    dir_path=dir_path,
                    fmt=fmt,
                    render_kwargs=render_kwargs,
                    svg_kwargs=svg_kwargs,
                    cancel_event=cancel_ev,
                    on_progress=on_progress,
                )
                msg_queue.put(("done", summary))
            except Exception as exc:
                msg_queue.put(("error", str(exc)))

        self._bulk_thread = threading.Thread(target=_worker, daemon=True)
        self._bulk_thread.start()
        self._poll_bulk_queue(dir_path, fmt)

    def _poll_bulk_queue(self, dir_path: str, fmt: str):
        self._bulk_poll_after_id = None
        if not self.winfo_exists() or self._bulk_queue is None:
            return

        finished = False
        while True:
            try:
                msg = self._bulk_queue.get_nowait()
            except queue.Empty:
                break

            kind = msg[0]
            if kind == "progress":
                done, tot = msg[1], msg[2]
                self.bulk_progress_bar.set(done / float(tot) if tot else 1.0)
                self.bulk_progress_lbl.configure(text=f"Exportando {done} / {tot}...")
            elif kind == "done":
                self._on_bulk_finished(msg[1], dir_path, fmt)
                finished = True
            elif kind == "error":
                self._on_bulk_error(msg[1])
                finished = True

        if not finished and self._bulk_running:
            self._bulk_poll_after_id = self.after(40, lambda: self._poll_bulk_queue(dir_path, fmt))

    def _on_bulk_finished(self, summary: dict, dir_path: str, fmt: str):
        self._bulk_running = False
        self._bulk_cancel_event = None
        if self.bulk_progress_frame.winfo_ismapped():
            self.bulk_progress_frame.pack_forget()
        self._refresh_contextual_states()
        exported = summary["exported"]
        total = summary["total"]
        if summary["cancelled"]:
            self._show_toast(
                f"Lote cancelado ({exported} de {total} archivos {fmt} guardados).",
                level="warn",
            )
        else:
            self._record_history(summary_override=f"Lote de {exported} QRs ({fmt})")
            self._save_current_settings()
            self._show_toast(
                f"Lote de {exported} códigos QR ({fmt}) guardado en {os.path.basename(dir_path)}.",
                level="ok",
            )

    def _on_bulk_error(self, error_msg: str):
        self._bulk_running = False
        self._bulk_cancel_event = None
        if self.bulk_progress_frame.winfo_ismapped():
            self.bulk_progress_frame.pack_forget()
        self._refresh_contextual_states()
        self._show_toast(f"Error al exportar el lote: {error_msg}", level="error")

    def _save_qr_action(self):
        fmt = self.export_format.get().upper()

        if self.current_payload_type == "Bulk":
            if self._bulk_running:
                self._show_toast("Ya hay una exportación por lotes en curso.", level="warn")
                return
            entries = self._get_bulk_entries()
            if not entries:
                self._show_toast("Agrega al menos una línea válida antes de exportar el lote.", level="warn")
                return
            dir_path = filedialog.askdirectory(title="Selecciona la carpeta para exportar el lote de QRs")
            if not dir_path:
                return
            self._start_bulk_export_thread(entries, dir_path, fmt)
            return

        data_str, validation_err = self._get_current_payload_state()
        if validation_err:
            self._show_toast(validation_err, level="warn")
            return
        if not data_str:
            self._show_toast("Primero ingresa contenido para guardar el código QR.", level="warn")
            return

        ext_map = {"PNG": ".png", "JPEG": ".jpg", "SVG": ".svg", "PDF": ".pdf"}
        ext = ext_map.get(fmt, ".png")
        save_path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[(f"Archivo {fmt}", f"*{ext}"), ("Todos los archivos", "*.*")],
            title=f"Guardar código QR en formato {fmt}",
        )
        if not save_path:
            return

        try:
            if fmt == "SVG":
                ok = qrDinamico.save_qr_as_svg(data_str, save_path, **self._build_render_kwargs(None))
                if not ok:
                    raise RuntimeError("No se pudo generar el archivo SVG.")
            else:
                res_px = self._parse_target_resolution()
                full_img = qrDinamico.makeQRDinamico(data=data_str, **self._build_render_kwargs(res_px))
                self._save_pil_to_path(full_img, save_path, fmt)
            self._record_history()
            self._save_current_settings()
            self._show_toast(f"Guardado en {os.path.basename(save_path)}", level="ok")
        except Exception as exc:
            self._show_toast(f"No se pudo guardar el archivo: {exc}", level="error")


if __name__ == "__main__":
    app = QRStudioApp()
    app.mainloop()
