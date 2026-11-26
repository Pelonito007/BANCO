"""Administración del banco y sus sucursales con ámbito comprobado en servidor."""
# Importa las dependencias necesarias para este módulo.
import logging
# Importa las dependencias necesarias para este módulo.
from decimal import Decimal, InvalidOperation
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error, IntegrityError
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import MODULOS, ModulosRepository, EsquemaNoDisponible
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.repositories.vistas_directorio import columnas_visibles
# Importa las dependencias necesarias para este módulo.
from app.routes.autenticacion import comprobar_csrf
# Importa las dependencias necesarias para este módulo.
from app.services.permisos import requiere_rol, requiere_central
# Importa las dependencias necesarias para este módulo.
from app.services.alcance import es_central, sucursales_permitidas
# Importa las dependencias necesarias para este módulo.
from app.services.solicitudes_credito import solicitar as solicitar_credito, pendientes, obtener, resolver
# Importa las dependencias necesarias para este módulo.
from app.services.sucursales_api_service import SucursalesAPIService, SucursalAPIError

# Actualiza log.
log=logging.getLogger(__name__)
# Actualiza modulos_bp.
modulos_bp=Blueprint('modulos',__name__,url_prefix='/banco')


# Define la función  puede alta.
def _puede_alta(modulo):
    # Devuelve el resultado al código que llamó la función.
    return (modulo=='transferencias' and session.get('rol')=='CAJERO') or es_central() or (session.get('rol')=='GERENTE' and str(session.get('sucursal_id'))=='2' and modulo in ('clientes','transferencias'))


# Define la función  solicitudes enriquecidas.
def _solicitudes_enriquecidas():
    # Actualiza registros.
    registros=pendientes()
    # Evalúa la condición antes de continuar.
    if not registros:return []
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur=cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Recorre los elementos de la colección.
            for r in registros:
                # Ejecuta cur.execute.
                cur.execute('''SELECT c.numero_cuenta,c.estatus,c.id_cliente_global,c.id_sucursal,
                    CONCAT(COALESCE(p.nombre,''),' ',COALESCE(p.apellido_paterno,'')) AS cliente
                    FROM directorio_cuentas c JOIN directorio_clientes p ON p.id_cliente_global=c.id_cliente_global
                    WHERE c.id_cuenta_global=%s''',(r['id_cuenta_global'],))
                # Actualiza cuenta.
                cuenta=cur.fetchone()
                # Actualiza r['cuenta'].
                r['cuenta']=cuenta
                # Ejecuta cur.execute.
                cur.execute('''SELECT COUNT(*) AS cantidad,COALESCE(SUM(ABS(m.monto)),0) AS volumen
                    FROM (SELECT id_cuenta_global,monto FROM replica_movimientos WHERE id_sucursal=2 UNION ALL SELECT id_cuenta_global,monto FROM central_movimientos) m WHERE m.id_cuenta_global=%s''',(r['id_cuenta_global'],))
                # Actualiza r['movimientos'].
                r['movimientos']=cur.fetchone()
                # Ejecuta cur.execute.
                cur.execute('SELECT saldo FROM (SELECT id_cuenta_global,saldo FROM replica_cuentas WHERE id_sucursal=2 UNION ALL SELECT id_cuenta_global,saldo FROM central_cuentas) AS saldos WHERE id_cuenta_global=%s',(r['id_cuenta_global'],))
                # Actualiza saldo.
                saldo=cur.fetchone();r['saldo']=saldo['saldo'] if saldo else None
            # Devuelve el resultado al código que llamó la función.
            return registros
        finally:cur.close()


