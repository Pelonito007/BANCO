"""Consultas y altas transaccionales de empleados del Banco Central."""
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4
# Importa las dependencias necesarias para este módulo.
from werkzeug.security import generate_password_hash
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL

# Define la clase EsquemaIncompatible.
class EsquemaIncompatible(Exception):
    pass

# Define la clase EmpleadosRepository.
class EmpleadosRepository:
    # Actualiza CAMPOS.
    CAMPOS = {'id_empleado_global','id_sucursal','nombre','apellido_paterno',
              'apellido_materno','puesto','correo','estado_empleado','fecha_registro'}

    # Define la función   init  .
    def __init__(self, conexion=None):
        # Actualiza self.conexion.
        self.conexion=conexion or ConexionMySQL()

    # Define la función columnas.
    @staticmethod
    def columnas(cursor,tabla):
        # Evalúa la condición antes de continuar.
        if tabla not in {'directorio_empleados','usuarios','roles','sucursales'}:
            # Interrumpe la operación y comunica el error.
            raise ValueError('Tabla no permitida')
        # Ejecuta cursor.execute.
        cursor.execute(f'SHOW COLUMNS FROM {tabla}')
        # Devuelve el resultado al código que llamó la función.
        return {fila['Field'] if isinstance(fila,dict) else fila[0] for fila in cursor.fetchall()}

    # Define la función listar.
    def listar(self):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza columnas.
                columnas=self.columnas(cur,'directorio_empleados')
                # Evalúa la condición antes de continuar.
                if not self.CAMPOS.issubset(columnas):
                    # Interrumpe la operación y comunica el error.
                    raise EsquemaIncompatible('El directorio de empleados tiene columnas distintas a las previstas. Revisa README.md.')
                # Ejecuta cur.execute.
                cur.execute("""SELECT e.id_empleado_global,e.nombre,e.apellido_paterno,
                    e.apellido_materno,e.puesto,e.correo,e.estado_empleado,
                    CASE e.id_sucursal WHEN 1 THEN 'Banco Central' WHEN 2 THEN 'Sucursal Otay' END AS sucursal FROM directorio_empleados e
                    LEFT JOIN sucursales s ON s.id_sucursal=e.id_sucursal
                    WHERE e.id_sucursal IN (1,2) ORDER BY e.nombre,e.apellido_paterno LIMIT 500""")
                # Devuelve el resultado al código que llamó la función.
                return cur.fetchall()
            finally: cur.close()

    # Define la función sucursales.
    def sucursales(self):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT id_sucursal,nombre FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal')
                # Actualiza filas.
                filas=cur.fetchall()
                # Recorre los elementos de la colección.
                for fila in filas:
                    # Actualiza fila['nombre'].
                    fila['nombre']='Banco Central' if int(fila['id_sucursal'])==1 else 'Sucursal Otay'
                # Devuelve el resultado al código que llamó la función.
                return filas
            finally: cur.close()

    # Define la función crear.
    def crear(self,datos):
        """Crea empleado y su usuario en una sola transacción."""
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Evalúa la condición antes de continuar.
                if not self.CAMPOS.issubset(self.columnas(cur,'directorio_empleados')):
                    # Interrumpe la operación y comunica el error.
                    raise EsquemaIncompatible('El esquema de empleados no coincide con esta versión.')
                # Actualiza id_emp.
                id_emp=str(uuid4())
                # Ejecuta cur.execute.
                cur.execute("""INSERT INTO directorio_empleados
                    (id_empleado_global,id_sucursal,nombre,apellido_paterno,
                    apellido_materno,puesto,correo,estado_empleado,fecha_registro)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NOW())""",
                    (id_emp,datos['id_sucursal'],datos['nombre'],datos['apellido_paterno'],
                     datos['apellido_materno'],datos['puesto'],datos['correo'],'ACTIVO'))
                # Evalúa la condición antes de continuar.
                if datos['crear_usuario']:
                    # Actualiza columnas.
                    columnas=self.columnas(cur,'usuarios')
                    # Actualiza necesarios.
                    necesarios={'id_rol','id_empleado_global','id_cliente_global','usuario','correo',
                                'password_hash','tipo_usuario','estado'}
                    # Evalúa la condición antes de continuar.
                    if not necesarios.issubset(columnas):
                        # Interrumpe la operación y comunica el error.
                        raise EsquemaIncompatible('La tabla usuarios no contiene los campos esperados.')
                    # Ejecuta cur.execute.
                    cur.execute('SELECT id_rol FROM roles WHERE UPPER(nombre)=%s LIMIT 1',(datos['rol'],))
                    # Actualiza fila.
                    fila=cur.fetchone()
                    # Evalúa la condición antes de continuar.
                    if not fila:
                        # Interrumpe la operación y comunica el error.
                        raise ValueError('No existe el rol seleccionado en MySQL.')
                    # Ejecuta cur.execute.
                    cur.execute("""INSERT INTO usuarios
                        (id_rol,id_empleado_global,id_cliente_global,usuario,correo,password_hash,
                         tipo_usuario,estado,fecha_registro)
                        VALUES (%s,%s,NULL,%s,%s,%s,%s,%s,NOW())""",
                        (fila['id_rol'],id_emp,datos['usuario'],datos['correo'],
                         generate_password_hash(datos['password']), 'EMPLEADO','ACTIVO'))
                # Ejecuta cn.commit.
                cn.commit()
                # Devuelve el resultado al código que llamó la función.
                return id_emp
            except Exception:
                # Ejecuta cn.rollback.
                cn.rollback()
                # Interrumpe la operación y comunica el error.
                raise
            finally: cur.close()
