"""Conexiones MySQL del Banco Central. Sin contraseñas en el código."""
# Importa las dependencias necesarias para este módulo.
import os
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Importa las dependencias necesarias para este módulo.
from contextlib import contextmanager
# Importa las dependencias necesarias para este módulo.
import mysql.connector
# Importa las dependencias necesarias para este módulo.
from dotenv import load_dotenv

# Define la clase ConexionMySQL.
class ConexionMySQL:
    """Abre y cierra conexiones con configuración centralizada."""
    # Define la función   init  .
    def __init__(self):
        # Actualiza ruta_env.
        ruta_env = Path(__file__).resolve().parents[2] / '.env'
        # Ejecuta load_dotenv.
        load_dotenv(dotenv_path=ruta_env, override=True)
        # Actualiza self._configuracion.
        self._configuracion = {
            'host': os.getenv('DB_HOST', '127.0.0.1'),
            'port': int(os.getenv('DB_PORT', '3306')),
            'database': os.getenv('DB_NAME', 'bancotijuanacentral'),
            'user': os.getenv('DB_USER', 'root'),
            'password': os.getenv('DB_PASSWORD', ''),
            'connection_timeout': 5,
        }

    # Define la función abrir.
    @contextmanager
    def abrir(self):
        # Actualiza conexion.
        conexion = mysql.connector.connect(**self._configuracion)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            yield conexion
        finally:
            # Ejecuta conexion.close.
            conexion.close()
