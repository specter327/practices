#!/usr/bin/env python3
"""Inicia la interfaz web local del Gestor de registros."""
import importlib.util
import sys

try:
    import uvicorn
except ImportError:
    print("Falta FastAPI/Uvicorn. Instala dependencias con: python3 -m pip install -r requirements.txt")
    raise SystemExit(1)

if __name__ == "__main__":
    print("Gestor de registros disponible en http://127.0.0.1:8000")
    print("Presiona Ctrl+C para detener el servidor.")
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=False, log_level="warning")
