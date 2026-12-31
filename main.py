#!/usr/bin/env python3
"""Gestor local de registros y resúmenes internos. Python 3 + Tkinter."""
from __future__ import annotations
import re, subprocess, logging
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

BASE = Path(__file__).resolve().parent
ORDERS = BASE / "orders"
TEMPLATE = BASE / "text-template.txt"
PDF_TEMPLATE = BASE / "pdf-template.pdf"
LOG = BASE / "errors.log"
COLUMNS = ["FECHA","FOLIO URL","TK","CENTRO","OPERADOR","NOMBRE","RFC","CELULAR","CORREO ELECTRONICO","URL COMPLETO","PRODUCTO","MODELO","REFERENCIA","INGRESOS","CP","TURNO","BASE","LINEA CRED","CRED-AUTO","CRED-HIP","NOTIFICACION ENVIADA"]
logging.basicConfig(filename=LOG, level=logging.ERROR, format="%(asctime)s %(levelname)s %(message)s")

def normalize(s):
    return re.sub(r"\s+", " ", s.strip()).upper()

def parse_excel(raw):
    rows = [[v.strip() for v in line.split("\t")] for line in raw.splitlines() if line.strip()]
    if not rows:
        raise ValueError("Pega una fila de Excel (con o sin encabezados).")
    header_index = next((i for i, row in enumerate(rows) if "FOLIO URL" in [normalize(x) for x in row]), None)
    if header_index is not None:
        headers = [normalize(x) for x in rows[header_index]]
        data_row = next((r for r in rows[header_index + 1:] if any(r)), None)
        if data_row is None:
            raise ValueError("Se detectaron encabezados, pero no hay una fila de datos debajo.")
        if len(headers) != len(COLUMNS) or len(set(headers)) != len(headers) or any(normalize(c) not in headers for c in COLUMNS):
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
    # Normaliza el correo desde el ingreso para que todas las salidas usen minúsculas.
    data["CORREO ELECTRONICO"] = data["CORREO ELECTRONICO"].strip().lower()
    required = ["FOLIO URL", "NOMBRE", "CELULAR", "CORREO ELECTRONICO", "MODELO", "INGRESOS"]
    missing = [c for c in required if not data.get(c, "").strip()]
    if missing:
        raise ValueError("Faltan campos obligatorios: " + ", ".join(missing))
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", data["FOLIO URL"]):
        raise ValueError("El folio solo puede contener letras, números, guion y guion bajo.")
    return data

def format_money(raw):
    value = raw.strip().replace(",", "").replace("$", "").replace("MXN", "").strip()
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", value):
        raise ValueError("Introduce un monto numérico válido, por ejemplo 1250.00.")
    amount = float(value)
    if amount <= 0:
        raise ValueError("El monto debe ser mayor que cero.")
    return f"$ {amount:,.2f} MXN"

def render_template(template, values):
    # Admite {VARIABLE} y <VARIABLE>; conserva literalmente **, __ y el resto del texto.
    def replace(match):
        key = match.group(1) or match.group(2)
        return str(values.get(key, match.group(0)))
    return re.sub(r"\{([A-Z0-9_]+)\}|<([A-Z0-9_]+)>", replace, template)

