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
        self.geometry("1000x820")
        self.minsize(760, 680)
        self.resizable(True, True)
        self.data = None
        self.message = ""
        self._configure_dark_theme()
        self._ui()

    def _configure_dark_theme(self):
        """Define una interfaz oscura, limpia y consistente usando ttk nativo."""
        self.configure(bg="#11151c")
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        bg = "#11151c"
        panel = "#1a202b"
        field = "#121923"
        fg = "#edf2f7"
        muted = "#9aa8ba"
        accent = "#3978c6"
        accent_hover = "#4b8de0"
        border = "#2b3544"

        style.configure(".", font=("TkDefaultFont", 10), background=bg, foreground=fg)
        style.configure("TFrame", background=bg)
        style.configure("Card.TFrame", background=panel)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("Muted.TLabel", background=bg, foreground=muted)
        style.configure("Card.TLabel", background=panel, foreground=fg)
        style.configure("Title.TLabel", background=bg, foreground=fg, font=("TkDefaultFont", 22, "bold"))
        style.configure("Subtitle.TLabel", background=bg, foreground=muted, font=("TkDefaultFont", 10))
        style.configure("Section.TLabel", background=panel, foreground=fg, font=("TkDefaultFont", 11, "bold"))
        style.configure("TButton", background="#263142", foreground=fg, padding=(12, 8),
                        borderwidth=0, focusthickness=0)
        style.map("TButton", background=[("active", "#34445a"), ("pressed", "#202b3a")],
                  foreground=[("disabled", muted)])
        style.configure("Primary.TButton", background=accent, foreground="#ffffff",
                        padding=(15, 9), borderwidth=0, focusthickness=0,
                        font=("TkDefaultFont", 10, "bold"))
        style.map("Primary.TButton", background=[("active", accent_hover), ("pressed", "#2c65aa")],
                  foreground=[("disabled", "#c0c9d5")])
        style.configure("TEntry", fieldbackground=field, foreground=fg, insertcolor=fg,
                        padding=(9, 8), bordercolor=border, lightcolor=border, darkcolor=border)
        style.configure("TSeparator", background=border)
        style.configure("Vertical.TScrollbar", background=panel, troughcolor=field,
                        bordercolor=panel, arrowcolor=muted)
        style.configure("Horizontal.TScrollbar", background=panel, troughcolor=field,
                        bordercolor=panel, arrowcolor=muted)

    def _ui(self):
        outer = ttk.Frame(self, padding=(24, 20))
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 18))
        heading = ttk.Frame(header)
        heading.pack(side="left", fill="x", expand=True)
        ttk.Label(heading, text="Gestor de registros", style="Title.TLabel").pack(anchor="w")
        ttk.Label(heading, text="Procesamiento local de registros y resúmenes internos",
                  style="Subtitle.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(header, text="USO INTERNO", foreground="#8fc1ff", background="#1b2d43",
                  font=("TkDefaultFont", 8, "bold"), padding=(11, 6)).pack(side="right", anchor="n")

        input_card = ttk.Frame(outer, style="Card.TFrame", padding=16)
        input_card.pack(fill="x", pady=(0, 14))
        ttk.Label(input_card, text="01  ·  Datos de entrada", style="Section.TLabel").pack(anchor="w")
        ttk.Label(input_card, text="Pega una fila de Excel. Se admiten datos con o sin encabezados.",
                  style="Card.TLabel", foreground="#9aa8ba").pack(anchor="w", pady=(4, 10))

        source_wrap = ttk.Frame(input_card, style="Card.TFrame")
        source_wrap.pack(fill="x")
        self.source = tk.Text(source_wrap, height=7, wrap="none", undo=True,
                              bg="#121923", fg="#edf2f7", insertbackground="#ffffff",
                              selectbackground="#315b8a", selectforeground="#ffffff",
                              relief="flat", padx=12, pady=10, font=("TkFixedFont", 10),
                              highlightthickness=1, highlightbackground="#2b3544",
                              highlightcolor="#3978c6")
        source_scroll_y = ttk.Scrollbar(source_wrap, orient="vertical", command=self.source.yview)
        source_scroll_x = ttk.Scrollbar(source_wrap, orient="horizontal", command=self.source.xview)
        self.source.configure(yscrollcommand=source_scroll_y.set, xscrollcommand=source_scroll_x.set)
        self.source.grid(row=0, column=0, sticky="nsew")
        source_scroll_y.grid(row=0, column=1, sticky="ns")
        source_scroll_x.grid(row=1, column=0, sticky="ew")
        source_wrap.columnconfigure(0, weight=1)
        source_wrap.rowconfigure(0, weight=1)

        controls = ttk.Frame(input_card, style="Card.TFrame")
        controls.pack(fill="x", pady=(12, 0))
        ttk.Label(controls, text="Monto manual (MXN)", style="Card.TLabel").pack(side="left")
        self.amount = ttk.Entry(controls, width=18)
        self.amount.pack(side="left", padx=(10, 14))
        ttk.Button(controls, text="Procesar y previsualizar", style="Primary.TButton",
                   command=self.process).pack(side="right")

        preview_card = ttk.Frame(outer, style="Card.TFrame", padding=16)
        preview_card.pack(fill="both", expand=True)
        preview_header = ttk.Frame(preview_card, style="Card.TFrame")
        preview_header.pack(fill="x", pady=(0, 10))
        ttk.Label(preview_header, text="02  ·  Vista previa del mensaje", style="Section.TLabel").pack(side="left")

        preview_wrap = ttk.Frame(preview_card, style="Card.TFrame")
        preview_wrap.pack(fill="both", expand=True)
        self.preview = tk.Text(preview_wrap, height=9, wrap="word",
                               bg="#121923", fg="#dce6f2", insertbackground="#ffffff",
                               selectbackground="#315b8a", selectforeground="#ffffff",
                               relief="flat", padx=14, pady=12, font=("TkDefaultFont", 10),
                               highlightthickness=1, highlightbackground="#2b3544",
                               highlightcolor="#3978c6")
        preview_scroll = ttk.Scrollbar(preview_wrap, orient="vertical", command=self.preview.yview)
        self.preview.configure(yscrollcommand=preview_scroll.set)
        self.preview.pack(side="left", fill="both", expand=True)
        preview_scroll.pack(side="right", fill="y")

        # Acciones en una cuadrícula de dos filas: evita que los botones
        # se recorten cuando la ventana se reduce o el texto ocupa más espacio.
        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(14, 0))
        for column in range(3):
            actions.columnconfigure(column, weight=1, uniform="action")
        action_buttons = [
            ("Limpiar", self.clear_form, "TButton"),
            ("Copiar mensaje", self.copy_message, "TButton"),
            ("Copiar número", self.copy_phone, "TButton"),
            ("Generar PDF", self.generate, "Primary.TButton"),
            ("Ver plantilla PDF", self.open_pdf_template, "TButton"),
            ("Abrir carpeta de órdenes", self.open_orders, "TButton"),
        ]
        for index, (label, callback, style_name) in enumerate(action_buttons):
            button = ttk.Button(actions, text=label, command=callback, style=style_name)
            button.grid(row=index // 3, column=index % 3, sticky="ew",
                        padx=(0 if index % 3 == 0 else 5, 0 if index % 3 == 2 else 5),
                        pady=(0, 6))

        status_bar = ttk.Frame(outer, padding=(12, 9))
        status_bar.pack(fill="x", pady=(12, 0))
        self.status = ttk.Label(status_bar, text="●  Listo. Los datos se procesan localmente.",
                                style="Muted.TLabel")
        self.status.pack(anchor="w")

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
            if target.exists() and not messagebox.askyesno("Confirmar reemplazo", f"El archivo ya existe:\n{target}\n\n¿Deseas sobrescribirlo?"):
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
