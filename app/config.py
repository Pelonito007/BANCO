"""Configuración centralizada desde variables de entorno."""
import os
class Configuracion:
    SECRET_KEY=os.getenv('FLASK_SECRET_KEY') or 'solo-desarrollo-local-no-produccion'
    JSON_AS_ASCII=False
