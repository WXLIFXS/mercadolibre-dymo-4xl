# Guías PDF → etiqueta térmica 4 × 6

Aplicación libre para convertir la primera página de una guía PDF a **4 × 6 pulgadas (aprox. 102 × 152 mm)**, revisar el recorte y mandar una sola copia a la cola elegida. Nació para las guías de Mercado Libre y la DYMO LabelWriter 4XL. No se conecta a tiendas, no necesita contraseña ni envía archivos por Internet.

## Cómo funciona

1. Abre o arrastra el PDF. Si ya mide 4 × 6, la aplicación toma la página completa. Si la guía ocupa parte de una hoja carta o A4, busca un marco vectorial y muestra el rectángulo rojo.
2. Comprueba que el recorte incluya la etiqueta completa, especialmente el código de barras. Cuando el PDF no tenga un marco reconocible, ajusta izquierda, arriba, ancho y alto. Puedes desmarcar **Forzar llenado 4x6** para no deformar el contenido.
3. Selecciona la cola térmica en **Impresora** y pulsa **Imprimir etiqueta**. **Actualizar impresoras** vuelve a consultar las colas instaladas. Solo se elige automáticamente cuando hay una sola DYMO 4XL; para Zebra u otra marca la selección es explícita. Si la cola no anuncia un tamaño vertical 4 × 6 compatible, la aplicación no manda el trabajo.

La detección no es OCR ni reconoce tiendas, barcodes o etiquetas por contenido. Con PDFs de Amazon o marketplaces distintos, en especial si no tienen marco vectorial, usa el ajuste manual y la vista previa. La impresión automática _al soltar_ está apagada al iniciar y no se activa cuando no hay detección. No vigila la carpeta de Descargas.

## Instalar y ejecutar

