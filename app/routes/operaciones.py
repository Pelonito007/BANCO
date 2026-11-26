"""Operaciones académicas por libro mayor de cada sede.

Banco Central procesa depósitos/retiros en su servicio MySQL; Otay confirma
movimientos vía API SQL Server. Nunca escribir saldos en tablas de réplica.
"""
# Importa las dependencias necesarias para este módulo.
import logging
# Importa las dependencias necesarias para este módulo.
from decimal import Decimal, InvalidOperation
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.routes.autenticacion import comprobar_csrf
# Importa las dependencias necesarias para este módulo.
from app.services.permisos import requiere_rol
# Importa las dependencias necesarias para este módulo.
from app.services.alcance import es_central, sucursales_permitidas
# Importa las dependencias necesarias para este módulo.
from app.services.sucursales_api_service import SucursalesAPIService, SucursalAPIError

# Actualiza LOG.
LOG=logging.getLogger(__name__)
# Actualiza operaciones_bp.
operaciones_bp=Blueprint('operaciones',__name__,url_prefix='/sucursal')


# Define la función  destino permitido.
def _destino_permitido(sucursal):
    """Otay es la única sucursal que tiene una API de movimientos confirmados."""
    # Evalúa la condición antes de continuar.
    if str(sucursal)=='1':return es_central() or (session.get('rol')=='CAJERO' and str(session.get('sucursal_id'))=='1')
    # Evalúa la condición antes de continuar.
    if str(sucursal)!='2':return False
    # Devuelve el resultado al código que llamó la función.
    return es_central() or (session.get('rol') in ('GERENTE','CAJERO') and str(session.get('sucursal_id'))=='2')


# Define la función  cuentas.
def _cuentas(sucursal=2, buscar=""):
    """Directorio para la tabla, filtrable por nombre completo o número."""
    # Actualiza buscar.
    buscar = buscar.strip()[:80]
    # Actualiza filtro.
    filtro = """ AND (c.numero_cuenta LIKE %s OR
                  CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) LIKE %s)""" if buscar else ''
    # Actualiza parametros.
    parametros = (sucursal, '%' + buscar + '%', '%' + buscar + '%') if buscar else (sucursal,)
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur = cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('''SELECT c.id_cuenta_global,c.numero_cuenta,c.estatus,
                CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) AS cliente
                FROM directorio_cuentas c JOIN directorio_clientes p USING(id_cliente_global)
                WHERE c.id_sucursal=%s''' + filtro +
                ' ORDER BY c.numero_cuenta LIMIT 200', parametros)
            # Devuelve el resultado al código que llamó la función.
            return cur.fetchall()
        finally:
            # Ejecuta cur.close.
            cur.close()


# Define la función buscar cuentas.
@operaciones_bp.get('/cuentas/buscar')
@requiere_rol('ADMINISTRADOR', 'GERENTE', 'CAJERO')
def buscar_cuentas():
    """Busca cuentas activas dentro del alcance operativo del empleado."""
    # Actualiza sucursal.
    sucursal = request.args.get('sucursal', '')
    # Evalúa la condición antes de continuar.
    if sucursal == 'permitidas':
        # Actualiza alcance.
        alcance = sucursales_permitidas()
    elif sucursal in ('1', '2') and _destino_permitido(sucursal):
        # Actualiza alcance.
        alcance = (int(sucursal),)
    else:
        # Ejecuta abort.
        abort(403)
    # Devuelve el resultado al código que llamó la función.
    return _buscar_activas(alcance)


# Define la función buscar destinos.
@operaciones_bp.get('/transferencias/destinos/buscar')
@requiere_rol('ADMINISTRADOR', 'GERENTE', 'CAJERO')
def buscar_destinos():
    """Destinos intersucursal: únicamente número, titular y sucursal."""
    # Evalúa la condición antes de continuar.
    if not sucursales_permitidas():
        # Ejecuta abort.
        abort(403)
    # Devuelve el resultado al código que llamó la función.
    return _buscar_activas((1, 2))


