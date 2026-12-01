"""Conexiones MySQL del Banco Central. Sin contraseñas en el código."""
import os
from pathlib import Path
from contextlib import contextmanager
import mysql.connector
from dotenv import load_dotenv

class ConexionMySQL:
    """Abre y cierra conexiones con configuración centralizada."""
    def __init__(self):
        ruta_env = Path(__file__).resolve().parents[3] / '.env'
        load_dotenv(dotenv_path=ruta_env, override=True)
        self._configuracion = {
            'host': os.getenv('DB_HOST', '127.0.0.1'),
            'port': int(os.getenv('DB_PORT', '3306')),
            'database': os.getenv('DB_NAME', 'bancotijuanacentral'),
            'user': os.getenv('DB_USER', 'root'),
            'password': os.getenv('DB_PASSWORD', ''),
            'connection_timeout': 5,
        }

    @contextmanager
    def abrir(self):
        conexion = mysql.connector.connect(**self._configuracion)
        try:
            yield conexion
        finally:
            conexion.close()