- [Descargar código fuente ZIP](https://github.com/WXLIFXS/mercadolibre-dymo-4xl/archive/refs/heads/main.zip), o clonar el repositorio.
- Instalar Python 3.12 con Tcl/Tk (comprueba con `python -m tkinter`).
- Instalar el controlador de tu modelo: [centro oficial DYMO](https://www.dymo.com/user-guide.html), [controladores oficiales Zebra ZD421 para Windows](https://www.zebra.com/la/es/support-downloads/printers/desktop/zd421.html), [guía Zebra para macOS con CUPS](https://support.zebra.com/article/000012134). Los controladores no están incluidos.

### macOS nativo (DYMO Seguro, compatible con Dot)

La versión opcional [macos/native](macos/native/) usa Swift, AppKit y PDFKit: sus botones y el selector de archivos son controles nativos de accesibilidad, utilizables manualmente o por asistentes de escritorio como **ChatGPT Dot**. No necesita dar acceso adicional a tus cuentas ni instalar un servicio remoto. La versión inicial de Tk sigue disponible.

- Abrir **Seleccionar PDF**, elegir la guía y revisar la vista previa de una única etiqueta; pulsar **Imprimir etiqueta (1 copia)**. No se envía nada al abrir un PDF. El modo automático al soltar está apagado al iniciar.
- Usa el perfil nativo de la **DYMO LabelWriter 4XL, 1744907 4 in × 6 in**, no el tamaño personalizado. Comprueba que el PPD coincida y genera una sola página con los márgenes de ese controlador. Antes de habilitar impresión verifica con el filtro CUPS que salga un único raster no blanco a 300 dpi (1200 × 1800). Envía una sola copia, sin hojas separadoras ni papel continuo.
- Guarda localmente una huella visual del documento y bloquea un segundo envío, incluso al recortar de nuevo o ante un estado incierto. Requiere que la cola esté libre. No reintentes automáticamente si la cola no confirma.
- Validado físicamente con una LabelWriter 4XL en una Mac con Apple Silicon: dos guías reales distintas, una etiqueta por guía, sin hojas extra. No hay garantía de una impresora mal calibrada o con otro papel.

Instala el controlador oficial de DYMO, las herramientas de desarrollo de Xcode y Python 3.12 o superior. Desde el repositorio:

```sh
bash macos/native/build.sh
```

Se crea una app local con icono de impresora en `~/Applications/MercadoLibre DYMO Seguro.app`, sin sustituir la versión anterior (si esa ruta existe, indica una nueva ruta como argumento al script). Para una cola con nombre diferente, el código admite la variable de entorno `DYMO_PRINTER` (solo si el PPD anuncia exactamente el perfil validado). Para Zebra u otras impresoras, usa la variante general que sigue.

Pruebas sin imprimir: `python macos/native/test_native.py` desde un entorno virtual que tenga PyMuPDF. El módulo `rastercheck.c` lee los archivos raster; no envía trabajos a la impresora.

### macOS

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python macos/dymo_mercadolibre_printer.py
```

Usa [CUPS](https://openprinting.github.io/cups/doc/options.html). En la cola DYMO probada, el formato identificado es `1744907_4_in_x_6_in`. En Zebra u otra marca, configura una cola de etiquetas con un tamaño vertical de 4 × 6. CUPS debe enumerar ese formato en `lpoptions -p NOMBRE_DE_COLA -l`; anunciar únicamente «Custom» no basta para que la aplicación lo seleccione. No cambia las preferencias de tu impresora.

### Linux (escritorio con Tk y CUPS)

Instala Tk para Python, soporte de entornos virtuales y el cliente CUPS. En Debian 13 o Ubuntu 24.04 LTS:

```sh
sudo apt install python3-tk python3-venv cups-client
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python linux/dymo_mercadolibre_printer.py
```

Configura antes tu impresora en el panel de impresión de la distribución o en tu servidor CUPS. Si vas a conectar la impresora a esa computadora y todavía no tiene un servidor de impresión, instala también el paquete `cups`. Usa un controlador de Linux compatible con tu modelo; la aplicación no instala ni modifica colas. Comprueba que `lpstat -e` muestre la cola y que `lpoptions -p NOMBRE_DE_COLA -l` anuncie un formato vertical de 4 × 6. Si el arrastre no funciona en tu escritorio o arquitectura, puedes abrir la guía con **Seleccionar PDF**. No hace falta administrador para ejecutar la app. Para servidores sin escritorio, el lanzador gráfico no aplica.

### Windows 10/11 (x64): instalación con asistente

1. En [Descargas de GitHub](https://github.com/WXLIFXS/mercadolibre-dymo-4xl/releases/tag/v1.1.0), baja **Guias-Termicas-4x6-Windows-x64-Setup.exe** desde **Assets**.
2. Abre el instalador y sigue el asistente. Se instala para tu usuario, agrega un acceso en Inicio y ofrece uno opcional en el escritorio. No necesitas Python ni permisos de administrador para instalar esta app.
3. Instala por separado el controlador oficial de [DYMO](https://www.dymo.com/user-guide.html), [Zebra](https://www.zebra.com/la/es/support-downloads/printers/desktop/zd421.html) o el fabricante de tu equipo. Comprueba que Windows muestre tu impresora y que la cola ofrezca papel de **4 × 6 pulgadas en vertical**.
4. Abre **Guías Térmicas 4x6** desde Inicio, elige **Seleccionar PDF**, revisa el recorte y selecciona tu impresora. Pulsa **Imprimir etiqueta** solo una vez. Abrir el programa o el PDF no imprime si la opción de autoimpresión sigue apagada.

**Sin instalar:** baja **Guias-Termicas-4x6-Portable.exe** en la misma página. Incluye Python y no requiere asistente, pero sí el controlador de tu impresora. Esta primera compilación se ofrece como **versión preliminar**: la compilación y las pruebas de recorte pasaron, pero falta verificar la instalación en otra PC y la impresión en Windows. Los ejecutables no tienen firma de código y una política de Windows puede bloquearlos. No cambies la política ni desactives protecciones para abrirlos. Descárgalos únicamente desde este repositorio y compara sus SHA-256 con **SHA256SUMS.txt** si quieres verificar su integridad. Puedes desinstalar la versión instalada desde **Configuración → Aplicaciones**; se conserva el registro local contra duplicados.

#### Desde el código fuente o para compilar el instalador


```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe windows\dymo_mercadolibre_printer.py
```

Para crear ambos ejecutables y sus sumas SHA-256, instala Python 3.12 x64 e [Inno Setup 6.7.3](https://jrsoftware.org/inno-setup/downloads). Desde el repositorio:

```powershell
py -3.12 windows/installer/build.py --iscc "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" --version 1.1.0
```

El script ejecuta primero las pruebas sin imprimir y genera los archivos en `dist/`. Los controladores no se empaquetan ni se instalan desde la app.

El administrador de impresión de Windows debe mostrar el tamaño de 4 × 6 vertical como opción del controlador. La app no requiere administrador para imprimir; el instalador del controlador sí puede requerirlo. La versión Windows registra huellas del PDF para no enviar dos veces la misma guía, incluso si no pudo confirmar el primer intento. Revisa la cola ante un envío incierto. El bloqueo persistente de duplicados también está implementado en la versión nativa macOS (DYMO Seguro); no en la variante general Tk de macOS y Linux.

**Pruebas y límites:** la detección, el recorte, la selección de colas y el rechazo de tamaños incorrectos se comprueban con guías sintéticas y llamadas simuladas. La variante nativa sí se validó con dos guías de Mercado Libre impresas en una DYMO 4XL. No se validó en papel con Zebra, Amazon u otras marcas o formatos comerciales. Un envío aceptado por la cola no confirma que haya salido la etiqueta. El instalador y la versión portable se publican en Releases, aparte del código fuente.

## Código, pruebas y licencia

- [Compilar en GitHub Actions](https://github.com/WXLIFXS/mercadolibre-dymo-4xl/actions/workflows/build-windows.yml): flujo manual para generar y probar los dos ejecutables sin firmar y sus SHA-256. No publica ni firma binarios.
- [Preparar MSIX para Microsoft Store](windows/store/): prueba estructural local y pasos para la identidad reservada de Partner Center. No es un instalador listo para distribuir.

- [`macos/`](macos/): interfaz y backend CUPS compartido con Linux.
- [`macos/native/`](macos/native/): interfaz AppKit/PDFKit con accesibilidad para Dot, comprobación de una sola etiqueta, icono y pruebas.
- [`linux/`](linux/): iniciador de escritorio para Linux.
- [`windows/`](windows/): interfaz y puente al administrador de impresión de Windows.
- [`tests/`](tests/): pruebas sin enviar trabajos a la impresora; ejecuta `python tests/smoke.py` desde el entorno virtual.

Escrito en **Python**, con **Tkinter** y **tkinterdnd2** para la interfaz, y **PyMuPDF** para detectar marcos, recortar y rasterizar el PDF. El código del proyecto está disponible bajo [GNU AGPL versión 3](LICENSE): se puede usar, estudiar, modificar y redistribuir conforme a sus términos. [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) ofrece AGPL o licencia comercial; [tkinterdnd2](https://pypi.org/project/tkinterdnd2/) y los demás componentes conservan sus propias licencias.

Las guías pueden contener datos personales. No subas guías, capturas ni registros al repositorio. La app procesa archivos localmente y guarda un PDF recortado en la carpeta temporal del sistema; elimina ese archivo cuando ya no lo necesites. Autoimpresión y selección de impresora no se sincronizan en red.

Proyecto independiente. No es un producto oficial de Mercado Libre, Amazon, DYMO ni Zebra.
