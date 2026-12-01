"""Rutas de entrada y estado general local."""
from flask import Blueprint,redirect,session,url_for,render_template
from mysql.connector import Error
from app.repositories.conexion.conexion_mysql import ConexionMySQL
publico_bp=Blueprint('publico',__name__)

@publico_bp.get('/')
def inicio():
    if not session.get('usuario_id'):return redirect(url_for('autenticacion.login'))
    from app.services.seguridad.alcance import es_central
    if es_central():return redirect(url_for('central.dashboard'))
    if session.get('rol')=='CLIENTE':return redirect(url_for('cliente.inicio'))
    return redirect(url_for('publico.portal_sucursal'))

@publico_bp.get('/mi-portal')
def portal_sucursal():
    if not session.get('usuario_id'):return redirect(url_for('autenticacion.login'))
    if session.get('rol') not in ('GERENTE','CAJERO'):
        return redirect(url_for('publico.inicio'))
    datos={'clientes':None,'cuentas':None,'saldos':None};error=None
    sucursal=session.get('sucursal_id')
    if str(sucursal) not in ('1','2'):error='Tu usuario no tiene una sucursal asignada; solicita revisión al Administrador.'
    else:
        try:
            # Administra el recurso mediante un contexto.
            with ConexionMySQL().abrir() as cn:
                cur=cn.cursor(dictionary=True)
                cur.execute('SELECT COUNT(*) AS total FROM directorio_clientes WHERE id_sucursal_origen=%s',(sucursal,))
                datos['clientes']=cur.fetchone()['total']
                cur.execute('SELECT COUNT(*) AS total FROM directorio_cuentas WHERE id_sucursal=%s',(sucursal,))
                datos['cuentas']=cur.fetchone()['total']
                if str(sucursal)=='1':
                    cur.execute('SELECT COUNT(*) AS total FROM central_cuentas')
                else:
                    cur.execute('SELECT COUNT(*) AS total FROM replica_cuentas WHERE id_sucursal=%s',(sucursal,))
                datos['saldos']=cur.fetchone()['total']
                cur.close()
        except (Error,OSError):error='No se pudo consultar la información local de la sucursal.'
    return render_template('sucursal/inicio.html',datos=datos,error=error)

@publico_bp.get('/api/salud')
def salud():
    # No divulgar disponibilidad de MySQL ni detalles de servidor al público.
    return {'estado':'ok','servicio':'banco-municipal-tijuana'},200
