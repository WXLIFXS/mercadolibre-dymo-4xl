# Microsoft Store (preparación, sin publicar)

El paquete x64 se arma a partir del **portable** de este repositorio, no del instalador Inno. Usa Python 3.12 x64 y **MakeAppx.exe** del [Windows SDK](https://developer.microsoft.com/windows/downloads/windows-sdk/). El manifiesto declara Windows de escritorio 10.0.19041 o más reciente, idioma es-MX y `runFullTrust`, sin permisos de administrador ni servicio. El programa es Win32 (Tkinter / Python) y usa el administrador de impresión de Windows, a través de Windows PowerShell y .NET, para consultar impresoras y mandar una página. El usuario necesita una impresora 4 × 6 ya configurada con su controlador oficial; el paquete no agrega controladores.

## Prueba estructural (no instala ni imprime)

Compila el portable con [el script de Windows](../installer/build.py), o usa el portable correspondiente a esta misma revisión cotejando su SHA-256 de Releases. Localiza `makeappx.exe` bajo `C:\Program Files (x86)\Windows Kits\10\bin\<versión>\x64\` y ajusta esta ruta si tu SDK es distinto:

```powershell
$makeappx = 'C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\makeappx.exe'
$exe = 'dist\Guias-Termicas-4x6-Portable.exe'
py -3.12 windows/store/build_msix.py --makeappx $makeappx --exe $exe --test
```

`--test` usa una identidad sintética en una carpeta temporal. Comprueba la validación de MakeAppx, empaqueta y descomprime, coteja manifiesto, CRC, logos y SHA-256 del ejecutable. Elimina ese paquete de prueba al terminar. No cambia Windows, no instala el programa y no prueba la interfaz ni la impresión.

## Generación para la identidad reservada

El propietario de la cuenta de desarrollador debe reservar el nombre en Partner Center. En **Product management → Product identity** copia textualmente `Package/Identity/Name`, `Package/Identity/Publisher` (incluye su prefijo `CN=`), `Package/Properties/PublisherDisplayName` y el nombre reservado que se mostrará en la tienda. No uses la cuenta de GitHub como identidad de Microsoft. Reemplaza los marcadores antes de ejecutar:

```powershell
py -3.12 windows/store/build_msix.py --makeappx $makeappx --exe $exe `
  --identity-name 'NOMBRE-PACKAGE-DEL-PANEL' `
  --publisher 'CN=VALOR-EXACTO-DEL-PANEL' `
  --publisher-display-name 'EDITOR-EXACTO-DEL-PANEL' `
  --display-name 'NOMBRE-RESERVADO-EXACTO' `
  --version 1.1.0.0
```

La compilación genera un `*_UNSIGNED.msix` en `dist/store` y muestra su SHA-256. No es un instalador de distribución directa. Microsoft firma el MSIX como parte de la publicación tras certificación. No instales certificados autofirmados en equipos de usuarios ni desactives el Control de aplicaciones.

## Antes de enviar

- Revisar ["Microsoft Store readiness checklist"](https://learn.microsoft.com/windows/apps/publish/store-readiness-checklist), ejecutar **Windows App Certification Kit** y ensayar inicio, arrastrar/seleccionar un PDF sintético, vista previa, selector de impresoras, impresión 4 × 6 y bloqueo de duplicados en una instalación de prueba autorizada. Justificar `runFullTrust` por el puente de impresión Win32. Microsoft puede limitar procesos o funcionalidades en certificación; no se ha confirmado compatibilidad en ejecución.
- MSIX aísla parte de los datos de la aplicación. No asumas que la versión Store comparte el historial antirreimpresión de la portable/Inno ni que lo conservará al desinstalar. No reenvíes automáticamente una guía procesada en la otra versión.
- Preparar capturas con datos sintéticos, ficha en español, soporte y una política de privacidad pública verificada. La aplicación procesa PDFs y un registro contra duplicados localmente; no inicia sesión en tiendas ni sube guías, y Windows envía el documento a la cola que el usuario selecciona. No publiques capturas ni guías reales.
- Subir el paquete que coincida con la identidad, revisar validación de Partner Center y enviar únicamente después de la revisión del titular. No se ha abierto una ficha ni enviado nada a Microsoft.
