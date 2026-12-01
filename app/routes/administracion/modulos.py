"""Administración del banco y sus sucursales con ámbito comprobado en servidor."""
import logging
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from mysql.connector import Error, IntegrityError
from app.repositories.operaciones.modulos_repository import MODULOS, ModulosRepository, EsquemaNoDisponible
from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.repositories.sucursales.vistas_directorio import columnas_visibles
from app.routes.autenticacion.autenticacion import comprobar_csrf
from app.services.seguridad.permisos import requiere_rol, requiere_central
from app.services.seguridad.alcance import es_central, sucursales_permitidas
from app.services.tarjetas_creditos.solicitudes_credito import solicitar as solicitar_credito, pendientes, obtener, resolver
from app.services.sucursales.sucursales_api_service import SucursalesAPIService, SucursalAPIError

log=logging.getLogger(__name__)
modulos_bp=Blueprint('modulos',__name__,url_prefix='/banco')


def _puede_alta(modulo):
    return (modulo=='transferencias' and session.get('rol')=='CAJERO') or es_central() or (session.get('rol')=='GERENTE' and str(session.get('sucursal_id'))=='2' and modulo in ('clientes','transferencias'))


def _solicitudes_enriquecidas():
    registros=pendientes()
    if not registros:return []
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur=cn.cursor(dictionary=True)
        try:
            for r in registros:
                cur.execute('''SELECT c.numero_cuenta,c.estatus,c.id_cliente_global,c.id_sucursal,
                    CONCAT(COALESCE(p.nombre,''),' ',COALESCE(p.apellido_paterno,'')) AS cliente
                    FROM directorio_cuentas c JOIN directorio_clientes p ON p.id_cliente_global=c.id_cliente_global
                    WHERE c.id_cuenta_global=%s''',(r['id_cuenta_global'],))
                cuenta=cur.fetchone()
                r['cuenta']=cuenta
                cur.execute('''SELECT COUNT(*) AS cantidad,COALESCE(SUM(ABS(m.monto)),0) AS volumen
                    FROM (SELECT id_cuenta_global,monto FROM replica_movimientos WHERE id_sucursal=2 UNION ALL SELECT id_cuenta_global,monto FROM central_movimientos) m WHERE m.id_cuenta_global=%s''',(r['id_cuenta_global'],))
                r['movimientos']=cur.fetchone()
                cur.execute('SELECT saldo FROM (SELECT id_cuenta_global,saldo FROM replica_cuentas WHERE id_sucursal=2 UNION ALL SELECT id_cuenta_global,saldo FROM central_cuentas) AS saldos WHERE id_cuenta_global=%s',(r['id_cuenta_global'],))
                saldo=cur.fetchone();r['saldo']=saldo['saldo'] if saldo else None
            return registros
        finally:cur.close()


def _pagina(modulo,form_data=None,abrir_modal=False,error_formulario=None):
    cfg=MODULOS[modulo]
    repo=ModulosRepository()
    registros=[];error=None;opciones={};solicitudes=[]
    rol=session.get('rol')
    rol_consulta='ADMINISTRADOR' if es_central() else rol
    try:
        registros=[] if modulo=='transferencias' and rol=='CAJERO' else repo.listar(modulo,rol_consulta,session.get('sucursal_id'),request.args.get('buscar','').strip())
    except (Error,OSError,EsquemaNoDisponible,PermissionError):
        log.exception('Error leyendo %s',modulo)
        error='No se pudieron consultar estos registros. Revisa las tablas de MySQL.'
    if cfg.get('alta') and _puede_alta(modulo) and modulo!='transferencias':
        try:opciones=repo.opciones(rol,session.get('sucursal_id'))
        except (Error,OSError,EsquemaNoDisponible,PermissionError,ValueError):
            log.exception('Error consultando opciones')
            error='No se pudieron cargar los catálogos para el formulario.'
    if modulo=='creditos' and es_central():
        try:solicitudes=_solicitudes_enriquecidas()
        except (Error,OSError,ValueError):
            log.exception('Error consultando solicitudes de crédito')
            error='No se pudieron consultar las solicitudes de crédito.'
    columnas=columnas_visibles(registros,modulo)
    return render_template('central/modulo.html',modulo=modulo,cfg=cfg,registros=registros,
        columnas=columnas,opciones=opciones,error=error,form_data=form_data or {},
        abrir_modal=abrir_modal,error_formulario=error_formulario,puede_alta=_puede_alta(modulo),solicitudes=solicitudes,referencia_transferencia=str(uuid4()))


@modulos_bp.get('/<modulo>')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def listado(modulo):
    if modulo not in MODULOS:abort(404)
    if not es_central() and session['rol'] not in MODULOS[modulo]['roles']:abort(403)
    return _pagina(modulo,abrir_modal=request.args.get('modal')=='1')


