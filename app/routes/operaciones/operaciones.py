"""Operaciones académicas por libro mayor de cada sede.

Banco Central procesa depósitos/retiros en su servicio MySQL; Otay confirma
movimientos vía API SQL Server. Nunca escribir saldos en tablas de réplica.
"""
import logging
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for
from mysql.connector import Error
from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.routes.autenticacion.autenticacion import comprobar_csrf
from app.services.seguridad.permisos import requiere_rol
from app.services.seguridad.alcance import es_central, sucursales_permitidas
from app.services.sucursales.sucursales_api_service import SucursalesAPIService, SucursalAPIError

LOG=logging.getLogger(__name__)
operaciones_bp=Blueprint('operaciones',__name__,url_prefix='/sucursal')


def _destino_permitido(sucursal):
    """Otay es la única sucursal que tiene una API de movimientos confirmados."""
    if str(sucursal)=='1':return es_central() or (session.get('rol')=='CAJERO' and str(session.get('sucursal_id'))=='1')
    if str(sucursal)!='2':return False
    return es_central() or (session.get('rol') in ('GERENTE','CAJERO') and str(session.get('sucursal_id'))=='2')


def _cuentas(sucursal=2, buscar=""):
    """Directorio para la tabla, filtrable por nombre completo o número."""
    buscar = buscar.strip()[:80]
    filtro = """ AND (c.numero_cuenta LIKE %s OR
                  CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) LIKE %s)""" if buscar else ''
    parametros = (sucursal, '%' + buscar + '%', '%' + buscar + '%') if buscar else (sucursal,)
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur = cn.cursor(dictionary=True)
        try:
            cur.execute('''SELECT c.id_cuenta_global,c.numero_cuenta,c.estatus,
                CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) AS cliente
                FROM directorio_cuentas c JOIN directorio_clientes p USING(id_cliente_global)
                WHERE c.id_sucursal=%s''' + filtro +
                ' ORDER BY c.numero_cuenta LIMIT 200', parametros)
            return cur.fetchall()
        finally:
            cur.close()


@operaciones_bp.get('/cuentas/buscar')
@requiere_rol('ADMINISTRADOR', 'GERENTE', 'CAJERO')
def buscar_cuentas():
    """Busca cuentas activas dentro del alcance operativo del empleado."""
    sucursal = request.args.get('sucursal', '')
    if sucursal == 'permitidas':
        alcance = sucursales_permitidas()
    elif sucursal in ('1', '2') and _destino_permitido(sucursal):
        alcance = (int(sucursal),)
    else:
        abort(403)
    return _buscar_activas(alcance)


@operaciones_bp.get('/transferencias/destinos/buscar')
@requiere_rol('ADMINISTRADOR', 'GERENTE', 'CAJERO')
def buscar_destinos():
    """Destinos intersucursal: únicamente número, titular y sucursal."""
    if not sucursales_permitidas():
        abort(403)
    return _buscar_activas((1, 2))


def _buscar_activas(alcance):
    if not alcance:
        abort(403)
    consulta = request.args.get('q', '').strip()[:80]
    if len(consulta) < 2:
        return jsonify(resultados=[])
    patron = '%' + consulta + '%'
    marcadores = ','.join(['%s'] * len(alcance))
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur = cn.cursor(dictionary=True)
            try:
                cur.execute(f'''SELECT c.id_cuenta_global,c.numero_cuenta,c.id_sucursal,
                    CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) AS cliente
                    FROM directorio_cuentas c
                    JOIN directorio_clientes p ON p.id_cliente_global=c.id_cliente_global
                    WHERE c.id_sucursal IN ({marcadores}) AND c.estatus='ACTIVA'
                    AND (c.numero_cuenta LIKE %s OR
                    CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) LIKE %s)
                    ORDER BY c.numero_cuenta LIMIT 12''',
                    (*alcance, patron, patron))
                resultados = cur.fetchall()
            finally:
                cur.close()
    except (Error, OSError):
        LOG.exception('No se pudo buscar la cuenta activa')
        return jsonify(error='No se pudieron cargar las cuentas.'), 503
    return jsonify(resultados=resultados)


