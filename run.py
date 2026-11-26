"""Punto de entrada para desarrollo local del Banco Municipal de Tijuana."""
# Importa las dependencias necesarias para este módulo.
from app import crear_app

# Actualiza app.
app = crear_app()

# Evalúa la condición antes de continuar.
if __name__ == "__main__":
    # Solo desarrollo local. Nunca exponer debug en una red publica.
    app.run(host="127.0.0.1", port=5000, debug=False)
