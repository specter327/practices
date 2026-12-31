#!/usr/bin/env python3
"""Gestor de registros y documentos internos. Python 3 / Tkinter."""
from __future__ import annotations
import csv, re, subprocess
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

APP_DIR=Path(__file__).resolve().parent
ORDERS=APP_DIR/"orders"
TEMPLATE=APP_DIR/"text-template.txt"
COLUMNS=["FECHA","FOLIO URL","TK","CENTRO","OPERADOR","NOMBRE","RFC","CELULAR","CORREO ELECTRONICO","URL COMPLETO","PRODUCTO","MODELO","REFERENCIA","INGRESOS","CP","TURNO","BASE","LINEA CRED","CRED-AUTO","CRED-HIP","NOTIFICACION ENVIADA"]

def norm(s): return re.sub(r"\s+"," ",s.strip().upper())
def parse_row(raw):
    lines=[x for x in raw.splitlines() if x.strip()]
    if not lines: raise ValueError("Pega una fila de Excel.")
    rows=[[v.strip() for v in line.split("\t")] for line in lines]
    hi=next((i for i,r in enumerate(rows) if "FOLIO URL" in [norm(x) for x in r]),None)
    if hi is not None:
        headers=[norm(x) for x in rows[hi]]
        data=next((r for r in rows[hi+1:] if any(r)),None)
        if data is None: raise ValueError("Se detectaron encabezados, pero falta la fila de datos.")
        mapped={h:data[i] if i<len(data) else "" for i,h in enumerate(headers)}
        result={c:mapped.get(norm(c),"") for c in COLUMNS}
    else:
        data=max(rows,key=len)
        if len(data)!=len(COLUMNS): raise ValueError(f"Se esperaban {len(COLUMNS)} columnas y se detectaron {len(data)}.")
        result=dict(zip(COLUMNS,data))
    required=("FOLIO URL","NOMBRE","CELULAR","CORREO ELECTRONICO","MODELO","INGRESOS")
    missing=[c for c in required if not result.get(c,"").strip()]
    if missing: raise ValueError("Faltan campos: "+", ".join(missing))
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,40}",result["FOLIO URL"]): raise ValueError("El folio contiene caracteres no permitidos.")
    return result

def money(value):
    cleaned=re.sub(r"[^0-9.]","",value.replace(",",""))
    amount=float(cleaned)
    if amount<=0: raise ValueError("El monto debe ser mayor que cero.")
    return "$"+format(amount,",.2f")+" MXN"

def make_pdf(path,data,amount):
    try: import fitz
    except ImportError: raise RuntimeError("Instala PyMuPDF: python3 -m pip install --user pymupdf")
    doc=fitz.open(); page=doc.new_page(width=595,height=842)
    navy=(0.05,0.18,0.34)
    page.insert_text((48,58),"RESUMEN INTERNO DE REGISTRO",fontsize=17,fontname="helv",color=navy)
    page.draw_line((48,72),(547,72),color=navy,width=1.2)
    page.insert_text((48,105),"Documento informativo interno. No es una autorización bancaria ni una instrucción de pago.",fontsize=8,color=(.35,.35,.35))
    fields=[("Folio",data["FOLIO URL"]),("Cliente",data["NOMBRE"]),("Modelo",data["MODELO"]),("Ingreso registrado",data["INGRESOS"]),("Monto capturado",amount),("Teléfono",data["CELULAR"]),("Correo",data["CORREO ELECTRONICO"]),("Fecha de generación",datetime.now().astimezone().strftime("%d/%m/%y"))]
    y=155
    for label,value in fields:
        page.insert_text((48,y),label.upper(),fontsize=8,color=(.35,.35,.35))
        page.insert_text((48,y+19),str(value)[:105],fontsize=11,color=(.08,.08,.08))
        y+=65
    page.insert_text((48,790),"Generado localmente para revisión y seguimiento interno.",fontsize=8,color=(.4,.4,.4))
    doc.save(path); doc.close()