# Define la función  pagina.
def _pagina(modulo,form_data=None,abrir_modal=False,error_formulario=None):
    # Actualiza cfg.
    cfg=MODULOS[modulo]
    # Actualiza repo.
    repo=ModulosRepository()
    # Actualiza registros.
    registros=[];error=None;opciones={};solicitudes=[]
    # Actualiza rol.
    rol=session.get('rol')
    # Actualiza rol_consulta.
    rol_consulta='ADMINISTRADOR' if es_central() else rol
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza registros.
        registros=[] if modulo=='transferencias' and rol=='CAJERO' else repo.listar(modulo,rol_consulta,session.get('sucursal_id'),request.args.get('buscar','').strip())
    except (Error,OSError,EsquemaNoDisponible,PermissionError):
        # Ejecuta log.exception.
        log.exception('Error leyendo %s',modulo)
        # Actualiza error.
        error='No se pudieron consultar estos registros. Revisa las tablas de MySQL.'
    # Evalúa la condición antes de continuar.
    if cfg.get('alta') and _puede_alta(modulo) and modulo!='transferencias':
        # Ejecuta el bloque con manejo de excepciones.
        try:opciones=repo.opciones(rol,session.get('sucursal_id'))
        except (Error,OSError,EsquemaNoDisponible,PermissionError,ValueError):
            # Ejecuta log.exception.
            log.exception('Error consultando opciones')
            # Actualiza error.
            error='No se pudieron cargar los catálogos para el formulario.'
    # Evalúa la condición antes de continuar.
    if modulo=='creditos' and es_central():
        # Ejecuta el bloque con manejo de excepciones.
        try:solicitudes=_solicitudes_enriquecidas()
        except (Error,OSError,ValueError):
            # Ejecuta log.exception.
            log.exception('Error consultando solicitudes de crédito')
            # Actualiza error.
            error='No se pudieron consultar las solicitudes de crédito.'
    # Actualiza columnas.
    columnas=columnas_visibles(registros,modulo)
    # Devuelve el resultado al código que llamó la función.
    return render_template('central/modulo.html',modulo=modulo,cfg=cfg,registros=registros,
        columnas=columnas,opciones=opciones,error=error,form_data=form_data or {},
        abrir_modal=abrir_modal,error_formulario=error_formulario,puede_alta=_puede_alta(modulo),solicitudes=solicitudes,referencia_transferencia=str(uuid4()))


# Define la función listado.
@modulos_bp.get('/<modulo>')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def listado(modulo):
    # Evalúa la condición antes de continuar.
    if modulo not in MODULOS:abort(404)
    # Evalúa la condición antes de continuar.
    if not es_central() and session['rol'] not in MODULOS[modulo]['roles']:abort(403)
    # Devuelve el resultado al código que llamó la función.
    return _pagina(modulo,abrir_modal=request.args.get('modal')=='1')


