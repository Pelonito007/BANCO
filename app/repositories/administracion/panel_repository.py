"""Consultas agregadas de SOLO LECTURA para el panel central."""
from app.repositories.conexion.conexion_mysql import ConexionMySQL

class PanelRepository:
    """Nunca devuelve datos personales, saldos ni credenciales."""
    def __init__(self, conexion=None):
        self._conexion = conexion or ConexionMySQL()

    def resumen(self):
        # Administra el recurso mediante un contexto.
        with self._conexion.abrir() as bd:
            cursor = bd.cursor(dictionary=True)
            try:
                cursor.execute('SELECT COUNT(*) AS total FROM sucursales WHERE id_sucursal IN (1,2)')
                sucursales = cursor.fetchone()['total']
                cursor.execute('SELECT COUNT(*) AS total FROM directorio_clientes WHERE id_sucursal_origen IN (1,2)')
                clientes = cursor.fetchone()['total']
                cursor.execute('SELECT COUNT(*) AS total FROM directorio_cuentas WHERE id_sucursal IN (1,2)')
                cuentas = cursor.fetchone()['total']
                cursor.execute('SHOW COLUMNS FROM transferencias')
                disponibles={r['Field'] for r in cursor.fetchall()}
                campo='id_sucursal_origen' if 'id_sucursal_origen' in disponibles else 'sucursal_origen' if 'sucursal_origen' in disponibles else None
                cursor.execute('SELECT COUNT(*) AS total FROM transferencias'+(f' WHERE `{campo}` IN (1,2)' if campo else ''))
                transferencias = cursor.fetchone()['total']
                cursor.execute('SELECT id_sucursal, codigo_sucursal, nombre, gestor_bd, estado_sucursal FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal')
                listado = cursor.fetchall()
                for fila in listado:
                    fila['codigo_sucursal']='BMT Central' if int(fila['id_sucursal'])==1 else 'BMT Otay'
                    if int(fila['id_sucursal'])==1:
                        fila['nombre']='Banco Central';fila['gestor_bd']='MySQL'
                    elif int(fila['id_sucursal'])==2:
                        fila['nombre']='Sucursal Otay';fila['gestor_bd']='SQL Server Express'
                return {'sucursales':sucursales,'clientes':clientes,'cuentas':cuentas,'transferencias':transferencias,'listado':listado}
            finally:
                cursor.close()
