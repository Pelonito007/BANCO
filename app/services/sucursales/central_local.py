from uuid import uuid4
from decimal import Decimal
from datetime import date, timedelta
from app.repositories.conexion.conexion_mysql import ConexionMySQL

def movimiento(cur, cuenta, tipo, monto, usuario, referencia, transferencia=None):
    cur.execute('SELECT a.saldo,d.estatus FROM central_cuentas a JOIN directorio_cuentas d USING(id_cuenta_global) WHERE a.id_cuenta_global=%s AND d.id_sucursal=1 FOR UPDATE',(cuenta,))
    r=cur.fetchone()
    if not r or r['estatus']!='ACTIVA': raise ValueError('Cuenta central no activa o sin saldo inicial verificado')
    cur.execute('SELECT id_tipo_movimiento FROM tipos_movimiento WHERE UPPER(nombre)=%s AND estado=\'ACTIVO\'',(tipo,))
    t=cur.fetchone()
    if not t: raise ValueError('Falta tipo de movimiento '+tipo)
    anterior=r['saldo']; posterior=anterior + monto if tipo in ('DEPOSITO','TRANSFERENCIA_ENTRADA') else anterior-monto
    if posterior<0 or posterior>Decimal('9999999999999.99'): raise ValueError('Saldo insuficiente o fuera de rango')
    cur.execute('UPDATE central_cuentas SET saldo=%s,version_dato=version_dato+1 WHERE id_cuenta_global=%s',(posterior,cuenta))
    cur.execute('INSERT INTO central_movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,id_transferencia,id_usuario,referencia_operacion,monto,saldo_anterior,saldo_posterior,descripcion) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(str(uuid4()),cuenta,t['id_tipo_movimiento'],transferencia,usuario,referencia,monto,anterior,posterior,tipo))

def operar(cuenta,tipo,monto,usuario):
    if tipo not in ('DEPOSITO','RETIRO'): raise ValueError('Operación inválida')
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur=cn.cursor(dictionary=True)
        try:
            movimiento(cur,cuenta,tipo,monto,usuario,str(uuid4()));cn.commit()
        except Exception:cn.rollback();raise
        finally:cur.close()

def tarjeta(cur,datos,usuario):
    cuenta=datos['id_cuenta_global']; tipo=datos['tipo']
    cur.execute('SELECT d.estatus FROM central_cuentas a JOIN directorio_cuentas d USING(id_cuenta_global) WHERE a.id_cuenta_global=%s AND d.id_sucursal=1 FOR UPDATE',(cuenta,))
    r=cur.fetchone()
    if not r or r['estatus']!='ACTIVA':raise ValueError('Cuenta central no activa')
    cur.execute('SELECT id_tarjeta_global FROM central_tarjetas WHERE id_tarjeta_global=%s',(datos['id_tarjeta_global'],))
    if cur.fetchone():return {'estado':'YA_EXISTE'}
    cur.execute('SELECT t.id_tarjeta_global FROM central_tarjetas t JOIN directorio_cuentas d ON d.id_cuenta_global=t.id_cuenta_global WHERE d.id_cliente_global=(SELECT id_cliente_global FROM directorio_cuentas WHERE id_cuenta_global=%s) AND t.tipo=%s AND t.estatus<>\'CANCELADA\'',(cuenta,tipo))
    if cur.fetchone():raise ValueError('Ya existe una tarjeta de este tipo')
    hoy=date.today()
    cur.execute('INSERT INTO central_tarjetas (id_tarjeta_global,id_cuenta_global,ultimos_cuatro,tipo,fecha_emision,fecha_vencimiento) VALUES (%s,%s,%s,%s,%s,%s)',(datos['id_tarjeta_global'],cuenta,datos['ultimos_cuatro'],tipo,hoy,hoy+timedelta(days=1095)))
    if tipo=='CREDITO':cur.execute('INSERT INTO central_creditos (id_credito_global,id_tarjeta_global,id_usuario_autorizador,limite_credito) VALUES (%s,%s,%s,%s)',(datos['id_credito_global'],datos['id_tarjeta_global'],usuario,datos['limite_credito']))
    return {'estado':'EMITIDA'}
