"""Rutas de entrada y estado general local."""
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint,redirect,session,url_for,render_template
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Actualiza publico_bp.
publico_bp=Blueprint('publico',__name__)

# Define la función inicio.
@publico_bp.get('/')
def inicio():
    # Evalúa la condición antes de continuar.
    if not session.get('usuario_id'):return redirect(url_for('autenticacion.login'))
    # Importa las dependencias necesarias para este módulo.
    from app.services.alcance import es_central
    # Evalúa la condición antes de continuar.
    if es_central():return redirect(url_for('central.dashboard'))
    # Evalúa la condición antes de continuar.
    if session.get('rol')=='CLIENTE':return redirect(url_for('cliente.inicio'))
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('publico.portal_sucursal'))

# Define la función portal sucursal.
@publico_bp.get('/mi-portal')
def portal_sucursal():
    # Evalúa la condición antes de continuar.
    if not session.get('usuario_id'):return redirect(url_for('autenticacion.login'))
    # Evalúa la condición antes de continuar.
    if session.get('rol') not in ('GERENTE','CAJERO'):
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('publico.inicio'))
    # Actualiza datos.
    datos={'clientes':None,'cuentas':None,'saldos':None};error=None
    # Actualiza sucursal.
    sucursal=session.get('sucursal_id')
    # Evalúa la condición antes de continuar.
    if str(sucursal) not in ('1','2'):error='Tu usuario no tiene una sucursal asignada; solicita revisión al Administrador.'
    else:
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Administra el recurso mediante un contexto.
            with ConexionMySQL().abrir() as cn:
                # Actualiza cur.
                cur=cn.cursor(dictionary=True)
                # Ejecuta cur.execute.
                cur.execute('SELECT COUNT(*) AS total FROM directorio_clientes WHERE id_sucursal_origen=%s',(sucursal,))
                # Actualiza datos['clientes'].
                datos['clientes']=cur.fetchone()['total']
                # Ejecuta cur.execute.
                cur.execute('SELECT COUNT(*) AS total FROM directorio_cuentas WHERE id_sucursal=%s',(sucursal,))
                # Actualiza datos['cuentas'].
                datos['cuentas']=cur.fetchone()['total']
                # Evalúa la condición antes de continuar.
                if str(sucursal)=='1':
                    # Ejecuta cur.execute.
                    cur.execute('SELECT COUNT(*) AS total FROM central_cuentas')
                else:
                    # Ejecuta cur.execute.
                    cur.execute('SELECT COUNT(*) AS total FROM replica_cuentas WHERE id_sucursal=%s',(sucursal,))
                # Actualiza datos['saldos'].
                datos['saldos']=cur.fetchone()['total']
                # Ejecuta cur.close.
                cur.close()
        except (Error,OSError):error='No se pudo consultar la información local de la sucursal.'
    # Devuelve el resultado al código que llamó la función.
    return render_template('sucursal/inicio.html',datos=datos,error=error)

# Define la función salud.
@publico_bp.get('/api/salud')
def salud():
    # No divulgar disponibilidad de MySQL ni detalles de servidor al público.
    return {'estado':'ok','servicio':'banco-municipal-tijuana'},200
