# NightRaven · QR Studio

Generador avanzado de códigos QR con interfaz gráfica de escritorio en Python (`CustomTkinter`, `Pillow` y `qrcode`), diseñado bajo el sistema visual normativo **NightRaven v1.0** con soporte para **tema Oscuro (Obsidian)** y **tema Claro (Off-White)**.

Autor: **Erick David Mejía Pérez · NightRaven**

---

## Características Principales

- **12 Tipos de Contenido (Payloads):**
  - **URL**: Sitios web con protocolo `http`/`https` normalizado.
  - **WhatsApp**: Enlace directo `wa.me/<número>?text=<mensaje>`.
  - **Wi-Fi**: Red escaneable (`WPA / WPA2`, `WEP`, `Sin clave`) y soporte para red oculta.
  - **vCard 3.0**: Ficha de contacto digital (Nombre, Apellido, Organización, Teléfono, Correo y Sitio web).
  - **Correo**: `mailto:` con destinatario, asunto y mensaje.
  - **SMS**: `smsto:` con número y mensaje.
  - **Teléfono**: Marcado directo `tel:`.
  - **Ubicación (Geo)**: Coordenadas geográficas `geo:lat,lng` con validación de rango.
  - **Texto libre**: Texto plano o notas.
  - **Evento (vCalendar)**: Formato RFC 5545 (`BEGIN:VCALENDAR`) con título, ubicación, inicio y fin.
  - **Bitcoin**: Dirección wallet, monto en BTC y etiqueta opcional.
  - **Masivo (Lote)**: Importación desde `.txt` / `.csv` y exportación por lotes con el diseño actual aplicado.

- **Estudio de Diseño organizado en 4 pestañas:**
  - **Estilo**: Presets rápidos (incluido *NightRaven*), 14 formas de módulos, marcos y centros de ojos independientes (incluyendo *Corazón*), escala de módulo y radio de tarjeta con lectura numérica en vivo.
  - **Colores**: Selectores con código hex en `JetBrains Mono`, contraste automático de etiquetas, intercambio rápido módulos/fondo y paleta normativa NightRaven.
  - **Logo**: Carga de imagen (`PNG`, `JPG`, `WEBP`), galería de iconos rápidos, fondo protector configurable y proporción ajustable.
  - **Texto y Salida**: Encabezado superior, leyenda inferior (autoajustados para evitar desbordamientos), tipografía, resolución (`300px` a `2400px`), margen exterior y nivel de corrección de errores (`L`, `M`, `Q`, `H`).

- **UX, Accesibilidad y Exportación:**
  - Conmutador instantáneo **Tema Oscuro (Obsidian `#111827`) / Tema Claro (`#F8FAFC`)**.
  - Validación de contraste **WCAG 2.1** en tiempo real en 3 niveles (Óptimo `≥ 7.0:1`, Aceptable `≥ 4.5:1`, Bajo contraste `< 4.5:1`).
  - Notificaciones **toast inline** no bloqueantes y atajos de teclado (`Cmd/Ctrl + S` para guardar, `Cmd/Ctrl + Shift + C` para copiar).
  - Exportación individual y masiva en **PNG**, **SVG**, **PDF** y **JPEG**, además de copia directa al portapapeles en macOS y Windows.

---

## Requisitos, Ejecución y Pruebas

### Usando `uv` (Recomendado)

```bash
git clone https://github.com/nightRaven77/QR-Generator.git
cd QR-Generator
uv run main.py
```

### Usando `pip` estándar

```bash
pip install customtkinter pillow qrcode pyinstaller
python main.py
```

### Linter y Suite de Pruebas

```bash
uv run ruff check main.py qrDinamico.py payloads.py build_exe.py theme.py icons.py tests
uv run python -m unittest discover -s tests -v
```

---

## Compilación de Ejecutable

```bash
uv run build_exe.py
```

El ejecutable se genera en `dist/` junto con los recursos de `media/` (incluyendo `media/brand/` y `media/favicon.ico`).

---

## Estructura del Proyecto

```text
QR-Generator/
├── media/
│   ├── brand/           # Originales, variantes y renders PNG NightRaven
│   ├── brands/          # Iconos rápidos de marcas para QR
│   └── favicon.ico      # Favicon multi-resolución generado desde el mark oficial
├── tests/               # Pruebas unitarias de payloads, motor QR y cumplimiento de marca
├── theme.py             # Tokens de color, tipografía y mapas de traducción NightRaven
├── icons.py             # Iconografía geométrica monocroma renderizada con Pillow
├── payloads.py          # Formateadores y validadores para los 12 tipos de QR
├── qrDinamico.py        # Motor de renderizado visual, análisis WCAG y exportación
├── main.py              # Interfaz gráfica principal (CustomTkinter)
├── build_exe.py         # Script de empaquetado PyInstaller
└── pyproject.toml       # Dependencias y metadatos del proyecto
```
