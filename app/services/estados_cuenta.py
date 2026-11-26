"""Cambios administrativos de estado de cuentas (sistema académico).

Banco Central posee el directorio MySQL. Otay lleva su libro de saldos en SQL
Server: se exige confirmación remota *antes* de mostrar un cambio como finalizado.
No se permiten cancelaciones con saldo distinto de cero ni créditos utilizados.
"""
# Importa las dependencias necesarias para este módulo.
from decimal import Decimal
# Importa las dependencias necesarias para este módulo.
from uuid import UUID

# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import ModulosRepository, EsquemaNoDisponible
# Importa las dependencias necesarias para este módulo.
from app.services.alcance import sucursales_permitidas
# Importa las dependencias necesarias para este módulo.
from app.services.sucursales_api_service import SucursalesAPIService, SucursalAPIError

# Actualiza ESTADOS.
ESTADOS = frozenset({'ACTIVA', 'PENDIENTE', 'CANCELADA'})
# SQL Server Otay existente admite BLOQUEADA pero no PENDIENTE por su CHECK.
ESTADO_OTAY = {'ACTIVA': 'ACTIVA', 'PENDIENTE': 'BLOQUEADA', 'CANCELADA': 'CANCELADA'}


# Define la función cambiar estado.
def cambiar_estado(id_cuenta, destino, id_usuario, rol, sucursal):
    """Aplica el cambio sin suplantar la autoridad del libro mayor de Otay.

    Para Otay: consultar cuenta -> API de cambio (o apertura) -> verificar ->
    actualizar directorio central con condición de estado anterior. Si falla
    MySQL tras respuesta remota, nunca se simula un rollback distribuido:
    se advierte y se reconcilia explícitamente.
    """
    # Evalúa la condición antes de continuar.
    if rol not in ('ADMINISTRADOR', 'GERENTE'):
        # Interrumpe la operación y comunica el error.
        raise PermissionError('Solo administrador o gerente pueden cambiar estados.')
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza uid.
        uid = str(UUID(str(id_cuenta)))
    except (TypeError, ValueError, AttributeError) as exc:
        # Interrumpe la operación y comunica el error.
        raise ValueError('Identificador de cuenta inválido.') from exc
    # Evalúa la condición antes de continuar.
    if destino not in ESTADOS:
        # Interrumpe la operación y comunica el error.
        raise ValueError('Selecciona ACTIVA, PENDIENTE o CANCELADA.')

    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur = cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('''SELECT id_cuenta_global,numero_cuenta,id_cliente_global,
                id_tipo_cuenta,id_sucursal,estatus FROM directorio_cuentas
                WHERE id_cuenta_global=%s''', (uid,))
            # Actualiza cuenta.
            cuenta = cur.fetchone()
        finally:
            # Ejecuta cur.close.
            cur.close()
    # Evalúa la condición antes de continuar.
    if not cuenta:
        # Interrumpe la operación y comunica el error.
        raise ValueError('La cuenta no existe.')
    # Actualiza branch.
    branch = int(cuenta['id_sucursal'])
    # Evalúa la condición antes de continuar.
    if branch not in sucursales_permitidas(rol, sucursal):
        # Interrumpe la operación y comunica el error.
        raise PermissionError('La cuenta no pertenece a una sucursal bajo tu responsabilidad.')

    # Actualiza anterior.
    anterior = str(cuenta['estatus'])
    # Evalúa la condición antes de continuar.
    if destino == 'CANCELADA' and branch == 1:
        # El saldo es la fuente central real, no una réplica.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur = cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT saldo FROM central_cuentas WHERE id_cuenta_global=%s', (uid,))
                # Actualiza ledger.
                ledger = cur.fetchone()
                # Evalúa la condición antes de continuar.
                if ledger and Decimal(str(ledger['saldo'])) != 0:
                    # Interrumpe la operación y comunica el error.
                    raise ValueError('No se puede cancelar una cuenta con saldo distinto de $0.00.')
                # Ejecuta cur.execute.
                cur.execute('''SELECT 1 FROM central_creditos cr
                    JOIN central_tarjetas t ON t.id_tarjeta_global=cr.id_tarjeta_global
                    WHERE t.id_cuenta_global=%s AND cr.saldo_utilizado>0 LIMIT 1''', (uid,))
                # Evalúa la condición antes de continuar.
                if cur.fetchone():
                    # Interrumpe la operación y comunica el error.
                    raise ValueError('No se puede cancelar con crédito utilizado.')
            finally:
                # Ejecuta cur.close.
                cur.close()

    # Evalúa la condición antes de continuar.
    if branch == 1 and destino == 'ACTIVA':
        # No inventar una cuenta central sin libro mayor.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur = cn.cursor()
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT 1 FROM central_cuentas WHERE id_cuenta_global=%s', (uid,))
                # Evalúa la condición antes de continuar.
                if not cur.fetchone():
                    # Interrumpe la operación y comunica el error.
                    raise ValueError('La cuenta carece de registro en central_cuentas.')
            finally:
                # Ejecuta cur.close.
                cur.close()

    # Evalúa la condición antes de continuar.
    if branch == 2:
        # Ejecuta _actualizar_otay.
        _actualizar_otay(cuenta, destino)

    # Optimistic compare-and-set: no sobreescribir una intervención concurrente.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur = cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Actualiza cols.
            cols = ModulosRepository._columnas(cur, 'directorio_cuentas')
            # Actualiza meta.
            meta = str(cols['estatus'].get('Type', '')).lower()
            # Evalúa la condición antes de continuar.
            if meta.startswith(('enum(', 'set(')):
                # Importa las dependencias necesarias para este módulo.
                import re
                # Evalúa la condición antes de continuar.
                if destino not in re.findall(r"'([^']*)'", meta):
                    # Interrumpe la operación y comunica el error.
                    raise EsquemaNoDisponible('MySQL no admite el estado solicitado. Revisa el esquema de directorio_cuentas.')
            # Evalúa la condición antes de continuar.
            if anterior == destino:
                # Ejecuta cn.rollback.
                cn.rollback()
                # No devuelve todavía: Otay puede necesitar tarjeta o réplica.
            else:
                # Ejecuta cur.execute.
                cur.execute('''UPDATE directorio_cuentas SET estatus=%s
                    WHERE id_cuenta_global=%s AND id_sucursal=%s AND estatus=%s''',
                    (destino, uid, branch, anterior))
                # Evalúa la condición antes de continuar.
                if cur.rowcount != 1:
                    # Interrumpe la operación y comunica el error.
                    raise SucursalAPIError('El estado central cambió durante la petición. Conciliar con Otay antes de repetir.')
                # Ejecuta ModulosRepository()._auditar.
                ModulosRepository()._auditar(cur, id_usuario, 'CAMBIAR_ESTADO_CUENTA', 'directorio_cuentas', uid)
                # Ejecuta cn.commit.
                cn.commit()
        except Exception:
            # Ejecuta cn.rollback.
            cn.rollback()
            # Interrumpe la operación y comunica el error.
            raise
        finally:
            # Ejecuta cur.close.
            cur.close()

    # Evalúa la condición antes de continuar.
    if branch == 2:
        # Actualiza api.
        api = SucursalesAPIService()
        # Evalúa la condición antes de continuar.
        if destino == 'ACTIVA':
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza tarjeta.
                tarjeta = api.solicitar(2, '/api/sucursal/cuentas/' + uid + '/debito-automatico', 'POST', {})
                # Evalúa la condición antes de continuar.
                if tarjeta.get('estado') not in ('EMITIDA', 'YA_EXISTE'):
                    # Devuelve el resultado al código que llamó la función.
                    return 'ACTUALIZADA_SIN_TARJETA'
            except (SucursalAPIError, OSError):
                # Devuelve el resultado al código que llamó la función.
                return 'ACTUALIZADA_SIN_TARJETA'
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta api.sincronizar.
            api.sincronizar(2)
        except (SucursalAPIError, OSError):
            # Devuelve el resultado al código que llamó la función.
            return 'ACTUALIZADA_SIN_REPLICA'
    # Devuelve el resultado al código que llamó la función.
    return 'SIN_CAMBIOS' if anterior == destino else 'ACTUALIZADA'



