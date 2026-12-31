# Gestor de registros internos

Aplicación local de escritorio en Python 3 con Tkinter y tema oscuro. Valida una fila tabulada de Excel, prepara una vista previa desde una plantilla externa y genera una copia personalizada de una plantilla PDF externa para seguimiento interno.

## Estructura

- `main.py`: aplicación.
- `text-template.txt`: plantilla externa del mensaje.
- `pdf-template.pdf`: plantilla PDF externa con marcadores sustituibles.
- `orders/`: carpeta creada automáticamente para los PDF resultantes.
- `errors.log`: registro técnico sin datos personales.

Las dos plantillas deben permanecer junto a `main.py`. El programa no las crea ni las sobrescribe.

## Marcadores

La plantilla de texto admite `{VARIABLE}` o `<VARIABLE>`: `PRIMER_NOMBRE`, `NOMBRE`, `FOLIO`, `PRODUCTO`, `MODELO`, `REFERENCIA`, `CORREO_ELECTRONICO`, `TELEFONO`, `FECHA` y `MONTO`. Conserva literalmente caracteres como `**` y `__`.

La plantilla PDF debe contener los marcadores `{{FOLIO}}`, `{{NOMBRE}}`, `{{PRODUCTO}}`, `{{MODELO}}`, `{{REFERENCIA}}`, `{{CORREO_ELECTRONICO}}`, `{{TELEFONO}}`, `{{FECHA}}` y `{{MONTO}}`.

## Requisitos (Linux Mint)

```bash
sudo apt install python3-tk
python3 -m pip install --user pymupdf
python3 main.py
```

## Uso

1. Pega una sola fila de Excel, con o sin encabezados.
2. Introduce el monto manual en MXN.
3. Pulsa **Procesar y previsualizar** y revisa el texto.
4. Copia el mensaje o el teléfono si lo necesitas.
5. Pulsa **Generar PDF interno**. Se crea `orders/resumen-interno-<FOLIO>.pdf`.
6. Si el archivo ya existe, se solicita confirmación antes de reemplazarlo.

Atajo: `Ctrl+Enter` procesa los datos. **Limpiar** reinicia el formulario. **Ver plantilla PDF** abre el archivo base sin modificarlo.

## Alcance

La salida PDF es un resumen interno neutral, no una autorización bancaria ni una instrucción de pago. El programa no genera solicitudes de transferencia ni documentos de liberación financiera.