# Define la función nuevo.
@modulos_bp.post('/<modulo>/nuevo')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def nuevo(modulo):
    # Evalúa la condición antes de continuar.
    if modulo not in MODULOS:abort(404)
    # Evalúa la condición antes de continuar.
    if not MODULOS[modulo].get('alta') or not _puede_alta(modulo):abort(403)
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():
        # Ejecuta flash.
        flash('Formulario caducado','error')
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('modulos.listado',modulo=modulo,modal=1))
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Evalúa la condición antes de continuar.
        if modulo=='transferencias':
            # Importa las dependencias necesarias para este módulo.
            from app.services.transferencias import ejecutar
            # Actualiza (tid, estado).
            tid,estado=ejecutar(request.form.get('origen',''),request.form.get('destino',''),request.form.get('monto',''),request.form.get('referencia',''),session['usuario_id'],session['rol'],session.get('sucursal_id'),request.form.get('referencia_transferencia',''))
            # Ejecuta flash.
            flash('Transferencia completada.' if estado=='COMPLETADA' else 'Transferencia en revisión técnica. No repitas la operación. Referencia: '+tid,'success' if estado=='COMPLETADA' else 'error')
            # Evalúa la condición antes de continuar.
            if estado=='COMPLETADA':
                # Ejecuta el bloque con manejo de excepciones.
                try:
                    # Administra el recurso mediante un contexto.
                    with ConexionMySQL().abrir() as cn:
                        # Actualiza cur.
                        cur=cn.cursor();cur.execute('SELECT 1 FROM transferencias WHERE id_transferencia=%s AND (id_sucursal_origen=2 OR id_sucursal_destino=2)',(tid,));remota=cur.fetchone();cur.close()
                    # Evalúa la condición antes de continuar.
                    if remota:SucursalesAPIService().sincronizar(2)
                except (Error,OSError,SucursalAPIError):flash('Transferencia confirmada; falta actualizar la réplica.','error')
            # Devuelve el resultado al código que llamó la función.
            return redirect(url_for('modulos.listado',modulo=modulo))
        # Actualiza resultado.
        resultado=ModulosRepository().crear(modulo,request.form,session['rol'],
                                             session['usuario_id'],session.get('sucursal_id'))
    except (ValueError,EsquemaNoDisponible,PermissionError) as exc:error_formulario=str(exc)
    except IntegrityError as exc:
        # Ejecuta log.warning.
        log.warning('Alta %s: restricción MySQL %s',modulo,exc.errno)
        # Actualiza error_formulario.
        error_formulario=f'No se pudo registrar: registro duplicado o referencia inválida (MySQL {exc.errno}).'
    except (Error,OSError,SucursalAPIError) as exc:
        # Ejecuta log.exception.
        log.exception('Fallo alta %s',modulo)
        # Actualiza error_formulario.
        error_formulario='No se confirmó el registro. Si Otay perdió conexión, revisa los registros antes de repetir.' + (f' Código MySQL: {exc.errno}.' if isinstance(exc,Error) else '')
    else:
        # El alta ya fue confirmada por el motor correspondiente.
        if resultado.get('solicitud_credito'):
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta solicitar_credito.
                solicitar_credito(resultado['cuentas'][0],resultado['id_cliente'],
                                 resultado['sucursal'],session['usuario_id'])
            except (OSError,ValueError):
                # Ejecuta log.exception.
                log.exception('No se pudo persistir solicitud de crédito')
                # Ejecuta flash.
                flash('Cliente registrado, pero la solicitud de crédito no quedó guardada. Regístrala desde Tarjetas.','error')
        # Evalúa la condición antes de continuar.
        if resultado.get('cuentas') and resultado.get('sucursal')==1:
            # Ejecuta flash.
            flash('Cuenta central ACTIVA registrada en MySQL.','success')
        elif resultado.get('cuentas'):
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza api.
                api = SucursalesAPIService()
                # Recorre los elementos de la colección.
                for cuenta in resultado['cuentas']:
                    # Actualiza tarjeta.
                    tarjeta = api.solicitar(2, '/api/sucursal/cuentas/' + cuenta + '/debito-automatico', 'POST', {})
                    # Evalúa la condición antes de continuar.
                    if tarjeta.get('estado') not in ('EMITIDA', 'YA_EXISTE'):
                        # Interrumpe la operación y comunica el error.
                        raise SucursalAPIError('Débito no confirmado')
                # Ejecuta api.sincronizar.
                api.sincronizar(2)
                # Ejecuta flash.
                flash('Cliente y cuenta registrados; cuenta ACTIVA.', 'success')
            except (SucursalAPIError,Error,OSError):
                # Ejecuta log.warning.
                log.warning('Apertura confirmada; débito o réplica sin confirmar',exc_info=True)
                # Ejecuta flash.
                flash('Cuenta ACTIVA registrada. No se confirmó la tarjeta o la réplica; revisa la conexión.', 'error')
        else:
            # Ejecuta flash.
            flash('Registro guardado correctamente. Las transferencias son solicitudes pendientes.','success')
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('modulos.listado',modulo=modulo))
    # Devuelve el resultado al código que llamó la función.
    return _pagina(modulo,{k:v for k,v in request.form.items() if k not in ('_csrf','password','confirmar_password')},True,error_formulario=error_formulario)