@modulos_bp.post('/<modulo>/nuevo')
@requiere_rol('ADMINISTRADOR','GERENTE','CAJERO')
def nuevo(modulo):
    if modulo not in MODULOS:abort(404)
    if not MODULOS[modulo].get('alta') or not _puede_alta(modulo):abort(403)
    if not comprobar_csrf():
        flash('Formulario caducado','error')
        return redirect(url_for('modulos.listado',modulo=modulo,modal=1))
    try:
        if modulo=='transferencias':
            from app.services.operaciones.transferencias import ejecutar
            tid,estado=ejecutar(request.form.get('origen',''),request.form.get('destino',''),request.form.get('monto',''),request.form.get('referencia',''),session['usuario_id'],session['rol'],session.get('sucursal_id'),request.form.get('referencia_transferencia',''))
            flash('Transferencia completada.' if estado=='COMPLETADA' else 'Transferencia en revisión técnica. No repitas la operación. Referencia: '+tid,'success' if estado=='COMPLETADA' else 'error')
            if estado=='COMPLETADA':
                try:
                    # Administra el recurso mediante un contexto.
                    with ConexionMySQL().abrir() as cn:
                        cur=cn.cursor();cur.execute('SELECT 1 FROM transferencias WHERE id_transferencia=%s AND (id_sucursal_origen=2 OR id_sucursal_destino=2)',(tid,));remota=cur.fetchone();cur.close()
                    if remota:SucursalesAPIService().sincronizar(2)
                except (Error,OSError,SucursalAPIError):flash('Transferencia confirmada; falta actualizar la réplica.','error')
            return redirect(url_for('modulos.listado',modulo=modulo))
        resultado=ModulosRepository().crear(modulo,request.form,session['rol'],
                                             session['usuario_id'],session.get('sucursal_id'))
    except (ValueError,EsquemaNoDisponible,PermissionError) as exc:error_formulario=str(exc)
    except IntegrityError as exc:
        log.warning('Alta %s: restricción MySQL %s',modulo,exc.errno)
        error_formulario=f'No se pudo registrar: registro duplicado o referencia inválida (MySQL {exc.errno}).'
    except (Error,OSError,SucursalAPIError) as exc:
        log.exception('Fallo alta %s',modulo)
        error_formulario='No se confirmó el registro. Si Otay perdió conexión, revisa los registros antes de repetir.' + (f' Código MySQL: {exc.errno}.' if isinstance(exc,Error) else '')
    else:
        # El alta ya fue confirmada por el motor correspondiente.
        if resultado.get('solicitud_credito'):
            try:
                solicitar_credito(resultado['cuentas'][0],resultado['id_cliente'],
                                 resultado['sucursal'],session['usuario_id'])
            except (OSError,ValueError):
                log.exception('No se pudo persistir solicitud de crédito')
                flash('Cliente registrado, pero la solicitud de crédito no quedó guardada. Regístrala desde Tarjetas.','error')
        if resultado.get('cuentas') and resultado.get('sucursal')==1:
            flash('Cuenta central ACTIVA registrada en MySQL.','success')
        elif resultado.get('cuentas'):
            try:
                api = SucursalesAPIService()
                for cuenta in resultado['cuentas']:
                    tarjeta = api.solicitar(2, '/api/sucursal/cuentas/' + cuenta + '/debito-automatico', 'POST', {})
                    if tarjeta.get('estado') not in ('EMITIDA', 'YA_EXISTE'):
                        raise SucursalAPIError('Débito no confirmado')
                api.sincronizar(2)
                flash('Cliente y cuenta registrados; cuenta ACTIVA.', 'success')
            except (SucursalAPIError,Error,OSError):
                log.warning('Apertura confirmada; débito o réplica sin confirmar',exc_info=True)
                flash('Cuenta ACTIVA registrada. No se confirmó la tarjeta o la réplica; revisa la conexión.', 'error')
        else:
            flash('Registro guardado correctamente. Las transferencias son solicitudes pendientes.','success')
        return redirect(url_for('modulos.listado',modulo=modulo))
    return _pagina(modulo,{k:v for k,v in request.form.items() if k not in ('_csrf','password','confirmar_password')},True,error_formulario=error_formulario)


