"""Cambios administrativos de estado de cuentas (sistema académico).

Banco Central posee el directorio MySQL. Otay lleva su libro de saldos en SQL
Server: se exige confirmación remota *antes* de mostrar un cambio como finalizado.
No se permiten cancelaciones con saldo distinto de cero ni créditos utilizados.
"""
from decimal import Decimal
from uuid import UUID

from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.repositories.operaciones.modulos_repository import ModulosRepository, EsquemaNoDisponible
from app.services.seguridad.alcance import sucursales_permitidas
from app.services.sucursales.sucursales_api_service import SucursalesAPIService, SucursalAPIError

ESTADOS = frozenset({'ACTIVA', 'PENDIENTE', 'CANCELADA'})
# SQL Server Otay existente admite BLOQUEADA pero no PENDIENTE por su CHECK.
ESTADO_OTAY = {'ACTIVA': 'ACTIVA', 'PENDIENTE': 'BLOQUEADA', 'CANCELADA': 'CANCELADA'}


def cambiar_estado(id_cuenta, destino, id_usuario, rol, sucursal):
    """Aplica el cambio sin suplantar la autoridad del libro mayor de Otay.

    Para Otay: consultar cuenta -> API de cambio (o apertura) -> verificar ->
    actualizar directorio central con condición de estado anterior. Si falla
    MySQL tras respuesta remota, nunca se simula un rollback distribuido:
    se advierte y se reconcilia explícitamente.
    """
    if rol not in ('ADMINISTRADOR', 'GERENTE'):
        raise PermissionError('Solo administrador o gerente pueden cambiar estados.')
    try:
        uid = str(UUID(str(id_cuenta)))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError('Identificador de cuenta inválido.') from exc
    if destino not in ESTADOS:
        raise ValueError('Selecciona ACTIVA, PENDIENTE o CANCELADA.')

    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur = cn.cursor(dictionary=True)
        try:
            cur.execute('''SELECT id_cuenta_global,numero_cuenta,id_cliente_global,
                id_tipo_cuenta,id_sucursal,estatus FROM directorio_cuentas
                WHERE id_cuenta_global=%s''', (uid,))
            cuenta = cur.fetchone()
        finally:
            cur.close()
    if not cuenta:
        raise ValueError('La cuenta no existe.')
    branch = int(cuenta['id_sucursal'])
    if branch not in sucursales_permitidas(rol, sucursal):
        raise PermissionError('La cuenta no pertenece a una sucursal bajo tu responsabilidad.')

    anterior = str(cuenta['estatus'])
    if destino == 'CANCELADA' and branch == 1:
        # El saldo es la fuente central real, no una réplica.
        with ConexionMySQL().abrir() as cn:
            cur = cn.cursor(dictionary=True)
            try:
                cur.execute('SELECT saldo FROM central_cuentas WHERE id_cuenta_global=%s', (uid,))
                ledger = cur.fetchone()
                if ledger and Decimal(str(ledger['saldo'])) != 0:
                    raise ValueError('No se puede cancelar una cuenta con saldo distinto de $0.00.')
                cur.execute('''SELECT 1 FROM central_creditos cr
                    JOIN central_tarjetas t ON t.id_tarjeta_global=cr.id_tarjeta_global
                    WHERE t.id_cuenta_global=%s AND cr.saldo_utilizado>0 LIMIT 1''', (uid,))
                if cur.fetchone():
                    raise ValueError('No se puede cancelar con crédito utilizado.')
            finally:
                cur.close()

    if branch == 1 and destino == 'ACTIVA':
        # No inventar una cuenta central sin libro mayor.
        with ConexionMySQL().abrir() as cn:
            cur = cn.cursor()
            try:
                cur.execute('SELECT 1 FROM central_cuentas WHERE id_cuenta_global=%s', (uid,))
                if not cur.fetchone():
                    raise ValueError('La cuenta carece de registro en central_cuentas.')
            finally:
                cur.close()

    if branch == 2:
        _actualizar_otay(cuenta, destino)

    # Optimistic compare-and-set: no sobreescribir una intervención concurrente.
    with ConexionMySQL().abrir() as cn:
        cur = cn.cursor(dictionary=True)
        try:
            cols = ModulosRepository._columnas(cur, 'directorio_cuentas')
            meta = str(cols['estatus'].get('Type', '')).lower()
            if meta.startswith(('enum(', 'set(')):
                import re
                if destino not in re.findall(r"'([^']*)'", meta):
                    raise EsquemaNoDisponible('MySQL no admite el estado solicitado. Revisa el esquema de directorio_cuentas.')
            if anterior == destino:
                cn.rollback()
                # No devuelve todavía: Otay puede necesitar tarjeta o réplica.
            else:
                cur.execute('''UPDATE directorio_cuentas SET estatus=%s
                    WHERE id_cuenta_global=%s AND id_sucursal=%s AND estatus=%s''',
                    (destino, uid, branch, anterior))
                if cur.rowcount != 1:
                    raise SucursalAPIError('El estado central cambió durante la petición. Conciliar con Otay antes de repetir.')
                ModulosRepository()._auditar(cur, id_usuario, 'CAMBIAR_ESTADO_CUENTA', 'directorio_cuentas', uid)
                cn.commit()
        except Exception:
            cn.rollback()
            raise
        finally:
            cur.close()

    if branch == 2:
        api = SucursalesAPIService()
        if destino == 'ACTIVA':
            try:
                tarjeta = api.solicitar(2, '/api/sucursal/cuentas/' + uid + '/debito-automatico', 'POST', {})
                if tarjeta.get('estado') not in ('EMITIDA', 'YA_EXISTE'):
                    return 'ACTUALIZADA_SIN_TARJETA'
            except (SucursalAPIError, OSError):
                return 'ACTUALIZADA_SIN_TARJETA'
        try:
            api.sincronizar(2)
        except (SucursalAPIError, OSError):
            return 'ACTUALIZADA_SIN_REPLICA'
    return 'SIN_CAMBIOS' if anterior == destino else 'ACTUALIZADA'



