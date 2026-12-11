# Mercado Libre → DYMO 4XL

Herramienta local para convertir la primera página de una guía PDF a **4 × 6 pulgadas (102 × 152 mm)**, revisar el recorte y mandar una etiqueta a la DYMO LabelWriter 4XL. No se conecta a Mercado Libre y no necesita una contraseña ni una API.

- Elige o arrastra el PDF. La app detecta el marco vectorial y permite mover el recorte cuando la detección no coincide.
- Revisa la vista previa antes de imprimir. La opción de imprimir al soltar está apagada al abrir.
- En Windows se bloquean recortes casi en blanco y el reenvío de la misma guía (archivo idéntico). Si un trabajo queda incierto, revisa la cola antes de intentar otra impresión. El registro conserva huellas, no los datos del destinatario.

## Empezar

1. Instala [el controlador oficial de DYMO](https://www.dymo.com/user-guide.html) para tu sistema. El controlador no está incluido. Conecta la impresora y confirma que tu cola ofrezca etiquetas 4 × 6 pulgadas. La 4XL debe aparecer como tal en Windows.
2. Usa Python 3.12 con Tk. Puedes verificar Tk con `python -m tkinter`.
3. Desde la carpeta del repositorio, ejecuta las instrucciones de tu sistema.

### macOS

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python macos/dymo_mercadolibre_printer.py
```

La versión Mac usa CUPS (`lp`, `lpstat`). Si tu cola tiene otro nombre, escríbelo en el campo de impresora. Puede requerir una distribución de Python que incluya Tk.

### Windows 10/11 x64 (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe windows\dymo_mercadolibre_printer.py
```

El programa usa el controlador oficial y el administrador de impresión de Windows. La app no requiere administrador para imprimir, pero la instalación del controlador sí puede solicitarlo. La compilación local se abrió en Windows 11; la impresión física todavía no está verificada en esa máquina.

## Comprobaciones sin imprimir

Con el entorno virtual activo, ejecuta `python tests/smoke.py` (en PowerShell, usa `.\.venv\Scripts\python.exe tests\smoke.py`). Usa un PDF sintético temporal; no abre la impresora ni envía trabajos.

## Privacidad y dependencias

Las guías de envío pueden contener datos personales. No subas guías, capturas, archivos temporales ni registros al repositorio. La aplicación procesa archivos localmente y crea un PDF recortado en la carpeta temporal del sistema; elimínalo cuando ya no lo necesites.

Dependencias externas: [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) (AGPL o licencia comercial) y [tkinterdnd2](https://pypi.org/project/tkinterdnd2/) (MIT para el envoltorio; los componentes Tcl/Tk conservan sus licencias). Este repositorio no incluye los paquetes, portables ni controladores. Revisa las licencias de las dependencias antes de distribuir un ejecutable.

Proyecto independiente; no es un producto oficial de Mercado Libre ni DYMO.
