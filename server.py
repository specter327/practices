#!/usr/bin/env python3
"""API local del Gestor de registros. Solo escucha en loopback."""
from __future__ import annotations

import logging
import re
import subprocess
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
ORDERS = BASE / "orders"
TEXT_TEMPLATE = BASE / "text-template.txt"
PDF_TEMPLATE = BASE / "pdf-template.pdf"
LOG = BASE / "errors.log"

logging.basicConfig(filename=LOG, level=logging.ERROR,
                    format="%(asctime)s %(levelname)s %(message)s")

COLUMNS = [
    "FECHA", "FOLIO URL", "TK", "CENTRO", "OPERADOR", "NOMBRE", "RFC",
    "CELULAR", "CORREO ELECTRONICO", "URL COMPLETO", "PRODUCTO", "MODELO",
    "REFERENCIA", "INGRESOS", "CP", "TURNO", "BASE", "LINEA CRED",
    "CRED-AUTO", "CRED-HIP", "NOTIFICACION ENVIADA",
]

app = FastAPI(title="Gestor de registros", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class ProcessRequest(BaseModel):
    raw: str = Field(min_length=1, max_length=100_000)
    amount: str = Field(min_length=1, max_length=40)


class GenerateRequest(ProcessRequest):
    overwrite: bool = False


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).upper()


def parse_excel(raw: str) -> dict[str, str]:
    rows = [[v.strip() for v in line.split("\t")]
            for line in raw.splitlines() if line.strip()]
    if not rows:
        raise ValueError("Pega una fila de Excel (con o sin encabezados).")
    header_index = next((i for i, row in enumerate(rows)
                         if "FOLIO URL" in [normalize(x) for x in row]), None)
    if header_index is not None:
        headers = [normalize(x) for x in rows[header_index]]
        data_row = next((r for r in rows[header_index + 1:] if any(r)), None)
        if data_row is None:
            raise ValueError("Se detectaron encabezados, pero no hay una fila de datos debajo.")
        if (len(headers) != len(COLUMNS) or len(set(headers)) != len(headers)
                or any(normalize(c) not in headers for c in COLUMNS)):
            raise ValueError("Los encabezados no coinciden con el esquema esperado, contienen duplicados o están incompletos.")
        if len(data_row) != len(headers):
            raise ValueError(f"La fila contiene {len(data_row)} columnas; los encabezados contienen {len(headers)}.")
        data = {c: data_row[headers.index(normalize(c))] for c in COLUMNS}
    else:
        if len(rows) != 1:
            raise ValueError("Pega una sola fila sin encabezados.")
        if len(rows[0]) != len(COLUMNS):
            raise ValueError(f"Se esperaban {len(COLUMNS)} columnas y se detectaron {len(rows[0])}.")
        data = dict(zip(COLUMNS, rows[0]))

    data["CORREO ELECTRONICO"] = data["CORREO ELECTRONICO"].strip().lower()
    required = ["FOLIO URL", "NOMBRE", "CELULAR", "CORREO ELECTRONICO", "MODELO", "INGRESOS"]
    missing = [c for c in required if not data.get(c, "").strip()]
    if missing:
        raise ValueError("Faltan campos obligatorios: " + ", ".join(missing))
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", data["FOLIO URL"]):
        raise ValueError("El folio solo puede contener letras, números, guion y guion bajo.")
    data["MODELO"] = data["MODELO"].title()
    return data


def format_money(raw: str) -> str:
    value = raw.strip().replace(",", "").replace("$", "").replace("MXN", "").strip()
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", value):
        raise ValueError("Introduce un monto numérico válido, por ejemplo 1250.00.")
    amount = float(value)
    if amount <= 0:
        raise ValueError("El monto debe ser mayor que cero.")
    return f"$ {amount:,.2f} MXN"


def render_template(template: str, values: dict[str, str]) -> str:
    def replace(match: re.Match) -> str:
        key = match.group(1) or match.group(2)
        return str(values.get(key, match.group(0)))
    return re.sub(r"\{([A-Z0-9_]+)\}|<([A-Z0-9_]+)>", replace, template)


def prepare(raw: str, amount_raw: str) -> tuple[dict[str, str], str, str]:
    data = parse_excel(raw)
    amount = format_money(amount_raw)
    if not TEXT_TEMPLATE.is_file():
        raise FileNotFoundError(f"No se encontró la plantilla de texto externa: {TEXT_TEMPLATE}")
    values = {
        "PRIMER_NOMBRE": data["NOMBRE"].split()[0].title(),
        "NOMBRE": data["NOMBRE"], "MODELO": data["MODELO"],
        "PRODUCTO": data.get("PRODUCTO", ""), "REFERENCIA": data.get("REFERENCIA", ""),
        "INGRESOS": data["INGRESOS"], "FOLIO": data["FOLIO URL"],
        "FOLIO_URL": data["FOLIO URL"], "MONTO": amount,
        "TELEFONO": data["CELULAR"], "CELULAR": data["CELULAR"],
        "CORREO_ELECTRONICO": data["CORREO ELECTRONICO"],
        "FECHA": datetime.now().astimezone().strftime("%d/%m/%y"),
    }
    message = render_template(TEXT_TEMPLATE.read_text(encoding="utf-8"), values)
    return data, amount, message