def build_internal_pdf(path, data, amount):
    """Rellena la plantilla PDF externa y guarda una copia independiente."""
    try:
        import pymupdf as fitz
    except ImportError as exc:
        raise RuntimeError("Falta PyMuPDF. Instálalo con: python3 -m pip install --user pymupdf") from exc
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
    doc = fitz.open(PDF_TEMPLATE)
    try:
        for key, value in values.items():
            marker = "{{" + key + "}}"
            matches = [(page, rect) for page in doc for rect in page.search_for(marker)]
            if not matches:
                raise ValueError(f"La plantilla PDF no contiene el marcador requerido {marker}.")
            for page, rect in matches:
                page.add_redact_annot(rect, fill=(1, 1, 1))
                page.apply_redactions()
                area = fitz.Rect(rect.x0, rect.y0 - 1, min(rect.x0 + 490, page.rect.width - 45), rect.y1 + 8)
                page.insert_textbox(area, str(value), fontsize=10, fontname="helv", color=(0.08, 0.08, 0.08))
        doc.save(path, garbage=4, deflate=True)
    finally:
        doc.close()

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Gestor de registros · uso interno")
        self.geometry("940x780")
        self.minsize(720, 620)
        self.data = None
        self.message = ""
        self._configure_dark_theme()
        self._ui()

    def _configure_dark_theme(self):
        """Aplica una paleta oscura consistente a los controles Tk/ttk."""
        self.configure(bg="#171a21")
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        bg, panel, fg = "#171a21", "#222733", "#e6eaf0"
        muted, accent, active = "#aab3c2", "#315b8a", "#3d70a8"
        style.configure(".", background=bg, foreground=fg, fieldbackground=panel)
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("TButton", background=panel, foreground=fg, padding=(10, 6), borderwidth=1)
        style.map("TButton", background=[("active", accent), ("pressed", active)],
                  foreground=[("disabled", muted), ("!disabled", fg)])
        style.configure("TEntry", fieldbackground=panel, foreground=fg, insertcolor=fg)
        style.configure("TSeparator", background="#394150")

    def _ui(self):
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="Gestor de registros", font=("TkDefaultFont", 19, "bold")).pack(anchor="w")
        ttk.Label(root, text="Procesamiento local · pega una fila de Excel con o sin encabezados").pack(anchor="w", pady=(2, 10))
        ttk.Label(root, text="Datos de Excel (tabulaciones entre columnas)").pack(anchor="w")
        self.source = tk.Text(root, height=11, wrap="none", undo=True, bg="#222733", fg="#e6eaf0", insertbackground="#ffffff", selectbackground="#315b8a", relief="flat", padx=8, pady=8)
        self.source.pack(fill="both", expand=True, pady=5)
        line = ttk.Frame(root)
        line.pack(fill="x", pady=5)
        ttk.Label(line, text="Monto manual (MXN):").pack(side="left")
        self.amount = ttk.Entry(line, width=20)
        self.amount.pack(side="left", padx=8)
        ttk.Button(line, text="Procesar y previsualizar", command=self.process).pack(side="right")
        ttk.Separator(root).pack(fill="x", pady=10)
        ttk.Label(root, text="Vista previa del mensaje (los marcadores ** y __ se conservan)").pack(anchor="w")
        self.preview = tk.Text(root, height=9, wrap="word", bg="#222733", fg="#e6eaf0", insertbackground="#ffffff", selectbackground="#315b8a", relief="flat", padx=8, pady=8)
        self.preview.pack(fill="both", expand=True, pady=5)
        buttons = ttk.Frame(root)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Limpiar", command=self.clear_form).pack(side="left")
        ttk.Button(buttons, text="Copiar mensaje", command=self.copy_message).pack(side="left", padx=8)
        ttk.Button(buttons, text="Copiar teléfono", command=self.copy_phone).pack(side="left", padx=8)
        ttk.Button(buttons, text="Generar PDF interno", command=self.generate).pack(side="right")
        ttk.Button(buttons, text="Ver plantilla PDF", command=self.open_pdf_template).pack(side="right", padx=8)
        ttk.Button(buttons, text="Abrir carpeta orders", command=self.open_orders).pack(side="right", padx=8)
        self.status = ttk.Label(root, text="Listo. Los datos se procesan localmente.")
        self.status.pack(anchor="w", pady=(10, 0))
        self.bind("<Control-Return>", lambda _e: self.process())
        self.bind("<Control-v>", lambda _e: None)

    def clear_form(self):
        """Limpia los datos visibles y descarta el resultado procesado."""
        self.source.delete("1.0", "end")
        self.amount.delete(0, "end")
        self.preview.delete("1.0", "end")
        self.data = None
        self.message = ""
        self.status.config(text="Formulario limpio. Puedes pegar un nuevo registro.")

    def process(self):
        try:
            data = parse_excel(self.source.get("1.0", "end-1c"))
            amount = format_money(self.amount.get())
            data["MODELO"] = data["MODELO"].title()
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
            if not TEMPLATE.is_file():
                raise FileNotFoundError(f"No se encontró la plantilla de texto externa: {TEMPLATE}")
            template = TEMPLATE.read_text(encoding="utf-8")
            self.message = render_template(template, values)
            self.data = data
            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", self.message)
            self.status.config(text="Validación correcta. Revisa el mensaje antes de copiar o generar el PDF.")
        except Exception as exc:
            logging.error("Error de procesamiento: %s", type(exc).__name__)
            messagebox.showerror("No se pudo procesar", str(exc))

    def copy_message(self):
        if not self.message:
            messagebox.showwarning("Sin resultado", "Primero procesa los datos.")
            return
        self.clipboard_clear()
        self.clipboard_append(self.message)
        self.status.config(text="Mensaje copiado al portapapeles.")

    def copy_phone(self):
        if not self.data:
            messagebox.showwarning("Sin datos", "Primero procesa los datos.")
            return
        self.clipboard_clear()
        self.clipboard_append(self.data["CELULAR"])
        self.status.config(text="Teléfono copiado al portapapeles.")

    def generate(self):
        if not self.data:
            messagebox.showwarning("Sin datos", "Primero procesa los datos.")
            return
        try:
            amount = format_money(self.amount.get())
            ORDERS.mkdir(parents=True, exist_ok=True)
            target = ORDERS / f"resumen-interno-{self.data['FOLIO URL']}.pdf"
            if target.exists() and not messagebox.askyesno("Confirmar reemplazo", f"El archivo ya existe:\\n{target}\\n\\n¿Deseas sobrescribirlo?"):
                return
            build_internal_pdf(target, self.data, amount)
            self.status.config(text=f"PDF interno generado: {target.name}")
            if messagebox.askyesno("PDF generado", "¿Abrir la carpeta orders?"):
                self.open_orders()
        except Exception as exc:
            logging.error("Error al generar PDF: %s", type(exc).__name__)
            messagebox.showerror("Error al generar PDF", str(exc))

    def open_pdf_template(self):
        """Abre la plantilla PDF original en modo de consulta, sin modificarla."""
        if not PDF_TEMPLATE.is_file():
            messagebox.showerror(
                "Plantilla no encontrada",
                f"No se encontró el archivo esperado:\n{PDF_TEMPLATE}\n\n"
                "Coloca pdf-template.pdf junto a main.py."
            )
            return
        try:
            subprocess.Popen(["xdg-open", str(PDF_TEMPLATE)])
            self.status.config(text="Plantilla PDF abierta en modo de consulta; el archivo original no se modifica.")
        except Exception as exc:
            logging.error("Error al abrir plantilla PDF: %s", type(exc).__name__)
            messagebox.showerror("No se pudo abrir la plantilla", str(exc))

    def open_orders(self):
        ORDERS.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", str(ORDERS)])
        except Exception as exc:
            logging.error("Error al abrir carpeta: %s", type(exc).__name__)
            messagebox.showerror("No se pudo abrir", str(exc))

if __name__ == "__main__":
    App().mainloop()