class Safe(dict):
    def __missing__(self,key): return "{"+key+"}"

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title("Gestor de registros · Documentos internos")
        self.geometry("900x760"); self.minsize(720,620); self.data=None; self.result_text=""
        self.build()
    def build(self):
        style=ttk.Style(self)
        try: style.theme_use("clam")
        except tk.TclError: pass
        root=ttk.Frame(self,padding=16); root.pack(fill="both",expand=True)
        ttk.Label(root,text="Gestor de registros",font=("TkDefaultFont",19,"bold")).pack(anchor="w")
        ttk.Label(root,text="Procesamiento local de datos y generación de resumen interno",foreground="#666").pack(anchor="w",pady=(2,12))
        ttk.Label(root,text="01 · Datos de Excel").pack(anchor="w")
        self.input=tk.Text(root,height=11,wrap="none",font=("TkFixedFont",9),undo=True)
        self.input.pack(fill="both",expand=True,pady=(5,10))
        bar=ttk.Frame(root); bar.pack(fill="x")
        ttk.Label(bar,text="02 · Monto (MXN)").pack(side="left")
        self.amount=ttk.Entry(bar,width=20); self.amount.pack(side="left",padx=10)
        ttk.Button(bar,text="Procesar y previsualizar",command=self.process).pack(side="right")
        ttk.Separator(root).pack(fill="x",pady=12)
        ttk.Label(root,text="03 · Vista previa del mensaje").pack(anchor="w")
        self.preview=tk.Text(root,height=8,wrap="word",font=("TkDefaultFont",10))
        self.preview.pack(fill="both",expand=True,pady=5)
        actions=ttk.Frame(root); actions.pack(fill="x")
        ttk.Button(actions,text="Copiar mensaje",command=self.copy_message).pack(side="left")
        ttk.Button(actions,text="Copiar teléfono",command=self.copy_phone).pack(side="left",padx=8)
        ttk.Button(actions,text="Generar PDF interno",command=self.generate).pack(side="right")
        self.status=ttk.Label(root,text="Listo. Los datos se procesan localmente.",foreground="#555"); self.status.pack(anchor="w",pady=(12,0))
        self.path_label=ttk.Label(root,text="",foreground="#245a87"); self.path_label.pack(anchor="w")
        self.bind("<Control-Return>",lambda e:self.process())
    def process(self):
        try:
            data=parse_row(self.input.get("1.0","end").strip())
            amount=money(self.amount.get()); data["MODELO"]=data["MODELO"].strip().title()
            template=TEMPLATE.read_text(encoding="utf-8") if TEMPLATE.exists() else "Hola {PRIMER_NOMBRE}.\n\nRegistro procesado para revisión interna.\nModelo: {MODELO}\nIngreso: {INGRESOS}\nFolio: {FOLIO}\nMonto: {MONTO}\n"
            values={"PRIMER_NOMBRE":data["NOMBRE"].split()[0].title(),"MODELO":data["MODELO"],"INGRESOS":data["INGRESOS"],"FOLIO":data["FOLIO URL"],"MONTO":amount,"TELEFONO":data["CELULAR"],"CORREO_ELECTRONICO":data["CORREO ELECTRONICO"]}
            self.result_text=template.format_map(Safe(values)); self.data=data
            self.preview.delete("1.0","end"); self.preview.insert("1.0",self.result_text)
            self.status.config(text="Datos válidos. Revisa la vista previa antes de generar el PDF.")
        except Exception as e: messagebox.showerror("No se pudo procesar",str(e))
    def copy_message(self):
        if not self.result_text: return messagebox.showwarning("Sin resultado","Primero procesa los datos.")
        self.clipboard_clear(); self.clipboard_append(self.result_text); self.status.config(text="Mensaje copiado.")
    def copy_phone(self):
        if not self.data: return messagebox.showwarning("Sin datos","Primero procesa los datos.")
        self.clipboard_clear(); self.clipboard_append(self.data["CELULAR"]); self.status.config(text="Teléfono copiado.")
    def generate(self):
        if not self.data: return messagebox.showwarning("Sin datos","Primero procesa los datos.")
        ORDERS.mkdir(exist_ok=True); target=ORDERS/("resumen-interno-"+self.data["FOLIO URL"]+".pdf")
        if target.exists() and not messagebox.askyesno("Confirmar reemplazo",f"Ya existe el archivo:\n{target}\n\n¿Deseas sobrescribirlo?"): return
        try:
            make_pdf(target,self.data,money(self.amount.get()))
            self.path_label.config(text=str(target)); self.status.config(text="PDF interno generado correctamente.")
            if messagebox.askyesno("PDF generado",f"Documento guardado en:\n{target}\n\n¿Abrir carpeta?"): subprocess.Popen(["xdg-open",str(ORDERS)])
        except Exception as e: messagebox.showerror("Error al generar PDF",str(e))

if __name__=="__main__": App().mainloop()
