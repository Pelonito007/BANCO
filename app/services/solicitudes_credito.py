"""Cola local de autorizaciones de tarjeta (sin alterar el esquema MySQL).

Persistencia: archivo JSON privado en la Mac central. No equivale a un flujo
bancario productivo; realizar copia de seguridad del directorio data/.
"""
# Importa las dependencias necesarias para este módulo.
import json
# Importa las dependencias necesarias para este módulo.
import os
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Importa las dependencias necesarias para este módulo.
from threading import Lock
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4
# Importa las dependencias necesarias para este módulo.
from datetime import datetime, timezone

# Actualiza RUTA.
RUTA = Path(__file__).resolve().parents[2] / 'data' / 'solicitudes_credito.json'
# Actualiza CANDADO.
CANDADO = Lock()


# Define la función  leer.
def _leer():
    # Evalúa la condición antes de continuar.
    if not RUTA.exists():
        # Devuelve el resultado al código que llamó la función.
        return []
    # Actualiza contenido.
    contenido = json.loads(RUTA.read_text(encoding='utf-8'))
    # Evalúa la condición antes de continuar.
    if not isinstance(contenido, list):
        # Interrumpe la operación y comunica el error.
        raise ValueError('Archivo de solicitudes de crédito incompatible')
    # Devuelve el resultado al código que llamó la función.
    return contenido


# Define la función  guardar.
def _guardar(registros):
    # Ejecuta RUTA.parent.mkdir.
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    # Actualiza temporal.
    temporal = RUTA.with_name(RUTA.name + '.tmp')
    # Actualiza descriptor.
    descriptor = os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with os.fdopen(descriptor, 'w', encoding='utf-8') as salida:
            # Ejecuta json.dump.
            json.dump(registros, salida, ensure_ascii=False, indent=2)
            # Ejecuta salida.flush.
            salida.flush()
            # Ejecuta os.fsync.
            os.fsync(salida.fileno())
        # Ejecuta os.replace.
        os.replace(temporal, RUTA)
    finally:
        # Evalúa la condición antes de continuar.
        if temporal.exists():
            # Ejecuta temporal.unlink.
            temporal.unlink()


# Define la función solicitar.
def solicitar(cuenta, cliente, sucursal, solicitante):
    """Registra una solicitud pendiente por cuenta; evita duplicados."""
    # Administra el recurso mediante un contexto.
    with CANDADO:
        # Actualiza registros.
        registros = _leer()
        # Recorre los elementos de la colección.
        for registro in registros:
            # Evalúa la condición antes de continuar.
            if registro['id_cliente_global'] == str(cliente) and int(registro['id_sucursal']) == int(sucursal) and registro['estado'] == 'PENDIENTE':
                # Devuelve el resultado al código que llamó la función.
                return registro['id_solicitud']
        # Actualiza identificador.
        identificador = str(uuid4())
        # Ejecuta registros.append.
        registros.append(dict(id_solicitud=identificador, id_cuenta_global=str(cuenta),
                              id_cliente_global=str(cliente), id_sucursal=int(sucursal),
                              id_usuario_solicitante=str(solicitante), estado='PENDIENTE',
                              fecha_solicitud=datetime.now(timezone.utc).isoformat(),
                              limite_aprobado=None, id_tarjeta_global=None))
        # Ejecuta _guardar.
        _guardar(registros)
        # Devuelve el resultado al código que llamó la función.
        return identificador


# Define la función pendientes.
def pendientes():
    # Administra el recurso mediante un contexto.
    with CANDADO:
        # Devuelve el resultado al código que llamó la función.
        return [dict(r) for r in _leer() if r['estado'] == 'PENDIENTE']


# Define la función obtener.
def obtener(identificador):
    # Administra el recurso mediante un contexto.
    with CANDADO:
        # Devuelve el resultado al código que llamó la función.
        return next((dict(r) for r in _leer() if r['id_solicitud'] == identificador), None)


# Define la función resolver.
def resolver(identificador, estado, usuario, limite=None, tarjeta=None):
    # Evalúa la condición antes de continuar.
    if estado not in ('AUTORIZADA', 'RECHAZADA'):
        # Interrumpe la operación y comunica el error.
        raise ValueError('Estado no permitido')
    # Administra el recurso mediante un contexto.
    with CANDADO:
        # Actualiza registros.
        registros = _leer()
        # Actualiza resultado.
        resultado = None
        # Recorre los elementos de la colección.
        for r in registros:
            # Evalúa la condición antes de continuar.
            if r['id_solicitud'] == identificador and r['estado'] == 'PENDIENTE':
                # Ejecuta r.update.
                r.update(estado=estado, autorizado_por=str(usuario),
                         fecha_resolucion=datetime.now(timezone.utc).isoformat(),
                         limite_aprobado=str(limite) if limite is not None else None,
                         id_tarjeta_global=str(tarjeta) if tarjeta else None)
                # Actualiza resultado.
                resultado = dict(r)
                # Finaliza el ciclo actual.
                break
        # Evalúa la condición antes de continuar.
        if not resultado:
            # Interrumpe la operación y comunica el error.
            raise ValueError('La solicitud no está pendiente o ya fue resuelta')
        # Ejecuta _guardar.
        _guardar(registros)
        # Devuelve el resultado al código que llamó la función.
        return resultado


# Define la función reservar tarjeta.
def reservar_tarjeta(identificador):
    """Fija el UUID remoto antes de comunicar la solicitud (reintento idempotente)."""
    # Administra el recurso mediante un contexto.
    with CANDADO:
        # Actualiza registros.
        registros = _leer()
        # Recorre los elementos de la colección.
        for r in registros:
            # Evalúa la condición antes de continuar.
            if r['id_solicitud'] == identificador and r['estado'] == 'PENDIENTE':
                # Evalúa la condición antes de continuar.
                if not r.get('id_tarjeta_global'):
                    # Actualiza r['id_tarjeta_global'].
                    r['id_tarjeta_global'] = str(uuid4())
                    # Ejecuta _guardar.
                    _guardar(registros)
                # Devuelve el resultado al código que llamó la función.
                return r['id_tarjeta_global']
        # Interrumpe la operación y comunica el error.
        raise ValueError('La solicitud ya fue resuelta')