# Define la función  consultar otay.
def _consultar_otay(cuenta, api=None):
    """Valida la sede e identidad de la cuenta antes de leer o modificar Otay."""
    # Actualiza api.
    api = api if api is not None else SucursalesAPIService()
    # Actualiza uid.
    uid = str(cuenta['id_cuenta_global'])
    # Actualiza salud.
    salud = api.solicitar(2, '/api/sucursal/salud')
    # Evalúa la condición antes de continuar.
    if salud.get('estado') != 'ok' or str(salud.get('id_sucursal')) != '2':
        # Interrumpe la operación y comunica el error.
        raise SucursalAPIError('No se confirmó la identidad o conexión de Otay.')
    # Actualiza remoto.
    remoto = api.solicitar(2, '/api/sucursal/cuentas/' + uid, permitir_no_encontrada=True)
    # Evalúa la condición antes de continuar.
    if remoto is not None and (
        str(remoto.get('id_cuenta_global', '')).lower() != uid.lower()
        or str(remoto.get('numero_cuenta')) != str(cuenta['numero_cuenta'])
    ):
        # Interrumpe la operación y comunica el error.
        raise SucursalAPIError('La cuenta de Otay no coincide con MySQL: no se realizó el cambio.')
    # Devuelve el resultado al código que llamó la función.
    return remoto

