# Gestor de registros — WebGUI local

Interfaz web local con FastAPI. Se abre en el navegador, pero el servidor escucha exclusivamente en \`127.0.0.1:8000\`; no publica la aplicación en la red local ni en Internet.

## Requisitos (Linux Mint)

Python 3.10 o superior recomendado.

\`\`\`bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
\`\`\`

Abre \`http://127.0.0.1:8000\` en el navegador. Para detener el servidor, vuelve a la terminal y pulsa \`Ctrl+C\`.

Si el puerto 8000 está ocupado, detén el otro proceso o cambia \`port=8000\` en \`main.py\`.

## Archivos

- \`main.py\`: lanzador del servidor local.
- \`server.py\`: API FastAPI, validación, plantillas y generación del PDF interno.
- \`static/index.html\`, \`static/styles.css\`, \`static/app.js\`: interfaz web adaptable.
- \`text-template.txt\`: plantilla externa del mensaje.
- \`pdf-template.pdf\`: plantilla PDF externa neutral.
- \`orders/\`: se crea automáticamente para los PDF.
- \`errors.log\`: registro técnico sin contenido de los registros.

Las plantillas deben permanecer junto a \`main.py\`. La aplicación no las crea ni sobrescribe.

## Uso

1. Pega una sola fila tabulada de Excel, con o sin encabezados.
2. Introduce el monto manual en MXN.
3. Pulsa **Procesar y previsualizar**.
4. Revisa la vista previa del mensaje y utiliza **Copiar mensaje** o **Copiar número**.
5. Pulsa **Vista previa PDF** para revisar el documento antes de guardarlo.
6. Pulsa **Generar PDF interno** para guardar el PDF en \`orders/\` y descargarlo en el navegador.
7. Si ya existe un PDF para ese folio, se solicita confirmación antes de reemplazarlo.
8. **Abrir órdenes** abre la carpeta local con el administrador de archivos del equipo.

Atajo: \`Ctrl+Enter\` procesa los datos.

## Esquema de entrada

Se esperan 21 columnas:
\`FECHA, FOLIO URL, TK, CENTRO, OPERADOR, NOMBRE, RFC, CELULAR, CORREO ELECTRONICO, URL COMPLETO, PRODUCTO, MODELO, REFERENCIA, INGRESOS, CP, TURNO, BASE, LINEA CRED, CRED-AUTO, CRED-HIP, NOTIFICACION ENVIADA\`.

Se admite una fila sin encabezados o una fila de encabezados seguida por una fila de datos. El modelo se capitaliza y el correo se normaliza a minúsculas.

## Seguridad y alcance

El servidor se enlaza a loopback (\`127.0.0.1\`) y no usa CORS abierto. No lo cambies a \`0.0.0.0\` si quieres mantenerlo solo en el equipo local. La salida PDF es un resumen informativo de uso interno; no es una autorización bancaria ni una instrucción de pago.
