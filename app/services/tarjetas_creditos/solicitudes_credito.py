"""Cola local de autorizaciones de tarjeta (sin alterar el esquema MySQL).

Persistencia: archivo JSON privado en la Mac central. No equivale a un flujo
bancario productivo; realizar copia de seguridad del directorio data/.
"""
import json
import os
from pathlib import Path
from threading import Lock
from uuid import uuid4
from datetime import datetime, timezone

RUTA = Path(__file__).resolve().parents[3] / 'data' / 'solicitudes_credito.json'
CANDADO = Lock()


def _leer():
    if not RUTA.exists():
        return []
    contenido = json.loads(RUTA.read_text(encoding='utf-8'))
    if not isinstance(contenido, list):
        raise ValueError('Archivo de solicitudes de crédito incompatible')
    return contenido


def _guardar(registros):
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    temporal = RUTA.with_name(RUTA.name + '.tmp')
    descriptor = os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        # Administra el recurso mediante un contexto.
        with os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
            json.dump(registros, salida, ensure_ascii=False, indent=2)
            salida.flush()
            os.fsync(salida.fileno())
        os.replace(temporal, RUTA)
    finally:
        if temporal.exists():
            temporal.unlink()


def solicitar(cuenta, cliente, sucursal, solicitante):
    """Registra una solicitud pendiente por cuenta; evita duplicados."""
    # Administra el recurso mediante un contexto.
    with CANDADO:
        registros = _leer()
        for registro in registros:
            if registro['id_cliente_global'] == str(cliente) and int(registro['id_sucursal']) == int(sucursal) and registro['estado'] == 'PENDIENTE':
                return registro['id_solicitud']
        identificador = str(uuid4())
        registros.append(dict(id_solicitud=identificador, id_cuenta_global=str(cuenta),
                              id_cliente_global=str(cliente), id_sucursal=int(sucursal),
                              id_usuario_solicitante=str(solicitante), estado='PENDIENTE',
                              fecha_solicitud=datetime.now(timezone.utc).isoformat(),
                              limite_aprobado=None, id_tarjeta_global=None))
        _guardar(registros)
        return identificador


def pendientes():
    # Administra el recurso mediante un contexto.
    with CANDADO:
        return [dict(r) for r in _leer() if r['estado'] == 'PENDIENTE']


def obtener(identificador):
    # Administra el recurso mediante un contexto.
    with CANDADO:
        return next((dict(r) for r in _leer() if r['id_solicitud'] == identificador), None)


def resolver(identificador, estado, usuario, limite=None, tarjeta=None):
    if estado not in ('AUTORIZADA', 'RECHAZADA'):
        raise ValueError('Estado no permitido')
    # Administra el recurso mediante un contexto.
    with CANDADO:
        registros = _leer()
        resultado = None
        for r in registros:
            if r['id_solicitud'] == identificador and r['estado'] == 'PENDIENTE':
                r.update(estado=estado, autorizado_por=str(usuario),
                         fecha_resolucion=datetime.now(timezone.utc).isoformat(),
                         limite_aprobado=str(limite) if limite is not None else None,
                         id_tarjeta_global=str(tarjeta) if tarjeta else None)
                resultado = dict(r)
                # Finaliza el ciclo actual.
                break
        if not resultado:
            raise ValueError('La solicitud no está pendiente o ya fue resuelta')
        _guardar(registros)
        return resultado


def reservar_tarjeta(identificador):
    """Fija el UUID remoto antes de comunicar la solicitud (reintento idempotente)."""
    # Administra el recurso mediante un contexto.
    with CANDADO:
        registros = _leer()
        for r in registros:
            if r['id_solicitud'] == identificador and r['estado'] == 'PENDIENTE':
                if not r.get('id_tarjeta_global'):
                    r['id_tarjeta_global'] = str(uuid4())
                    _guardar(registros)
                return r['id_tarjeta_global']
        raise ValueError('La solicitud ya fue resuelta')