def build_internal_pdf(path: Path | None, data: dict[str, str], amount: str) -> bytes | None:
    try:
        import pymupdf as fitz
    except ImportError as exc:
        raise RuntimeError("Falta PyMuPDF. Ejecuta: python3 -m pip install -r requirements.txt") from exc
    if not PDF_TEMPLATE.is_file():
        raise FileNotFoundError(f"No se encontró la plantilla PDF externa: {PDF_TEMPLATE}")
    values = {
        "FOLIO": data["FOLIO URL"], "NOMBRE": data["NOMBRE"],
        "PRODUCTO": data.get("PRODUCTO", ""), "MODELO": data["MODELO"],
        "REFERENCIA": data.get("REFERENCIA", ""),
        "CORREO_ELECTRONICO": data["CORREO ELECTRONICO"],
        "TELEFONO": data["CELULAR"],
        "FECHA": datetime.now().astimezone().strftime("%d/%m/%y"),
        "MONTO": amount,
    }
    styles = {
        "MONTO": ("hebo", 20.0, (0, 0, 0)),
        "FOLIO": ("hebo", 20.0, (0, 0, 0)),
        "FECHA": ("hebo", 14.0, (0, 0, 0)),
    }
    default_style = ("helv", 10.0, (0.08, 0.08, 0.08))

    doc = fitz.open(PDF_TEMPLATE)
    try:
        for key, value in values.items():
            marker = "{{" + key + "}}"
            matches = [(page, rect) for page in doc for rect in page.search_for(marker)]
            # Los marcadores son opcionales: si la plantilla no incluye uno,
            # simplemente se omite su sustitución y se continúa con los demás.
            if not matches:
                continue

            fontname, fontsize, color = styles.get(key, default_style)
            text = str(value)
            for page, rect in matches:
                page.add_redact_annot(rect, fill=(1, 1, 1))
                page.apply_redactions()
                text_len = fitz.get_text_length(
                    text, fontname=fontname, fontsize=fontsize
                )
                x = (page.rect.width - text_len) / 2.0
                page.insert_text(
                    fitz.Point(x, rect.y1 - 1.5),
                    text,
                    fontname=fontname,
                    fontsize=fontsize,
                    color=color,
                )
        if path is None:
            return doc.tobytes(garbage=4, deflate=True)
        doc.save(path, garbage=4, deflate=True)
        return None
    finally:
        doc.close()


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/status")
def status():
    return {
        "status": "ok",
        "text_template": TEXT_TEMPLATE.is_file(),
        "pdf_template": PDF_TEMPLATE.is_file(),
        "orders_directory": str(ORDERS),
    }


@app.post("/api/process")
def process(payload: ProcessRequest):
    try:
        data, amount, message = prepare(payload.raw, payload.amount)
        return {"message": message, "phone": data["CELULAR"],
                "folio": data["FOLIO URL"], "model": data["MODELO"],
                "product": data.get("PRODUCTO", ""), "amount": amount}
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logging.error("Error de procesamiento: %s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="No se pudo procesar el registro.") from exc


@app.post("/api/preview-pdf")
def preview_pdf(payload: ProcessRequest):
    try:
        data, amount, _ = prepare(payload.raw, payload.amount)
        pdf_bytes = build_internal_pdf(None, data, amount)
        return Response(content=pdf_bytes, media_type="application/pdf",
                        headers={"Content-Disposition": "inline; filename=vista-previa-resumen-interno.pdf"})
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logging.error("Error en vista previa PDF: %s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="No se pudo preparar la vista previa PDF.") from exc


@app.post("/api/generate")
def generate(payload: GenerateRequest):
    try:
        data, amount, _ = prepare(payload.raw, payload.amount)
        ORDERS.mkdir(parents=True, exist_ok=True)
        target = ORDERS / f"orden-liberacion-{data['FOLIO URL']}.pdf"
        if target.exists() and not payload.overwrite:
            raise HTTPException(status_code=409, detail="El PDF ya existe. Confirma si deseas reemplazarlo.")
        build_internal_pdf(target, data, amount)
        return FileResponse(target, media_type="application/pdf",
                            filename=target.name, headers={"X-Output-Filename": target.name})
    except HTTPException:
        raise
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logging.error("Error al generar PDF: %s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="No se pudo generar el PDF interno.") from exc


@app.post("/api/open-orders")
def open_orders():
    ORDERS.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.Popen(["xdg-open", str(ORDERS)])
    except Exception as exc:
        logging.error("Error al abrir carpeta: %s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="No se pudo abrir la carpeta de órdenes.") from exc
    return {"ok": True}