# Define la función  buscar activas.
def _buscar_activas(alcance):
    # Evalúa la condición antes de continuar.
    if not alcance:
        # Ejecuta abort.
        abort(403)
    # Actualiza consulta.
    consulta = request.args.get('q', '').strip()[:80]
    # Evalúa la condición antes de continuar.
    if len(consulta) < 2:
        # Devuelve el resultado al código que llamó la función.
        return jsonify(resultados=[])
    # Actualiza patron.
    patron = '%' + consulta + '%'
    # Actualiza marcadores.
    marcadores = ','.join(['%s'] * len(alcance))
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur = cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute(f'''SELECT c.id_cuenta_global,c.numero_cuenta,c.id_sucursal,
                    CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) AS cliente
                    FROM directorio_cuentas c
                    JOIN directorio_clientes p ON p.id_cliente_global=c.id_cliente_global
                    WHERE c.id_sucursal IN ({marcadores}) AND c.estatus='ACTIVA'
                    AND (c.numero_cuenta LIKE %s OR
                    CONCAT_WS(' ',p.nombre,p.apellido_paterno,p.apellido_materno) LIKE %s)
                    ORDER BY c.numero_cuenta LIMIT 12''',
                    (*alcance, patron, patron))
                # Actualiza resultados.
                resultados = cur.fetchall()
            finally:
                # Ejecuta cur.close.
                cur.close()
    except (Error, OSError):
        # Ejecuta LOG.exception.
        LOG.exception('No se pudo buscar la cuenta activa')
        # Devuelve el resultado al código que llamó la función.
        return jsonify(error='No se pudieron cargar las cuentas.'), 503
    # Devuelve el resultado al código que llamó la función.
    return jsonify(resultados=resultados)


# Define la función  historial.
def _historial(sucursal=2):
    """Lee exclusivamente las réplicas de Otay y se adapta al nombre de fecha real."""
    # Evalúa la condición antes de continuar.
    if session.get('rol')=='CAJERO':return []
    # Evalúa la condición antes de continuar.
    if sucursal==1:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT c.numero_cuenta,m.monto,m.saldo_posterior,m.fecha_movimiento AS fecha,m.descripcion,t.nombre AS tipo FROM central_movimientos m JOIN directorio_cuentas c USING(id_cuenta_global) JOIN tipos_movimiento t USING(id_tipo_movimiento) WHERE c.id_sucursal=1 ORDER BY fecha DESC LIMIT 50')
                # Devuelve el resultado al código que llamó la función.
                return cur.fetchall()
            finally:cur.close()
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur=cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('SHOW COLUMNS FROM replica_movimientos')
            # Actualiza columnas.
            columnas={fila['Field'] for fila in cur.fetchall()}
            # Actualiza fecha.
            fecha='fecha_movimiento' if 'fecha_movimiento' in columnas else 'fecha_hora'
            # Actualiza descripcion.
            descripcion='m.descripcion' if 'descripcion' in columnas else "'Movimiento'"
            # Actualiza origen_tipo.
            origen_tipo='LEFT JOIN tipos_movimiento tm ON tm.id_tipo_movimiento=m.id_tipo_movimiento' if 'id_tipo_movimiento' in columnas else ''
            # Actualiza tipo.
            tipo='tm.nombre' if origen_tipo else "'MOVIMIENTO'"
            # Evalúa la condición antes de continuar.
            if fecha not in columnas:return []
            # Ejecuta cur.execute.
            cur.execute(f'''SELECT c.numero_cuenta,m.monto,m.saldo_posterior,
                m.`{fecha}` AS fecha, {descripcion} AS descripcion, {tipo} AS tipo
                FROM replica_movimientos m {origen_tipo} JOIN directorio_cuentas c
                ON c.id_cuenta_global=m.id_cuenta_global WHERE c.id_sucursal=%s
                ORDER BY m.`{fecha}` DESC LIMIT 50''',(sucursal,))
            # Devuelve el resultado al código que llamó la función.
            return cur.fetchall()
        finally:cur.close()