# Define la función estado.
@modulos_bp.post('/<modulo>/estado')
@requiere_rol('ADMINISTRADOR','GERENTE')
def estado(modulo):
    # Evalúa la condición antes de continuar.
    if modulo not in MODULOS or not MODULOS[modulo].get('editable'):abort(403)
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Evalúa la condición antes de continuar.
    if modulo == 'cuentas':
        # Importa las dependencias necesarias para este módulo.
        from app.services.estados_cuenta import cambiar_estado
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Actualiza resultado.
            resultado = cambiar_estado(request.form.get('id', ''), request.form.get('estado', ''),
                                       session['usuario_id'], session['rol'], session.get('sucursal_id'))
            # Evalúa la condición antes de continuar.
            if resultado == 'ACTUALIZADA_SIN_REPLICA':
                # Ejecuta flash.
                flash('Estado confirmado; falta actualizar la réplica de Otay.', 'error')
            elif resultado == 'ACTUALIZADA_SIN_TARJETA':
                # Ejecuta flash.
                flash('Cuenta ACTIVA, pero falta generar el débito automático. Reintenta Estado → Activa tras revisar la API.', 'error')
            else:
                # Ejecuta flash.
                flash('Estado de cuenta confirmado correctamente.', 'success')
        except (ValueError, EsquemaNoDisponible, PermissionError, SucursalAPIError) as exc:
            # Ejecuta flash.
            flash(str(exc), 'error')
        except (Error, OSError):
            # Ejecuta log.exception.
            log.exception('Error actualizando cuenta')
            # Ejecuta flash.
            flash('No se pudo confirmar el estado. Revisa Otay antes de repetir.', 'error')
    else:
        # Evalúa la condición antes de continuar.
        if not es_central(): abort(403)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta ModulosRepository().cambiar_estado.
            ModulosRepository().cambiar_estado(modulo, request.form.get('id', ''),
                                             request.form.get('estado', ''), session['usuario_id'])
            # Ejecuta flash.
            flash('Estado actualizado correctamente.', 'success')
        except (ValueError, EsquemaNoDisponible, PermissionError) as exc:
            # Ejecuta flash.
            flash(str(exc), 'error')
        except (Error, OSError):
            # Ejecuta log.exception.
            log.exception('Error de cambio de estado')
            # Ejecuta flash.
            flash('No se pudo actualizar el estado.', 'error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('modulos.listado',modulo=modulo))


# Define la función crear portal.
@modulos_bp.post('/clientes/portal')
@requiere_rol('ADMINISTRADOR','GERENTE')
def crear_portal():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Ejecuta ModulosRepository().crear_acceso_cliente.
        ModulosRepository().crear_acceso_cliente(request.form.get('id',''),request.form,session['rol'],session.get('sucursal_id'),session['usuario_id'])
        # Ejecuta flash.
        flash('Acceso al portal creado correctamente.','success')
    except (ValueError,PermissionError) as exc:flash(str(exc),'error')
    except IntegrityError:flash('El usuario, correo o cliente ya está registrado.','error')
    except (Error,OSError):
        # Ejecuta log.exception.
        log.exception('Error creando portal')
        # Ejecuta flash.
        flash('No se pudo crear el portal. Revisa la terminal.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('modulos.listado',modulo='clientes'))


# Define la función password usuario.
@modulos_bp.post('/usuarios/contrasena')
@requiere_central
def password_usuario():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Actualiza nueva.
    nueva=request.form.get('password','')
    # Evalúa la condición antes de continuar.
    if nueva!=request.form.get('confirmar_password',''):
        # Ejecuta flash.
        flash('Las contraseñas no coinciden.','error')
    else:
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta ModulosRepository().cambiar_password.
            ModulosRepository().cambiar_password(request.form.get('id',''),nueva,session['usuario_id'])
            # Ejecuta flash.
            flash('Contraseña actualizada mediante hash.','success')
        except ValueError as exc:flash(str(exc),'error')
        except (Error,OSError):
            # Ejecuta log.exception.
            log.exception('Error cambiando contraseña')
            # Ejecuta flash.
            flash('No se pudo actualizar la contraseña.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('modulos.listado',modulo='usuarios'))


# Define la función sincronizar.
@modulos_bp.post('/replicas/sincronizar')
@requiere_central
def sincronizar():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Actualiza sucursal.
    sucursal=request.form.get('sucursal','')
    # Evalúa la condición antes de continuar.
    if sucursal!='2':abort(400)  # Solo API Otay está operativa.
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza conteo.
        conteo=SucursalesAPIService().sincronizar(sucursal)
        # Ejecuta flash.
        flash('Sincronización completada. '+', '.join(f'{k}: {v}' for k,v in conteo.items()),'success')
    except (SucursalAPIError,Error,OSError,ValueError):
        # Ejecuta log.exception.
        log.exception('Error de sincronización de sucursal %s',sucursal)
        # Ejecuta flash.
        flash('La sincronización no pudo completarse. No se guardaron cambios parciales.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('modulos.listado',modulo='saldos'))


# Define la función pedir credito.
@modulos_bp.post('/creditos/solicitar')
@requiere_rol('ADMINISTRADOR','GERENTE')
def pedir_credito():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Actualiza cuenta.
    cuenta=request.form.get('cuenta','')
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cliente_global,id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s',(cuenta,))
            # Actualiza fila.
            fila=cur.fetchone();cur.close()
        # Evalúa la condición antes de continuar.
        if not fila or int(fila['id_sucursal']) not in sucursales_permitidas():abort(403)
        # Evalúa la condición antes de continuar.
        if fila['estatus']!='ACTIVA':raise ValueError('La cuenta debe estar activa')
        # Evalúa la condición antes de continuar.
        if es_central():
            # Actualiza limite.
            limite=_limite_credito(request.form.get('limite',''))
            # Actualiza datos.
            datos={'id_tarjeta_global':str(uuid4()),'id_cuenta_global':cuenta,'id_credito_global':str(uuid4()),'tipo':'CREDITO','ultimos_cuatro':str(uuid4().int)[-4:],'limite_credito':str(limite)}
            # Ejecuta _emitir_segun_sucursal.
            _emitir_segun_sucursal(fila['id_sucursal'],datos)
            # Ejecuta flash.
            flash('Crédito autorizado directamente.','success')
        else:
            # Ejecuta solicitar_credito.
            solicitar_credito(cuenta,fila['id_cliente_global'],fila['id_sucursal'],session['usuario_id'])
            # Ejecuta flash.
            flash('Solicitud enviada al Banco Central.','success')
    except (Error,OSError,ValueError,SucursalAPIError):
        # Ejecuta log.exception.
        log.exception('No se registró solicitud de crédito')
        # Ejecuta flash.
        flash('No se pudo guardar la solicitud de crédito.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('modulos.listado',modulo='tarjetas'))


# Define la función resolver credito.
@modulos_bp.post('/creditos/resolver')
@requiere_rol('ADMINISTRADOR')
def resolver_credito():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():abort(400)
    # Actualiza identificador.
    identificador=request.form.get('solicitud','')
    # Actualiza accion.
    accion=request.form.get('accion','')
    # Actualiza registro.
    registro=obtener(identificador)
    # Evalúa la condición antes de continuar.
    if not registro or registro['estado']!='PENDIENTE':
        # Ejecuta flash.
        flash('Solicitud no encontrada o ya resuelta.','error')
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('modulos.listado',modulo='creditos'))
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Evalúa la condición antes de continuar.
        if accion=='RECHAZAR':
            # Ejecuta resolver.
            resolver(identificador,'RECHAZADA',session['usuario_id'])
            # Ejecuta flash.
            flash('Solicitud de crédito rechazada.','success')
        elif accion=='AUTORIZAR':
            # Actualiza limite.
            limite=Decimal(str(request.form.get('limite','')))
            # Evalúa la condición antes de continuar.
            if not limite.is_finite() or limite<=0 or limite>Decimal('9999999.99') or limite.as_tuple().exponent < -2:
                # Interrumpe la operación y comunica el error.
                raise ValueError('El límite debe ser positivo, máximo 9,999,999.99 MXN y con dos decimales')
            # Administra el recurso mediante un contexto.
            with ConexionMySQL().abrir() as cn:
                # Actualiza cur.
                cur=cn.cursor(dictionary=True)
                # Ejecuta cur.execute.
                cur.execute('SELECT id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s AND id_cliente_global=%s',
                            (registro['id_cuenta_global'],registro['id_cliente_global']))
                # Actualiza cuenta.
                cuenta=cur.fetchone();cur.close()
            # Evalúa la condición antes de continuar.
            if not cuenta or cuenta['estatus']!='ACTIVA':raise ValueError('La cuenta debe estar ACTIVA antes de autorizar crédito')
            # Misma tarjeta-id en un segundo intento: la API es idempotente por UUID.
            from app.services.solicitudes_credito import reservar_tarjeta
            # Actualiza tarjeta.
            tarjeta=reservar_tarjeta(identificador)
            # Actualiza datos.
            datos={'id_tarjeta_global':tarjeta,'id_cuenta_global':registro['id_cuenta_global'],
                   'id_credito_global':str(uuid4()),'tipo':'CREDITO',
                   'ultimos_cuatro':str(uuid4().int)[-4:],'limite_credito':str(limite)}
            # Actualiza respuesta.
            respuesta=_emitir_segun_sucursal(cuenta['id_sucursal'],datos)
            # Evalúa la condición antes de continuar.
            if respuesta.get('estado') not in ('EMITIDA','YA_EXISTE'):raise SucursalAPIError('No se confirmó autorización')
            # Ejecuta resolver.
            resolver(identificador,'AUTORIZADA',session['usuario_id'],limite,tarjeta)
            # Ejecuta flash.
            flash('Crédito autorizado y tarjeta emitida con el límite indicado.','success')
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Evalúa la condición antes de continuar.
                if int(cuenta['id_sucursal'])==2:SucursalesAPIService().sincronizar(2)
            except (SucursalAPIError,Error,OSError):flash('Tarjeta autorizada; falta sincronizar el portal.','error')
        else:raise ValueError('Acción no permitida')
    except (InvalidOperation,ValueError,Error,OSError,SucursalAPIError) as exc:
        # Ejecuta log.warning.
        log.warning('No se resolvió crédito: %s',type(exc).__name__)
        # Ejecuta flash.
        flash(str(exc) if isinstance(exc,ValueError) else 'No se pudo confirmar la autorización en Otay. Verifica la tarjeta antes de repetir.','error')
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('modulos.listado',modulo='creditos'))


# Define la función  limite credito.
def _limite_credito(valor):
    # Ejecuta el bloque con manejo de excepciones.
    try: limite=Decimal(str(valor))
    except InvalidOperation:raise ValueError('Límite inválido')
    # Evalúa la condición antes de continuar.
    if not limite.is_finite() or limite<=0 or limite>Decimal('9999999.99') or limite.as_tuple().exponent < -2:raise ValueError('Límite inválido')
    # Devuelve el resultado al código que llamó la función.
    return limite

# Define la función  emitir segun sucursal.
def _emitir_segun_sucursal(sucursal,datos):
    # Importa las dependencias necesarias para este módulo.
    from app.services.central_local import tarjeta
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur=cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cliente_global,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s AND id_sucursal=%s',(datos['id_cuenta_global'],sucursal)); cuenta=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not cuenta or cuenta['estatus']!='ACTIVA':raise ValueError('Cuenta no activa')
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cliente_global FROM directorio_clientes WHERE id_cliente_global=%s FOR UPDATE',(cuenta['id_cliente_global'],));cur.fetchone()
            # Evalúa la condición antes de continuar.
            if int(sucursal)==1:
                # Actualiza respuesta.
                respuesta=tarjeta(cur,datos,session['usuario_id'])
            else:
                # Actualiza respuesta.
                respuesta=SucursalesAPIService().solicitar(2,'/api/sucursal/tarjetas','POST',datos)
            # Evalúa la condición antes de continuar.
            if respuesta.get('estado') not in ('EMITIDA','YA_EXISTE'):raise SucursalAPIError('Emisión no confirmada')
            # Ejecuta cn.commit.
            cn.commit()
        except Exception:cn.rollback();raise
        finally:cur.close()
    # Evalúa la condición antes de continuar.
    if int(sucursal)==2:
        # Ejecuta el bloque con manejo de excepciones.
        try:SucursalesAPIService().sincronizar(2)
        except (Error,OSError,SucursalAPIError):flash('Tarjeta emitida; falta sincronizar.','error')
    # Devuelve el resultado al código que llamó la función.
    return respuesta
