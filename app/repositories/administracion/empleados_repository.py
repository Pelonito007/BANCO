"""Consultas y altas transaccionales de empleados del Banco Central."""
from uuid import uuid4
from werkzeug.security import generate_password_hash
from app.repositories.conexion.conexion_mysql import ConexionMySQL

class EsquemaIncompatible(Exception):
    pass

class EmpleadosRepository:
    CAMPOS = {'id_empleado_global','id_sucursal','nombre','apellido_paterno',
              'apellido_materno','puesto','correo','estado_empleado','fecha_registro'}

    def __init__(self, conexion=None):
        self.conexion=conexion or ConexionMySQL()

    @staticmethod
    def columnas(cursor,tabla):
        if tabla not in {'directorio_empleados','usuarios','roles','sucursales'}:
            raise ValueError('Tabla no permitida')
        cursor.execute(f'SHOW COLUMNS FROM {tabla}')
        return {fila['Field'] if isinstance(fila,dict) else fila[0] for fila in cursor.fetchall()}

    def listar(self):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                columnas=self.columnas(cur,'directorio_empleados')
                if not self.CAMPOS.issubset(columnas):
                    raise EsquemaIncompatible('El directorio de empleados tiene columnas distintas a las previstas. Revisa README.md.')
                cur.execute("""SELECT e.id_empleado_global,e.nombre,e.apellido_paterno,
                    e.apellido_materno,e.puesto,e.correo,e.estado_empleado,
                    CASE e.id_sucursal WHEN 1 THEN 'Banco Central' WHEN 2 THEN 'Sucursal Otay' END AS sucursal FROM directorio_empleados e
                    LEFT JOIN sucursales s ON s.id_sucursal=e.id_sucursal
                    WHERE e.id_sucursal IN (1,2) ORDER BY e.nombre,e.apellido_paterno LIMIT 500""")
                return cur.fetchall()
            finally: cur.close()

    def sucursales(self):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute('SELECT id_sucursal,nombre FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal')
                filas=cur.fetchall()
                for fila in filas:
                    fila['nombre']='Banco Central' if int(fila['id_sucursal'])==1 else 'Sucursal Otay'
                return filas
            finally: cur.close()

    def crear(self,datos):
        """Crea empleado y su usuario en una sola transacción."""
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                if not self.CAMPOS.issubset(self.columnas(cur,'directorio_empleados')):
                    raise EsquemaIncompatible('El esquema de empleados no coincide con esta versión.')
                id_emp=str(uuid4())
                cur.execute("""INSERT INTO directorio_empleados
                    (id_empleado_global,id_sucursal,nombre,apellido_paterno,
                    apellido_materno,puesto,correo,estado_empleado,fecha_registro)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NOW())""",
                    (id_emp,datos['id_sucursal'],datos['nombre'],datos['apellido_paterno'],
                     datos['apellido_materno'],datos['puesto'],datos['correo'],'ACTIVO'))
                if datos['crear_usuario']:
                    columnas=self.columnas(cur,'usuarios')
                    necesarios={'id_rol','id_empleado_global','id_cliente_global','usuario','correo',
                                'password_hash','tipo_usuario','estado'}
                    if not necesarios.issubset(columnas):
                        raise EsquemaIncompatible('La tabla usuarios no contiene los campos esperados.')
                    cur.execute('SELECT id_rol FROM roles WHERE UPPER(nombre)=%s LIMIT 1',(datos['rol'],))
                    fila=cur.fetchone()
                    if not fila:
                        raise ValueError('No existe el rol seleccionado en MySQL.')
                    cur.execute("""INSERT INTO usuarios
                        (id_rol,id_empleado_global,id_cliente_global,usuario,correo,password_hash,
                         tipo_usuario,estado,fecha_registro)
                        VALUES (%s,%s,NULL,%s,%s,%s,%s,%s,NOW())""",
                        (fila['id_rol'],id_emp,datos['usuario'],datos['correo'],
                         generate_password_hash(datos['password']), 'EMPLEADO','ACTIVO'))
                cn.commit()
                return id_emp
            except Exception:
                cn.rollback()
                raise
            finally: cur.close()