@modulos_bp.post('/<modulo>/estado')
@requiere_rol('ADMINISTRADOR','GERENTE')
def estado(modulo):
    if modulo not in MODULOS or not MODULOS[modulo].get('editable'):abort(403)
    if not comprobar_csrf():abort(400)
    if modulo == 'cuentas':
        from app.services.operaciones.estados_cuenta import cambiar_estado
        try:
            resultado = cambiar_estado(request.form.get('id', ''), request.form.get('estado', ''),
                                       session['usuario_id'], session['rol'], session.get('sucursal_id'))
            if resultado == 'ACTUALIZADA_SIN_REPLICA':
                flash('Estado confirmado; falta actualizar la réplica de Otay.', 'error')
            elif resultado == 'ACTUALIZADA_SIN_TARJETA':
                flash('Cuenta ACTIVA, pero falta generar el débito automático. Reintenta Estado → Activa tras revisar la API.', 'error')
            else:
                flash('Estado de cuenta confirmado correctamente.', 'success')
        except (ValueError, EsquemaNoDisponible, PermissionError, SucursalAPIError) as exc:
            flash(str(exc), 'error')
        except (Error, OSError):
            log.exception('Error actualizando cuenta')
            flash('No se pudo confirmar el estado. Revisa Otay antes de repetir.', 'error')
    else:
        if not es_central(): abort(403)
        try:
            ModulosRepository().cambiar_estado(modulo, request.form.get('id', ''),
                                             request.form.get('estado', ''), session['usuario_id'])
            flash('Estado actualizado correctamente.', 'success')
        except (ValueError, EsquemaNoDisponible, PermissionError) as exc:
            flash(str(exc), 'error')
        except (Error, OSError):
            log.exception('Error de cambio de estado')
            flash('No se pudo actualizar el estado.', 'error')
    return redirect(url_for('modulos.listado',modulo=modulo))


@modulos_bp.post('/clientes/portal')
@requiere_rol('ADMINISTRADOR','GERENTE')
def crear_portal():
    if not comprobar_csrf():abort(400)
    try:
        ModulosRepository().crear_acceso_cliente(request.form.get('id',''),request.form,session['rol'],session.get('sucursal_id'),session['usuario_id'])
        flash('Acceso al portal creado correctamente.','success')
    except (ValueError,PermissionError) as exc:flash(str(exc),'error')
    except IntegrityError:flash('El usuario, correo o cliente ya está registrado.','error')
    except (Error,OSError):
        log.exception('Error creando portal')
        flash('No se pudo crear el portal. Revisa la terminal.','error')
    return redirect(url_for('modulos.listado',modulo='clientes'))


@modulos_bp.post('/usuarios/contrasena')
@requiere_central
def password_usuario():
    if not comprobar_csrf():abort(400)
    nueva=request.form.get('password','')
    if nueva!=request.form.get('confirmar_password',''):
        flash('Las contraseñas no coinciden.','error')
    else:
        try:
            ModulosRepository().cambiar_password(request.form.get('id',''),nueva,session['usuario_id'])
            flash('Contraseña actualizada mediante hash.','success')
        except ValueError as exc:flash(str(exc),'error')
        except (Error,OSError):
            log.exception('Error cambiando contraseña')
            flash('No se pudo actualizar la contraseña.','error')
    return redirect(url_for('modulos.listado',modulo='usuarios'))


@modulos_bp.post('/replicas/sincronizar')
@requiere_central
def sincronizar():
    if not comprobar_csrf():abort(400)
    sucursal=request.form.get('sucursal','')
    if sucursal!='2':abort(400)  # Solo API Otay está operativa.
    try:
        conteo=SucursalesAPIService().sincronizar(sucursal)
        flash('Sincronización completada. '+', '.join(f'{k}: {v}' for k,v in conteo.items()),'success')
    except (SucursalAPIError,Error,OSError,ValueError):
        log.exception('Error de sincronización de sucursal %s',sucursal)
        flash('La sincronización no pudo completarse. No se guardaron cambios parciales.','error')
    return redirect(url_for('modulos.listado',modulo='saldos'))


@modulos_bp.post('/creditos/solicitar')
@requiere_rol('ADMINISTRADOR','GERENTE')
def pedir_credito():
    if not comprobar_csrf():abort(400)
    cuenta=request.form.get('cuenta','')
    try:
        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur=cn.cursor(dictionary=True)
            cur.execute('SELECT id_cliente_global,id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s',(cuenta,))
            fila=cur.fetchone();cur.close()
        if not fila or int(fila['id_sucursal']) not in sucursales_permitidas():abort(403)
        if fila['estatus']!='ACTIVA':raise ValueError('La cuenta debe estar activa')
        if es_central():
            limite=_limite_credito(request.form.get('limite',''))
            datos={'id_tarjeta_global':str(uuid4()),'id_cuenta_global':cuenta,'id_credito_global':str(uuid4()),'tipo':'CREDITO','ultimos_cuatro':str(uuid4().int)[-4:],'limite_credito':str(limite)}
            _emitir_segun_sucursal(fila['id_sucursal'],datos)
            flash('Crédito autorizado directamente.','success')
        else:
            solicitar_credito(cuenta,fila['id_cliente_global'],fila['id_sucursal'],session['usuario_id'])
            flash('Solicitud enviada al Banco Central.','success')
    except (Error,OSError,ValueError,SucursalAPIError):
        log.exception('No se registró solicitud de crédito')
        flash('No se pudo guardar la solicitud de crédito.','error')
    return redirect(url_for('modulos.listado',modulo='tarjetas'))


