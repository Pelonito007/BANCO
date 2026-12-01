"""Punto de entrada para desarrollo local del Banco Municipal de Tijuana."""
from app import crear_app

app = crear_app()

if __name__ == "__main__":
    # Solo desarrollo local. Nunca exponer debug en una red publica.
    app.run(host="127.0.0.1", port=5000, debug=False)
