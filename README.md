# NightRaven · QR Studio

Generador profesional de códigos QR con interfaz gráfica de escritorio en Python (`CustomTkinter`, `Pillow`, `qrcode` y `zxing-cpp`), diseñado bajo el sistema visual normativo **NightRaven v1.0** con soporte para **tema Oscuro (Obsidian)**, **tema Claro (Off-White)** e identidad personalizable de marca.

Autor: **Erick David Mejía Pérez · NightRaven**

---

## Características Principales

- **12 Tipos de Contenido (Payloads) con Validación Preventiva en Tiempo Real:**
  - **URL**: Sitios web con protocolo `http`/`https` normalizado y validación de dominio.
  - **WhatsApp**: Enlace directo `wa.me/<número>?text=<mensaje>`.
  - **Wi-Fi**: Red escaneable (`WPA / WPA2`, `WEP`, `Sin clave`), red oculta y validación de longitud de contraseña.
  - **vCard 3.0**: Ficha de contacto digital (Nombre, Apellido, Organización, Teléfono, Correo y Sitio web).
  - **Correo**: `mailto:` con destinatario validado, asunto y mensaje.
  - **SMS**: `smsto:` con número y mensaje.
  - **Teléfono**: Marcado directo `tel:`.
  - **Ubicación (Geo)**: Coordenadas geográficas `geo:lat,lng` con validación de rango.
  - **Texto libre**: Texto plano o notas.
  - **Evento (vCalendar)**: Formato RFC 5545 (`BEGIN:VCALENDAR`) con validación de fechas ISO y orden inicio/fin.
  - **Bitcoin**: Dirección wallet (Base58 / Bech32), monto BTC positivo y etiqueta opcional.
  - **Masivo (Lote)**: Importación desde `.txt` / `.csv` (1 o 2 columnas para etiqueta y contenido) y exportación asíncrona con progreso, cancelación y nombres únicos.

- **Estudio de Diseño organizado en 4 pestañas:**
  - **Estilo**: Presets rápidos (incluido *NightRaven*), presets personalizados (**Mis presets**), 14 formas de módulos, marcos y centros de ojos independientes (incluyendo *Corazón*), escala de módulo y radio de tarjeta con lectura numérica en vivo.
  - **Colores**: Selectores con código hex en `JetBrains Mono`, degradados en módulos (lineal horizontal/vertical, diagonal y radial) con contraste en peor caso, intercambio rápido módulos/fondo y paleta de marca activa.
  - **Logo**: Carga de imagen (`PNG`, `JPG`, `WEBP`), pegado directo desde portapapeles (**Pegar logo**), iconos rápidos `512×512`, fondo protector cuadrado redondeado o circular con proporción ajustable.
  - **Texto y Salida**: Encabezado superior, leyenda inferior, marcos decorativos (*Tarjeta minimal*, *Etiqueta inferior/superior*), tipografía con fuentes oficiales **Inter** (`SIL OFL`), resolución (`300px` a `2400px`), margen exterior y corrección de errores (`L`, `M`, `Q`, `H`).

- **UX, Verificación, Persistencia y Rebranding:**
  - Conmutador instantáneo **Tema Oscuro (Obsidian `#111827`) / Tema Claro (`#F8FAFC`)**.
  - Validación de contraste **WCAG 2.1** en tiempo real (Óptimo `≥ 7.0:1`, Aceptable `≥ 4.5:1`, Bajo contraste `< 4.5:1`) + prueba real de lectura QR con `zxing-cpp` (**Probar escaneo**).
  - Persistencia local atómica (`settings.json`, `custom_presets.json`, `history.json`) e **Historial** reciente buscable.
  - **Sistema híbrido de marca**: archivo base [`brand.json`](brand.json) para compilaciones/forks + modal **"Personalizar marca"** dentro de la app con logotipo propio, validación de contraste WCAG AA del color de acento y restablecimiento en 1 clic a NightRaven.
  - Exportación individual y masiva en **PNG** (supersampling 2×), **SVG** 100% vectorial (con logo NightRaven vectorial puro sin rasterización), **PDF** y **JPEG**, además de copia sin pérdida al portapapeles en macOS y Windows.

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
pip install customtkinter pillow qrcode pyinstaller zxing-cpp
python main.py
```

### Linter y Suite de Pruebas

```bash
uv run ruff check main.py qrDinamico.py payloads.py build_exe.py theme.py icons.py verifier.py bulk_export.py storage.py brand.py tests
uv run python -m unittest discover -s tests -v
```

---

## Compilación de Ejecutable

```bash
uv run build_exe.py
```

El ejecutable se genera en `dist/` junto con los recursos de `media/` (incluyendo `media/brand/`, `media/fonts/`, `media/favicon.ico`, `media/app-icon.icns`) y `brand.json`.

---

## Estructura del Proyecto

```text
QR-Generator/
├── brand.json           # Configuración base de identidad y metadatos de compilación
├── brand.py             # Resolución híbrida de marca y validación WCAG AA de acentos
├── main.py              # Interfaz gráfica principal (CustomTkinter)
├── qrDinamico.py        # Motor de renderizado 2×, degradados, marcos y SVG vectorial puro
├── payloads.py          # Formateadores y validadores preventivos para los 12 tipos de QR
├── verifier.py          # Verificación real de decodificación QR mediante zxing-cpp
├── bulk_export.py       # Motor de importación TXT/CSV y exportación masiva asíncrona
├── storage.py           # Persistencia local atómica (preferencias, presets e historial)
├── theme.py             # Tokens de color, tipografía y mapas de traducción NightRaven
├── icons.py             # Iconografía geométrica monocroma renderizada con Pillow
├── build_exe.py         # Script de empaquetado PyInstaller y firma macOS/Windows
├── media/
│   ├── brand/           # Originales SVG, variantes y renders PNG NightRaven
│   ├── brands/          # Iconos rápidos de marcas (512×512 RGBA)
│   ├── fonts/           # Fuentes oficiales Inter (SIL OFL + OFL.txt)
│   ├── app-icon.icns    # Icono nativo macOS multi-resolución
│   ├── app-icon.png     # Icono maestro 1024×1024 RGBA
│   └── favicon.ico      # Favicon Windows/Tkinter multi-resolución
├── tests/               # Suite de pruebas unitarias, WCAG, escaneo y persistencia
└── pyproject.toml       # Dependencias y metadatos del proyecto
```
