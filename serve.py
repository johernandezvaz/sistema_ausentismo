"""Servidor de producción con waitress."""
import os

from waitress import serve

from config.wsgi import application

if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    puerto = int(os.environ.get("PORT", 4565))
    print(f"Escuchando en http://{host}:{puerto}")
    serve(application, host=host, port=puerto, threads=8)
