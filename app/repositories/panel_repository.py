"""Consultas agregadas de SOLO LECTURA para el panel central."""
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL

# Define la clase PanelRepository.
class PanelRepository:
    """Nunca devuelve datos personales, saldos ni credenciales."""
    # Define la función   init  .
    def __init__(self, conexion=None):
        # Actualiza self._conexion.
        self._conexion = conexion or ConexionMySQL()

    # Define la función resumen.
    def resumen(self):
        # Administra el recurso mediante un contexto.
        with self._conexion.abrir() as bd:
            # Actualiza cursor.
            cursor = bd.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cursor.execute.
                cursor.execute('SELECT COUNT(*) AS total FROM sucursales WHERE id_sucursal IN (1,2)')
                # Actualiza sucursales.
                sucursales = cursor.fetchone()['total']
                # Ejecuta cursor.execute.
                cursor.execute('SELECT COUNT(*) AS total FROM directorio_clientes WHERE id_sucursal_origen IN (1,2)')
                # Actualiza clientes.
                clientes = cursor.fetchone()['total']
                # Ejecuta cursor.execute.
                cursor.execute('SELECT COUNT(*) AS total FROM directorio_cuentas WHERE id_sucursal IN (1,2)')
                # Actualiza cuentas.
                cuentas = cursor.fetchone()['total']
                # Ejecuta cursor.execute.
                cursor.execute('SHOW COLUMNS FROM transferencias')
                # Actualiza disponibles.
                disponibles={r['Field'] for r in cursor.fetchall()}
                # Actualiza campo.
                campo='id_sucursal_origen' if 'id_sucursal_origen' in disponibles else 'sucursal_origen' if 'sucursal_origen' in disponibles else None
                # Ejecuta cursor.execute.
                cursor.execute('SELECT COUNT(*) AS total FROM transferencias'+(f' WHERE `{campo}` IN (1,2)' if campo else ''))
                # Actualiza transferencias.
                transferencias = cursor.fetchone()['total']
                # Ejecuta cursor.execute.
                cursor.execute('SELECT id_sucursal, codigo_sucursal, nombre, gestor_bd, estado_sucursal FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal')
                # Actualiza listado.
                listado = cursor.fetchall()
                # Recorre los elementos de la colección.
                for fila in listado:
                    # Actualiza fila['codigo_sucursal'].
                    fila['codigo_sucursal']='BMT Central' if int(fila['id_sucursal'])==1 else 'BMT Otay'
                    # Evalúa la condición antes de continuar.
                    if int(fila['id_sucursal'])==1:
                        # Actualiza fila['nombre'].
                        fila['nombre']='Banco Central';fila['gestor_bd']='MySQL'
                    elif int(fila['id_sucursal'])==2:
                        # Actualiza fila['nombre'].
                        fila['nombre']='Sucursal Otay';fila['gestor_bd']='SQL Server Express'
                # Devuelve el resultado al código que llamó la función.
                return {'sucursales':sucursales,'clientes':clientes,'cuentas':cuentas,'transferencias':transferencias,'listado':listado}
            finally:
                # Ejecuta cursor.close.
                cursor.close()
