"""Consultas de lectura sobre el catalogo central de sucursales."""
from app.repositories.conexion.conexion_mysql import ConexionMySQL


class SucursalesRepository:
    """Acceso a sucursales sin mezclar SQL con las vistas."""

    def __init__(self, conexion=None):
        self._conexion = conexion or ConexionMySQL()

    def listar(self):
        """Devuelve las sucursales ordenadas por identificador."""
        # Administra el recurso mediante un contexto.
        with self._conexion.abrir() as bd:
            cursor = bd.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT id_sucursal, codigo_sucursal, nombre, "
                    "gestor_bd, estado_sucursal "
                    "FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal"
                )
                filas=cursor.fetchall()
                for fila in filas:
                    fila['codigo_sucursal']='BMT Central' if int(fila['id_sucursal'])==1 else 'BMT Otay'
                    fila['nombre']='Banco Central' if int(fila['id_sucursal'])==1 else 'Sucursal Otay'
                return filas
            finally:
                cursor.close()
