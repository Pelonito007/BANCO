"""Consulta personal de cuentas, saldo, movimientos y tarjetas.

El usuario CLIENTE no puede generar transferencias ni operar fondos.
Las tres consultas restringen por su id_cliente_global obtenido de usuarios.
"""
# Importa las dependencias necesarias para este módulo.
import logging
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint, render_template, session, make_response
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.services.permisos import requiere_rol

# Actualiza LOG.
LOG=logging.getLogger(__name__)
# Actualiza cliente_bp.
cliente_bp=Blueprint('cliente',__name__,url_prefix='/cliente')


# Define la función inicio.
@cliente_bp.get('/')
@requiere_rol('CLIENTE')
def inicio():
    # Actualiza cuentas.
    cuentas=[];movimientos=[];tarjetas=[];error=None; titular=None
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute("SELECT u.id_cliente_global, CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) AS titular FROM usuarios u JOIN directorio_clientes p USING(id_cliente_global) WHERE u.id_usuario=%s",(session['usuario_id'],))
                # Actualiza usuario.
                usuario=cur.fetchone()
                # Actualiza cliente.
                cliente=usuario['id_cliente_global'] if usuario else None
                # Evalúa la condición antes de continuar.
                if cliente:
                    # Actualiza titular.
                    titular=usuario['titular']
                    # Importa las dependencias necesarias para este módulo.
                    from app.repositories.vistas_directorio import FUENTES
                    # Ejecuta cur.execute.
                    cur.execute('SELECT c.numero_cuenta,c.id_sucursal,c.estatus,r.saldo,r.fecha_sincronizacion FROM directorio_cuentas c LEFT JOIN ('+FUENTES['saldos']+') r ON r.id_cuenta_global=c.id_cuenta_global AND r.id_sucursal=c.id_sucursal WHERE c.id_cliente_global=%s AND c.id_sucursal IN (1,2) ORDER BY c.numero_cuenta',(cliente,))
                    # Actualiza cuentas.
                    cuentas=cur.fetchall()
                    # Ejecuta cur.execute.
                    cur.execute('SELECT m.monto,m.descripcion,m.fecha_movimiento AS fecha,m.saldo_posterior,c.numero_cuenta,t.nombre AS tipo FROM ('+FUENTES['movimientos']+') m JOIN directorio_cuentas c USING(id_cuenta_global) JOIN tipos_movimiento t USING(id_tipo_movimiento) WHERE c.id_cliente_global=%s AND c.id_sucursal=m.id_sucursal ORDER BY fecha DESC LIMIT 50',(cliente,))
                    # Actualiza movimientos.
                    movimientos=cur.fetchall()
                    # Ejecuta cur.execute.
                    cur.execute('SELECT t.id_tarjeta_global,t.ultimos_cuatro,t.tipo,t.estatus,c.numero_cuenta,t.id_sucursal,t.fecha_sincronizacion,r.saldo,k.limite_credito,k.saldo_utilizado,k.credito_disponible FROM ('+FUENTES['tarjetas']+') t JOIN directorio_cuentas c USING(id_cuenta_global) LEFT JOIN ('+FUENTES['saldos']+') r ON r.id_cuenta_global=c.id_cuenta_global AND r.id_sucursal=c.id_sucursal LEFT JOIN ('+FUENTES['creditos']+') k ON k.id_tarjeta_global=t.id_tarjeta_global AND k.id_sucursal=t.id_sucursal WHERE c.id_cliente_global=%s AND c.id_sucursal=t.id_sucursal ORDER BY t.id_sucursal,t.tipo,t.ultimos_cuatro',(cliente,))
                    # Actualiza tarjetas.
                    tarjetas=cur.fetchall()
                    # Importa las dependencias necesarias para este módulo.
                    from app.services.numeracion_tarjetas import numero_para_tarjeta, formatear
                    # Ejecuta el bloque con manejo de excepciones.
                    try:
                        # Recorre los elementos de la colección.
                        for tarjeta in tarjetas:
                            # Actualiza tarjeta['numero_visible'].
                            tarjeta['numero_visible']=formatear(numero_para_tarjeta(cur,tarjeta))
                        # Ejecuta cn.commit.
                        cn.commit()
                    except (Error,ValueError):
                        # Ejecuta cn.rollback.
                        cn.rollback()
                        # Recorre los elementos de la colección.
                        for tarjeta in tarjetas:
                            # Ejecuta tarjeta.pop.
                            tarjeta.pop('numero_visible',None)
                        # Ejecuta LOG.warning.
                        LOG.warning('No se pudo asignar numeración de tarjetas')
                        # Actualiza error.
                        error='No se pudo consultar la numeración completa. Verifica la instalación del módulo de tarjetas.' 
            finally:cur.close()
    except (Error,OSError):
        # Ejecuta LOG.exception.
        LOG.exception('Fallo de consulta personal del cliente')
        # Actualiza error.
        error='No se pudo consultar toda tu información. Revisa si las réplicas de Otay están actualizadas.'
    # Actualiza respuesta.
    respuesta=make_response(render_template('cliente/inicio.html',cuentas=cuentas,movimientos=movimientos,tarjetas=tarjetas,error=error,titular=titular))
    # Actualiza respuesta.headers['Cache-Control'].
    respuesta.headers['Cache-Control']='no-store'
    # Devuelve el resultado al código que llamó la función.
    return respuesta
