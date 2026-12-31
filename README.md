# Gestor de registros internos

Aplicación local de escritorio en Python 3 con Tkinter, tema oscuro, para validar una fila tabulada de Excel, preparar una vista previa de texto y generar un resumen PDF interno.

## Archivos

- `main.py`: aplicación.
- `text-template.txt`: plantilla de mensaje; admite variables `{VARIABLE}` o `<VARIABLE>` y conserva literalmente `**` y `__`.
- `orders/`: carpeta creada automáticamente para los PDF generados.
- `pdf-template.pdf`: si existe en el repositorio, se conserva como archivo de referencia; esta versión no lo rellena ni lo usa para crear documentos.

## Requisitos (Linux Mint)

Python 3, Tkinter y PyMuPDF:

```bash
sudo apt install python3-tk
python3 -m pip install --user pymupdf
python3 main.py
```

## Uso

1. Copia desde Excel una sola fila con tabulaciones, con o sin encabezados, y pégala en el cuadro superior.
2. Introduce el monto manual en MXN.
3. Pulsa **Procesar y previsualizar**. Se valida el número y la estructura de columnas.
4. Revisa la vista previa. Puedes copiar el mensaje o el teléfono.
5. **Limpiar** borra los datos, el monto y la vista previa para comenzar otro registro.\n6. **Generar PDF interno** crea `orders/resumen-interno-<FOLIO>.pdf`; si ya existe, solicita confirmación antes de reemplazarlo.
7. **Abrir carpeta orders** abre la carpeta de salida.

Atajo: `Ctrl+Enter` procesa los datos. Los errores técnicos se registran en `errors.log` sin escribir los datos personales en el registro.

## Nota de alcance

El PDF generado está marcado como **DOCUMENTO INTERNO** y no es una autorización bancaria ni una instrucción de pago. La aplicación no automatiza solicitudes de transferencia ni la emisión de documentos de pago.
