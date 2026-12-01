"""Consulta personal de cuentas, saldo, movimientos y tarjetas.

El usuario CLIENTE no puede generar transferencias ni operar fondos.
Las tres consultas restringen por su id_cliente_global obtenido de usuarios.
"""
import logging
from flask import Blueprint, render_template, session, make_response
from mysql.connector import Error
from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.services.seguridad.permisos import requiere_rol

LOG=logging.getLogger(__name__)
cliente_bp=Blueprint('cliente',__name__,url_prefix='/cliente')


@cliente_bp.get('/')
@requiere_rol('CLIENTE')
def inicio():
    cuentas=[];movimientos=[];tarjetas=[];error=None; titular=None
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute("SELECT u.id_cliente_global, CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) AS titular FROM usuarios u JOIN directorio_clientes p USING(id_cliente_global) WHERE u.id_usuario=%s",(session['usuario_id'],))
                usuario=cur.fetchone()
                cliente=usuario['id_cliente_global'] if usuario else None
                if cliente:
                    titular=usuario['titular']
                    from app.repositories.sucursales.vistas_directorio import FUENTES
                    cur.execute('SELECT c.numero_cuenta,c.id_sucursal,c.estatus,r.saldo,r.fecha_sincronizacion FROM directorio_cuentas c LEFT JOIN ('+FUENTES['saldos']+') r ON r.id_cuenta_global=c.id_cuenta_global AND r.id_sucursal=c.id_sucursal WHERE c.id_cliente_global=%s AND c.id_sucursal IN (1,2) ORDER BY c.numero_cuenta',(cliente,))
                    cuentas=cur.fetchall()
                    cur.execute('SELECT m.monto,m.descripcion,m.fecha_movimiento AS fecha,m.saldo_posterior,c.numero_cuenta,t.nombre AS tipo FROM ('+FUENTES['movimientos']+') m JOIN directorio_cuentas c USING(id_cuenta_global) JOIN tipos_movimiento t USING(id_tipo_movimiento) WHERE c.id_cliente_global=%s AND c.id_sucursal=m.id_sucursal ORDER BY fecha DESC LIMIT 50',(cliente,))
                    movimientos=cur.fetchall()
                    cur.execute('SELECT t.id_tarjeta_global,t.ultimos_cuatro,t.tipo,t.estatus,c.numero_cuenta,t.id_sucursal,t.fecha_sincronizacion,r.saldo,k.limite_credito,k.saldo_utilizado,k.credito_disponible FROM ('+FUENTES['tarjetas']+') t JOIN directorio_cuentas c USING(id_cuenta_global) LEFT JOIN ('+FUENTES['saldos']+') r ON r.id_cuenta_global=c.id_cuenta_global AND r.id_sucursal=c.id_sucursal LEFT JOIN ('+FUENTES['creditos']+') k ON k.id_tarjeta_global=t.id_tarjeta_global AND k.id_sucursal=t.id_sucursal WHERE c.id_cliente_global=%s AND c.id_sucursal=t.id_sucursal ORDER BY t.id_sucursal,t.tipo,t.ultimos_cuatro',(cliente,))
                    tarjetas=cur.fetchall()
                    from app.services.tarjetas_creditos.numeracion_tarjetas import numero_para_tarjeta, formatear
                    try:
                        for tarjeta in tarjetas:
                            tarjeta['numero_visible']=formatear(numero_para_tarjeta(cur,tarjeta))
                        cn.commit()
                    except (Error,ValueError):
                        cn.rollback()
                        for tarjeta in tarjetas:
                            tarjeta.pop('numero_visible',None)
                        LOG.warning('No se pudo asignar numeración de tarjetas')
                        error='No se pudo consultar la numeración completa. Verifica la instalación del módulo de tarjetas.' 
            finally:cur.close()
    except (Error,OSError):
        LOG.exception('Fallo de consulta personal del cliente')
        error='No se pudo consultar toda tu información. Revisa si las réplicas de Otay están actualizadas.'
    respuesta=make_response(render_template('cliente/inicio.html',cuentas=cuentas,movimientos=movimientos,tarjetas=tarjetas,error=error,titular=titular))
    respuesta.headers['Cache-Control']='no-store'
    return respuesta