def _historial(sucursal=2):
    """Lee exclusivamente las réplicas de Otay y se adapta al nombre de fecha real."""
    if session.get('rol')=='CAJERO':return []
    if sucursal==1:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute('SELECT c.numero_cuenta,m.monto,m.saldo_posterior,m.fecha_movimiento AS fecha,m.descripcion,t.nombre AS tipo FROM central_movimientos m JOIN directorio_cuentas c USING(id_cuenta_global) JOIN tipos_movimiento t USING(id_tipo_movimiento) WHERE c.id_sucursal=1 ORDER BY fecha DESC LIMIT 50')
                return cur.fetchall()
            finally:cur.close()
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur=cn.cursor(dictionary=True)
        try:
            cur.execute('SHOW COLUMNS FROM replica_movimientos')
            columnas={fila['Field'] for fila in cur.fetchall()}
            fecha='fecha_movimiento' if 'fecha_movimiento' in columnas else 'fecha_hora'
            descripcion='m.descripcion' if 'descripcion' in columnas else "'Movimiento'"
            origen_tipo='LEFT JOIN tipos_movimiento tm ON tm.id_tipo_movimiento=m.id_tipo_movimiento' if 'id_tipo_movimiento' in columnas else ''
            tipo='tm.nombre' if origen_tipo else "'MOVIMIENTO'"
            if fecha not in columnas:return []
            cur.execute(f'''SELECT c.numero_cuenta,m.monto,m.saldo_posterior,
                m.`{fecha}` AS fecha, {descripcion} AS descripcion, {tipo} AS tipo
                FROM replica_movimientos m {origen_tipo} JOIN directorio_cuentas c
                ON c.id_cuenta_global=m.id_cuenta_global WHERE c.id_sucursal=%s
                ORDER BY m.`{fecha}` DESC LIMIT 50''',(sucursal,))
            return cur.fetchall()
        finally:cur.close()


@operaciones_bp.get('/operaciones')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def pantalla():
    sucursal=1 if es_central() or str(session.get('sucursal_id'))=='1' else 2
    if request.args.get('sucursal')=='2' and es_central():sucursal=2
    if not _destino_permitido(sucursal):abort(403)
    try:
        if sucursal==2:SucursalesAPIService().configuracion(2)
        habilitado=True
    except SucursalAPIError:
        habilitado=False
    try:
        cuentas=_cuentas(sucursal,request.args.get('buscar','').strip());error=None
    except (Error,OSError):
        cuentas=[];error='No se pudo consultar el directorio de cuentas.'
    try:
        historial=_historial(sucursal)
    except (Error,OSError):
        historial=[]
        if session.get('rol')!='CAJERO':error='No se pudieron cargar los movimientos replicados.'
    creditos=[]
    if habilitado and sucursal==2:
        try:
            # Administra el recurso mediante un contexto.
            with ConexionMySQL().abrir() as cn:
                cur=cn.cursor(dictionary=True)
                cur.execute('''SELECT r.id_credito_global,t.ultimos_cuatro,c.numero_cuenta FROM replica_creditos_tarjeta r
                    JOIN replica_tarjetas t ON t.id_tarjeta_global=r.id_tarjeta_global
                    JOIN directorio_cuentas c ON c.id_cuenta_global=t.id_cuenta_global
                    WHERE c.id_sucursal=2 LIMIT 100''')
                creditos=cur.fetchall();cur.close()
        except (Error,OSError):LOG.warning('Créditos no sincronizados')
    return render_template('sucursal/operaciones.html',cuentas=cuentas,creditos=creditos,
        historial=historial,error=error,habilitado=habilitado,
        sucursal=sucursal,vista_central=es_central(),mostrar_historial=session.get('rol')!='CAJERO')


def _monto(valor):
    try:numero=Decimal(str(valor))
    except (InvalidOperation,ValueError,TypeError):raise ValueError('Monto inválido')
    if not numero.is_finite() or numero<=0 or numero>Decimal('9999999999999.99') or numero.as_tuple().exponent < -2:
        raise ValueError('Monto debe ser positivo y tener máximo dos decimales')
    return numero


