"""Diagnostico de acceso a MySQL, independiente del servidor web."""
from pathlib import Path
import sys

from dotenv import load_dotenv
from mysql.connector import Error

# Permite ejecutar el archivo desde cualquier directorio.
raiz = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(raiz))
load_dotenv(raiz / ".env")

from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.repositories.sucursales.sucursales_repository import SucursalesRepository


def main():
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as conexion:
            cursor = conexion.cursor()
            try:
                cursor.execute("SELECT DATABASE()")
                print("Conexion correcta. Base:", cursor.fetchone()[0])
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'"
                )
                print("Tablas encontradas:", cursor.fetchone()[0])
            finally:
                cursor.close()

        sucursales = SucursalesRepository().listar()
        print("Sucursales registradas:", len(sucursales))
        for sucursal in sucursales:
            print("-", sucursal["nombre"], "|", sucursal["gestor_bd"])

    except (Error, ValueError) as error:
        print("No se pudo conectar o consultar MySQL.")
        print("Detalle:", error)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
