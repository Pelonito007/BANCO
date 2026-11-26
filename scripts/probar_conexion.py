"""Diagnostico de acceso a MySQL, independiente del servidor web."""
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Importa las dependencias necesarias para este módulo.
import sys

# Importa las dependencias necesarias para este módulo.
from dotenv import load_dotenv
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error

# Permite ejecutar el archivo desde cualquier directorio.
raiz = Path(__file__).resolve().parents[1]
# Ejecuta sys.path.insert.
sys.path.insert(0, str(raiz))
# Ejecuta load_dotenv.
load_dotenv(raiz / ".env")

# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.repositories.sucursales_repository import SucursalesRepository


# Define la función main.
def main():
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as conexion:
            # Actualiza cursor.
            cursor = conexion.cursor()
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cursor.execute.
                cursor.execute("SELECT DATABASE()")
                # Ejecuta print.
                print("Conexion correcta. Base:", cursor.fetchone()[0])
                # Ejecuta cursor.execute.
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'"
                )
                # Ejecuta print.
                print("Tablas encontradas:", cursor.fetchone()[0])
            finally:
                # Ejecuta cursor.close.
                cursor.close()

        # Actualiza sucursales.
        sucursales = SucursalesRepository().listar()
        # Ejecuta print.
        print("Sucursales registradas:", len(sucursales))
        # Recorre los elementos de la colección.
        for sucursal in sucursales:
            # Ejecuta print.
            print("-", sucursal["nombre"], "|", sucursal["gestor_bd"])

    except (Error, ValueError) as error:
        # Ejecuta print.
        print("No se pudo conectar o consultar MySQL.")
        # Ejecuta print.
        print("Detalle:", error)
        # Interrumpe la operación y comunica el error.
        raise SystemExit(1) from None


# Evalúa la condición antes de continuar.
if __name__ == "__main__":
    # Ejecuta main.
    main()