# Define la función pantalla.
@operaciones_bp.get('/operaciones')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def pantalla():
    # Actualiza sucursal.
    sucursal=1 if es_central() or str(session.get('sucursal_id'))=='1' else 2
    # Evalúa la condición antes de continuar.
    if request.args.get('sucursal')=='2' and es_central():sucursal=2
    # Evalúa la condición antes de continuar.
    if not _destino_permitido(sucursal):abort(403)
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Evalúa la condición antes de continuar.
        if sucursal==2:SucursalesAPIService().configuracion(2)
        # Actualiza habilitado.
        habilitado=True
    except SucursalAPIError:
        # Actualiza habilitado.
        habilitado=False
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza cuentas.
        cuentas=_cuentas(sucursal,request.args.get('buscar','').strip());error=None
    except (Error,OSError):
        # Actualiza cuentas.
        cuentas=[];error='No se pudo consultar el directorio de cuentas.'
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza historial.
        historial=_historial(sucursal)
    except (Error,OSError):
        # Actualiza historial.
        historial=[]
        # Evalúa la condición antes de continuar.
        if session.get('rol')!='CAJERO':error='No se pudieron cargar los movimientos replicados.'
    # Actualiza creditos.
    creditos=[]
    # Evalúa la condición antes de continuar.
    if habilitado and sucursal==2:
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Administra el recurso mediante un contexto.
            with ConexionMySQL().abrir() as cn:
                # Actualiza cur.
                cur=cn.cursor(dictionary=True)
                # Ejecuta cur.execute.
                cur.execute('''SELECT r.id_credito_global,t.ultimos_cuatro,c.numero_cuenta FROM replica_creditos_tarjeta r
                    JOIN replica_tarjetas t ON t.id_tarjeta_global=r.id_tarjeta_global
                    JOIN directorio_cuentas c ON c.id_cuenta_global=t.id_cuenta_global
                    WHERE c.id_sucursal=2 LIMIT 100''')
                # Actualiza creditos.
                creditos=cur.fetchall();cur.close()
        except (Error,OSError):LOG.warning('Créditos no sincronizados')
    # Devuelve el resultado al código que llamó la función.
    return render_template('sucursal/operaciones.html',cuentas=cuentas,creditos=creditos,
        historial=historial,error=error,habilitado=habilitado,
        sucursal=sucursal,vista_central=es_central(),mostrar_historial=session.get('rol')!='CAJERO')


# Define la función  monto.
def _monto(valor):
    # Ejecuta el bloque con manejo de excepciones.
    try:numero=Decimal(str(valor))
    except (InvalidOperation,ValueError,TypeError):raise ValueError('Monto inválido')
    # Evalúa la condición antes de continuar.
    if not numero.is_finite() or numero<=0 or numero>Decimal('9999999999999.99') or numero.as_tuple().exponent < -2:
        # Interrumpe la operación y comunica el error.
        raise ValueError('Monto debe ser positivo y tener máximo dos decimales')
    # Devuelve el resultado al código que llamó la función.
    return numero


