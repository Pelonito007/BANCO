"""Repositorio de usuarios para autenticación; acepta cursores diccionario."""
from app.repositories.conexion.conexion_mysql import ConexionMySQL

class UsuariosRepository:
    def __init__(self, conexion=None):
        self.conexion = conexion or ConexionMySQL()

    @staticmethod
    def _columnas(cursor):
        cursor.execute('SHOW COLUMNS FROM usuarios')
        return {fila['Field'] if isinstance(fila,dict) else fila[0] for fila in cursor.fetchall()}

    def buscar_por_identificador(self, identificador):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                columnas = self._columnas(cursor)
                columna = 'correo_acceso' if 'correo_acceso' in columnas else 'correo'
                por_usuario = ' OR u.usuario=%s' if 'usuario' in columnas else ''
                estado = 'u.activo' if 'activo' in columnas else 'u.estado'
                tipo = 'u.tipo_usuario' if 'tipo_usuario' in columnas else "'EMPLEADO' AS tipo_usuario"
                sql = (f'SELECT u.id_usuario,u.password_hash,{tipo}, '
                       f'{estado} AS estado_acceso,r.nombre AS rol '
                       f'FROM usuarios u JOIN roles r ON r.id_rol=u.id_rol '
                       f'WHERE (u.{columna}=%s{por_usuario}) LIMIT 1')
                params=(identificador,identificador) if por_usuario else (identificador,)
                cursor.execute(sql,params)
                return cursor.fetchone()
            finally:
                cursor.close()

    def actualizar_ultimo_acceso(self, id_usuario):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as conexion:
            cursor=conexion.cursor()
            try:
                columnas=self._columnas(cursor)
                if 'ultimo_acceso' in columnas:
                    cursor.execute('UPDATE usuarios SET ultimo_acceso=NOW() WHERE id_usuario=%s',(id_usuario,))
                    conexion.commit()
            finally: cursor.close()