@modulos_bp.post('/creditos/resolver')
@requiere_rol('ADMINISTRADOR')
def resolver_credito():
    if not comprobar_csrf():abort(400)
    identificador=request.form.get('solicitud','')
    accion=request.form.get('accion','')
    registro=obtener(identificador)
    if not registro or registro['estado']!='PENDIENTE':
        flash('Solicitud no encontrada o ya resuelta.','error')
        return redirect(url_for('modulos.listado',modulo='creditos'))
    try:
        if accion=='RECHAZAR':
            resolver(identificador,'RECHAZADA',session['usuario_id'])
            flash('Solicitud de crédito rechazada.','success')
        elif accion=='AUTORIZAR':
            limite=Decimal(str(request.form.get('limite','')))
            if not limite.is_finite() or limite<=0 or limite>Decimal('9999999.99') or limite.as_tuple().exponent < -2:
                raise ValueError('El límite debe ser positivo, máximo 9,999,999.99 MXN y con dos decimales')
            # Administra el recurso mediante un contexto.
            with ConexionMySQL().abrir() as cn:
                cur=cn.cursor(dictionary=True)
                cur.execute('SELECT id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s AND id_cliente_global=%s',
                            (registro['id_cuenta_global'],registro['id_cliente_global']))
                cuenta=cur.fetchone();cur.close()
            if not cuenta or cuenta['estatus']!='ACTIVA':raise ValueError('La cuenta debe estar ACTIVA antes de autorizar crédito')
            # Misma tarjeta-id en un segundo intento: la API es idempotente por UUID.
            from app.services.tarjetas_creditos.solicitudes_credito import reservar_tarjeta
            tarjeta=reservar_tarjeta(identificador)
            datos={'id_tarjeta_global':tarjeta,'id_cuenta_global':registro['id_cuenta_global'],
                   'id_credito_global':str(uuid4()),'tipo':'CREDITO',
                   'ultimos_cuatro':str(uuid4().int)[-4:],'limite_credito':str(limite)}
            respuesta=_emitir_segun_sucursal(cuenta['id_sucursal'],datos)
            if respuesta.get('estado') not in ('EMITIDA','YA_EXISTE'):raise SucursalAPIError('No se confirmó autorización')
            resolver(identificador,'AUTORIZADA',session['usuario_id'],limite,tarjeta)
            flash('Crédito autorizado y tarjeta emitida con el límite indicado.','success')
            try:
                if int(cuenta['id_sucursal'])==2:SucursalesAPIService().sincronizar(2)
            except (SucursalAPIError,Error,OSError):flash('Tarjeta autorizada; falta sincronizar el portal.','error')
        else:raise ValueError('Acción no permitida')
    except (InvalidOperation,ValueError,Error,OSError,SucursalAPIError) as exc:
        log.warning('No se resolvió crédito: %s',type(exc).__name__)
        flash(str(exc) if isinstance(exc,ValueError) else 'No se pudo confirmar la autorización en Otay. Verifica la tarjeta antes de repetir.','error')
    return redirect(url_for('modulos.listado',modulo='creditos'))


def _limite_credito(valor):
    try: limite=Decimal(str(valor))
    except InvalidOperation:raise ValueError('Límite inválido')
    if not limite.is_finite() or limite<=0 or limite>Decimal('9999999.99') or limite.as_tuple().exponent < -2:raise ValueError('Límite inválido')
    return limite

def _emitir_segun_sucursal(sucursal,datos):
    from app.services.sucursales.central_local import tarjeta
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur=cn.cursor(dictionary=True)
        try:
            cur.execute('SELECT id_cliente_global,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s AND id_sucursal=%s',(datos['id_cuenta_global'],sucursal)); cuenta=cur.fetchone()
            if not cuenta or cuenta['estatus']!='ACTIVA':raise ValueError('Cuenta no activa')
            cur.execute('SELECT id_cliente_global FROM directorio_clientes WHERE id_cliente_global=%s FOR UPDATE',(cuenta['id_cliente_global'],));cur.fetchone()
            if int(sucursal)==1:
                respuesta=tarjeta(cur,datos,session['usuario_id'])
            else:
                respuesta=SucursalesAPIService().solicitar(2,'/api/sucursal/tarjetas','POST',datos)
            if respuesta.get('estado') not in ('EMITIDA','YA_EXISTE'):raise SucursalAPIError('Emisión no confirmada')
            cn.commit()
        except Exception:cn.rollback();raise
        finally:cur.close()
    if int(sucursal)==2:
        try:SucursalesAPIService().sincronizar(2)
        except (Error,OSError,SucursalAPIError):flash('Tarjeta emitida; falta sincronizar.','error')
    return respuesta