# Define la función realizar.
@operaciones_bp.post('/operaciones')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def realizar():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Actualiza sucursal.
    sucursal=request.form.get('sucursal','2')
    # Evalúa la condición antes de continuar.
    if not _destino_permitido(sucursal):abort(403)
    # Actualiza cuenta.
    cuenta=request.form.get('cuenta','')
    # Actualiza tipo.
    tipo=request.form.get('tipo','')
    # Evalúa la condición antes de continuar.
    if tipo not in ('DEPOSITO','RETIRO'):
        # Ejecuta flash.
        flash('Operación no permitida.','error')
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('operaciones.pantalla'))
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza monto.
        monto=_monto(request.form.get('monto',''))
        # Evalúa la condición antes de continuar.
        if sucursal=='1':
            # Importa las dependencias necesarias para este módulo.
            from app.services.central_local import operar
            # Ejecuta operar.
            operar(cuenta,tipo,monto,session['usuario_id'])
            # Ejecuta flash.
            flash('Operación confirmada en Banco Central.','success')
            # Devuelve el resultado al código que llamó la función.
            return redirect(url_for('operaciones.pantalla'))
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor()
            # Ejecuta cur.execute.
            cur.execute('''SELECT 1 FROM directorio_cuentas WHERE id_cuenta_global=%s
                AND id_sucursal=2 AND estatus='ACTIVA' ''',(cuenta,))
            # Actualiza existe.
            existe=cur.fetchone();cur.close()
        # Evalúa la condición antes de continuar.
        if not existe:raise ValueError('La cuenta no pertenece a Otay o no está activa')
        # Actualiza resultado.
        resultado=SucursalesAPIService().solicitar(2,'/api/sucursal/operaciones','POST',
            {'tipo':tipo,'id_cuenta_global':cuenta,'monto':str(monto),
             'referencia_operacion':str(uuid4())})
        # Evalúa la condición antes de continuar.
        if resultado.get('estado') not in ('APLICADA','YA_APLICADA'):
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError('La sucursal no confirmó la operación')
        # Ejecuta flash.
        flash('Operación '+resultado['estado']+' en Otay.','success')
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta SucursalesAPIService().sincronizar.
            SucursalesAPIService().sincronizar(2)
        except (SucursalAPIError,Error,OSError):
            # Ejecuta LOG.warning.
            LOG.warning('Operación aplicada; réplica pendiente',exc_info=True)
            # Ejecuta flash.
            flash('El dinero se actualizó en Otay, pero aún falta sincronizar el historial.','error')
    except ValueError as exc:flash(str(exc),'error')
    except (SucursalAPIError,Error,OSError):
        # Ejecuta LOG.exception.
        LOG.exception('No se pudo verificar operación en Otay')
        # Ejecuta flash.
        flash('No fue posible confirmar la operación. Verifica en Otay antes de repetirla.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('operaciones.pantalla'))


# Define la función pago tarjeta.
@operaciones_bp.post('/tarjetas/pago')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def pago_tarjeta():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Evalúa la condición antes de continuar.
    if not _destino_permitido(2):abort(403)
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza cuenta.
        cuenta=request.form.get('cuenta','')
        # Actualiza credito.
        credito=request.form.get('credito','')
        # Actualiza monto.
        monto=_monto(request.form.get('monto',''))
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor()
            # Ejecuta cur.execute.
            cur.execute('''SELECT 1 FROM directorio_cuentas WHERE id_cuenta_global=%s
                           AND id_sucursal=2 AND estatus='ACTIVA' ''',(cuenta,))
            # Actualiza origen.
            origen=cur.fetchone()
            # Ejecuta cur.execute.
            cur.execute('''SELECT 1 FROM replica_creditos_tarjeta r JOIN replica_tarjetas t
                           ON t.id_tarjeta_global=r.id_tarjeta_global
                           JOIN directorio_cuentas a ON a.id_cuenta_global=t.id_cuenta_global
                           WHERE r.id_credito_global=%s AND a.id_sucursal=2''',(credito,))
            # Actualiza destino.
            destino=cur.fetchone();cur.close()
        # Evalúa la condición antes de continuar.
        if not origen or not destino:raise ValueError('Cuenta o crédito fuera de Otay')
        # Actualiza datos.
        datos={'id_pago_global':str(uuid4()),'id_cuenta_origen_global':cuenta,
               'id_credito_global':credito,'monto':str(monto)}
        # Actualiza resultado.
        resultado=SucursalesAPIService().solicitar(2,'/api/sucursal/tarjetas/pago','POST',datos)
        # Evalúa la condición antes de continuar.
        if resultado.get('estado') not in ('APLICADO','YA_APLICADO'):
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError('Otay no confirmó el pago')
        # Ejecuta flash.
        flash('Pago de tarjeta confirmado por Otay.','success')
        # Ejecuta el bloque con manejo de excepciones.
        try:SucursalesAPIService().sincronizar(2)
        except (SucursalAPIError,Error,OSError):flash('Pago confirmado; falta actualizar réplicas.','error')
    except ValueError as exc:flash(str(exc),'error')
    except (SucursalAPIError,Error,OSError):
        # Ejecuta LOG.exception.
        LOG.exception('No se pudo confirmar pago')
        # Ejecuta flash.
        flash('No se pudo confirmar el pago. Verifica en Otay antes de repetir.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('operaciones.pantalla'))