# Define la función  actualizar otay.
def _actualizar_otay(cuenta, destino):
    """Verifica identidad y estatus remotos. Nunca reabre otra cuenta."""
    # Actualiza api.
    api = SucursalesAPIService()
    # Actualiza uid.
    uid = str(cuenta['id_cuenta_global'])
    # Actualiza ruta.
    ruta = '/api/sucursal/cuentas/' + uid
    # Actualiza remoto.
    remoto = _consultar_otay(cuenta, api)
    # Evalúa la condición antes de continuar.
    if remoto is not None:
        # Evalúa la condición antes de continuar.
        if destino != 'ACTIVA' or remoto.get('estatus') != 'ACTIVA':
            # Ejecuta api.solicitar.
            api.solicitar(2, ruta + '/estado', 'PATCH', {
                'estatus': destino, 'numero_cuenta': str(cuenta['numero_cuenta'])
            })
    elif destino == 'ACTIVA':
        # Actualiza datos.
        datos = {k: str(cuenta[k]) for k in
                 ('id_cuenta_global', 'numero_cuenta', 'id_cliente_global',
                  'id_tipo_cuenta', 'id_sucursal')}
        # Actualiza respuesta.
        respuesta = api.solicitar(2, '/api/sucursal/cuentas', 'POST', datos)
        # Evalúa la condición antes de continuar.
        if (respuesta.get('estado') not in ('CREADA', 'YA_EXISTE')
                or str(respuesta.get('id_cuenta_global', '')).lower() != uid.lower()):
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError('Otay no confirmó la apertura.')
    # Si Otay todavía no tiene el registro, un estado no operativo se conserva
    # solo en el directorio. La apertura posterior exigirá la API.
    verificacion = api.solicitar(2, ruta, permitir_no_encontrada=True)
    # Evalúa la condición antes de continuar.
    if destino == 'ACTIVA':
        # Evalúa la condición antes de continuar.
        if not verificacion or verificacion.get('estatus') != 'ACTIVA':
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError('No se verificó una cuenta ACTIVA en SQL Server.')
    elif verificacion and verificacion.get('estatus') != ESTADO_OTAY[destino]:
        # Interrumpe la operación y comunica el error.
        raise SucursalAPIError('El nuevo estado remoto no coincide con el solicitado.')
    # Evalúa la condición antes de continuar.
    if verificacion and str(verificacion.get('numero_cuenta')) != str(cuenta['numero_cuenta']):
        # Interrumpe la operación y comunica el error.
        raise SucursalAPIError('Número remoto no coincide; revisar manualmente.')