def _consultar_otay(cuenta, api=None):
    """Valida la sede e identidad de la cuenta antes de leer o modificar Otay."""
    api = api if api is not None else SucursalesAPIService()
    uid = str(cuenta['id_cuenta_global'])
    salud = api.solicitar(2, '/api/sucursal/salud')
    if salud.get('estado') != 'ok' or str(salud.get('id_sucursal')) != '2':
        raise SucursalAPIError('No se confirmó la identidad o conexión de Otay.')
    remoto = api.solicitar(2, '/api/sucursal/cuentas/' + uid, permitir_no_encontrada=True)
    if remoto is not None and (
        str(remoto.get('id_cuenta_global', '')).lower() != uid.lower()
        or str(remoto.get('numero_cuenta')) != str(cuenta['numero_cuenta'])
    ):
        raise SucursalAPIError('La cuenta de Otay no coincide con MySQL: no se realizó el cambio.')
    return remoto

def _actualizar_otay(cuenta, destino):
    """Verifica identidad y estatus remotos. Nunca reabre otra cuenta."""
    api = SucursalesAPIService()
    uid = str(cuenta['id_cuenta_global'])
    ruta = '/api/sucursal/cuentas/' + uid
    remoto = _consultar_otay(cuenta, api)
    if remoto is not None:
        if destino != 'ACTIVA' or remoto.get('estatus') != 'ACTIVA':
            api.solicitar(2, ruta + '/estado', 'PATCH', {
                'estatus': destino, 'numero_cuenta': str(cuenta['numero_cuenta'])
            })
    elif destino == 'ACTIVA':
        datos = {k: str(cuenta[k]) for k in
                 ('id_cuenta_global', 'numero_cuenta', 'id_cliente_global',
                  'id_tipo_cuenta', 'id_sucursal')}
        respuesta = api.solicitar(2, '/api/sucursal/cuentas', 'POST', datos)
        if (respuesta.get('estado') not in ('CREADA', 'YA_EXISTE')
                or str(respuesta.get('id_cuenta_global', '')).lower() != uid.lower()):
            raise SucursalAPIError('Otay no confirmó la apertura.')
    # Si Otay todavía no tiene el registro, un estado no operativo se conserva
    # solo en el directorio. La apertura posterior exigirá la API.
    verificacion = api.solicitar(2, ruta, permitir_no_encontrada=True)
    if destino == 'ACTIVA':
        if not verificacion or verificacion.get('estatus') != 'ACTIVA':
            raise SucursalAPIError('No se verificó una cuenta ACTIVA en SQL Server.')
    elif verificacion and verificacion.get('estatus') != ESTADO_OTAY[destino]:
        raise SucursalAPIError('El nuevo estado remoto no coincide con el solicitado.')
    if verificacion and str(verificacion.get('numero_cuenta')) != str(cuenta['numero_cuenta']):
        raise SucursalAPIError('Número remoto no coincide; revisar manualmente.')
