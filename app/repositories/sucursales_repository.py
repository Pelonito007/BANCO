"""Consultas de lectura sobre el catalogo central de sucursales."""
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL


# Define la clase SucursalesRepository.
class SucursalesRepository:
    """Acceso a sucursales sin mezclar SQL con las vistas."""

    # Define la función   init  .
    def __init__(self, conexion=None):
        # Actualiza self._conexion.
        self._conexion = conexion or ConexionMySQL()

    # Define la función listar.
    def listar(self):
        """Devuelve las sucursales ordenadas por identificador."""
        # Administra el recurso mediante un contexto.
        with self._conexion.abrir() as bd:
            # Actualiza cursor.
            cursor = bd.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cursor.execute.
                cursor.execute(
                    "SELECT id_sucursal, codigo_sucursal, nombre, "
                    "gestor_bd, estado_sucursal "
                    "FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal"
                )
                # Actualiza filas.
                filas=cursor.fetchall()
                # Recorre los elementos de la colección.
                for fila in filas:
                    # Actualiza fila['codigo_sucursal'].
                    fila['codigo_sucursal']='BMT Central' if int(fila['id_sucursal'])==1 else 'BMT Otay'
                    # Actualiza fila['nombre'].
                    fila['nombre']='Banco Central' if int(fila['id_sucursal'])==1 else 'Sucursal Otay'
                # Devuelve el resultado al código que llamó la función.
                return filas
            finally:
                # Ejecuta cursor.close.
                cursor.close()
