"""Configuración centralizada desde variables de entorno."""
# Importa las dependencias necesarias para este módulo.
import os
# Define la clase Configuracion.
class Configuracion:
    # Actualiza SECRET_KEY.
    SECRET_KEY=os.getenv('FLASK_SECRET_KEY') or 'solo-desarrollo-local-no-produccion'
    # Actualiza JSON_AS_ASCII.
    JSON_AS_ASCII=False
