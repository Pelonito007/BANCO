"""Repositorio de usuarios para autenticación; acepta cursores diccionario."""
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL

# Define la clase UsuariosRepository.
class UsuariosRepository:
    # Define la función   init  .
    def __init__(self, conexion=None):
        # Actualiza self.conexion.
        self.conexion = conexion or ConexionMySQL()

    # Define la función  columnas.
    @staticmethod
    def _columnas(cursor):
        # Ejecuta cursor.execute.
        cursor.execute('SHOW COLUMNS FROM usuarios')
        # Devuelve el resultado al código que llamó la función.
        return {fila['Field'] if isinstance(fila,dict) else fila[0] for fila in cursor.fetchall()}

    # Define la función buscar por identificador.
    def buscar_por_identificador(self, identificador):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as conexion:
            # Actualiza cursor.
            cursor = conexion.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza columnas.
                columnas = self._columnas(cursor)
                # Actualiza columna.
                columna = 'correo_acceso' if 'correo_acceso' in columnas else 'correo'
                # Actualiza por_usuario.
                por_usuario = ' OR u.usuario=%s' if 'usuario' in columnas else ''
                # Actualiza estado.
                estado = 'u.activo' if 'activo' in columnas else 'u.estado'
                # Actualiza tipo.
                tipo = 'u.tipo_usuario' if 'tipo_usuario' in columnas else "'EMPLEADO' AS tipo_usuario"
                # Actualiza sql.
                sql = (f'SELECT u.id_usuario,u.password_hash,{tipo}, '
                       f'{estado} AS estado_acceso,r.nombre AS rol '
                       f'FROM usuarios u JOIN roles r ON r.id_rol=u.id_rol '
                       f'WHERE (u.{columna}=%s{por_usuario}) LIMIT 1')
                # Actualiza params.
                params=(identificador,identificador) if por_usuario else (identificador,)
                # Ejecuta cursor.execute.
                cursor.execute(sql,params)
                # Devuelve el resultado al código que llamó la función.
                return cursor.fetchone()
            finally:
                # Ejecuta cursor.close.
                cursor.close()

    # Define la función actualizar ultimo acceso.
    def actualizar_ultimo_acceso(self, id_usuario):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as conexion:
            # Actualiza cursor.
            cursor=conexion.cursor()
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza columnas.
                columnas=self._columnas(cursor)
                # Evalúa la condición antes de continuar.
                if 'ultimo_acceso' in columnas:
                    # Ejecuta cursor.execute.
                    cursor.execute('UPDATE usuarios SET ultimo_acceso=NOW() WHERE id_usuario=%s',(id_usuario,))
                    # Ejecuta conexion.commit.
                    conexion.commit()
            finally: cursor.close()