@operaciones_bp.post('/operaciones')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def realizar():
    if not comprobar_csrf():abort(400)
    sucursal=request.form.get('sucursal','2')
    if not _destino_permitido(sucursal):abort(403)
    cuenta=request.form.get('cuenta','')
    tipo=request.form.get('tipo','')
    if tipo not in ('DEPOSITO','RETIRO'):
        flash('Operación no permitida.','error')
        return redirect(url_for('operaciones.pantalla'))
    try:
        monto=_monto(request.form.get('monto',''))
        if sucursal=='1':
            from app.services.sucursales.central_local import operar
            operar(cuenta,tipo,monto,session['usuario_id'])
            flash('Operación confirmada en Banco Central.','success')
            return redirect(url_for('operaciones.pantalla'))
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur=cn.cursor()
            cur.execute('''SELECT 1 FROM directorio_cuentas WHERE id_cuenta_global=%s
                AND id_sucursal=2 AND estatus='ACTIVA' ''',(cuenta,))
            existe=cur.fetchone();cur.close()
        if not existe:raise ValueError('La cuenta no pertenece a Otay o no está activa')
        resultado=SucursalesAPIService().solicitar(2,'/api/sucursal/operaciones','POST',
            {'tipo':tipo,'id_cuenta_global':cuenta,'monto':str(monto),
             'referencia_operacion':str(uuid4())})
        if resultado.get('estado') not in ('APLICADA','YA_APLICADA'):
            raise SucursalAPIError('La sucursal no confirmó la operación')
        flash('Operación '+resultado['estado']+' en Otay.','success')
        try:
            SucursalesAPIService().sincronizar(2)
        except (SucursalAPIError,Error,OSError):
            LOG.warning('Operación aplicada; réplica pendiente',exc_info=True)
            flash('El dinero se actualizó en Otay, pero aún falta sincronizar el historial.','error')
    except ValueError as exc:flash(str(exc),'error')
    except (SucursalAPIError,Error,OSError):
        LOG.exception('No se pudo verificar operación en Otay')
        flash('No fue posible confirmar la operación. Verifica en Otay antes de repetirla.','error')
    return redirect(url_for('operaciones.pantalla'))


@operaciones_bp.post('/tarjetas/pago')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def pago_tarjeta():
    if not comprobar_csrf():abort(400)
    if not _destino_permitido(2):abort(403)
    try:
        cuenta=request.form.get('cuenta','')
        credito=request.form.get('credito','')
        monto=_monto(request.form.get('monto',''))
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur=cn.cursor()
            cur.execute('''SELECT 1 FROM directorio_cuentas WHERE id_cuenta_global=%s
                           AND id_sucursal=2 AND estatus='ACTIVA' ''',(cuenta,))
            origen=cur.fetchone()
            cur.execute('''SELECT 1 FROM replica_creditos_tarjeta r JOIN replica_tarjetas t
                           ON t.id_tarjeta_global=r.id_tarjeta_global
                           JOIN directorio_cuentas a ON a.id_cuenta_global=t.id_cuenta_global
                           WHERE r.id_credito_global=%s AND a.id_sucursal=2''',(credito,))
            destino=cur.fetchone();cur.close()
        if not origen or not destino:raise ValueError('Cuenta o crédito fuera de Otay')
        datos={'id_pago_global':str(uuid4()),'id_cuenta_origen_global':cuenta,
               'id_credito_global':credito,'monto':str(monto)}
        resultado=SucursalesAPIService().solicitar(2,'/api/sucursal/tarjetas/pago','POST',datos)
        if resultado.get('estado') not in ('APLICADO','YA_APLICADO'):
            raise SucursalAPIError('Otay no confirmó el pago')
        flash('Pago de tarjeta confirmado por Otay.','success')
        try:SucursalesAPIService().sincronizar(2)
        except (SucursalAPIError,Error,OSError):flash('Pago confirmado; falta actualizar réplicas.','error')
    except ValueError as exc:flash(str(exc),'error')
    except (SucursalAPIError,Error,OSError):
        LOG.exception('No se pudo confirmar pago')
        flash('No se pudo confirmar el pago. Verifica en Otay antes de repetir.','error')
    return redirect(url_for('operaciones.pantalla'))
