"""Protocolo de espejo de lectura: instantáneas completas, no operaciones bancarias."""
import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 50000
FIELDS = {
    'cuentas': ('id_cuenta_global','saldo','estatus'),
    'movimientos': ('id_movimiento_global','id_cuenta_global','id_tipo_movimiento','monto','saldo_anterior','saldo_posterior','fecha'),
    'tarjetas': ('id_tarjeta_global','id_cuenta_global','tipo','ultimos_cuatro','estatus'),
    'creditos': ('id_credito_global','id_tarjeta_global','limite_credito','saldo_utilizado','estado'),
}

def encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)

def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()

def capture(cursor, source, queries):
    records = {}
    for name, fields in FIELDS.items():
        cursor.execute(queries[name])
        rows = cursor.fetchmany(MAX_ROWS + 1)
        if len(rows) > MAX_ROWS:
            raise ValueError('Capacidad de instantánea excedida')
        records[name] = [dict(zip(fields, [None if v is None else str(v) for v in row])) for row in rows]
        # Normalizar UUID y últimos cuatro; nunca exportar números completos.
        for row in records[name]:
            for key in fields:
                if key.endswith('_global') and row[key] is not None:
                    row[key] = str(UUID(row[key]))
            if name == 'tarjetas':
                value = row['ultimos_cuatro'] or ''
                row['ultimos_cuatro'] = value[-4:] if len(value) >= 4 and value[-4:].isdigit() else None
        records[name].sort(key=lambda r: r[fields[0]])
    body = {'version': 1, 'origen': source, 'capturado': datetime.now(timezone.utc).isoformat(), 'registros': records}
    snapshot = {**body, 'sha256': digest(body)}
    validate(snapshot, source)
    return snapshot

def validate(s, source):
    if not isinstance(s, dict) or set(s) != {'version','origen','capturado','registros','sha256'} or s['version'] != 1 or s['origen'] != source:
        raise ValueError('Formato u origen incorrecto')
    if len(encode(s).encode()) > MAX_BYTES:
        raise ValueError('Instantánea demasiado grande; no se truncó')
    dt = datetime.fromisoformat(s['capturado'])
    if dt.tzinfo is None:
        raise ValueError('Fecha sin zona horaria')
    if digest({k:v for k,v in s.items() if k!='sha256'}) != s['sha256']:
        raise ValueError('Huella incorrecta')
    records = s['registros']
    if not isinstance(records, dict) or set(records) != set(FIELDS):
        raise ValueError('Colecciones incompletas')
    for name, fields in FIELDS.items():
        rows = records[name]
        if not isinstance(rows, list) or len(rows) > MAX_ROWS:
            raise ValueError('Volumen inválido')
        ids = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(fields):
                raise ValueError('Campos inválidos')
            if any(v is not None and (not isinstance(v,str) or len(v)>256) for v in row.values()):
                raise ValueError('Valor inválido')
            for key in fields:
                if key.endswith('_global') and row[key] is not None and str(UUID(row[key])) != row[key]:
                    raise ValueError('UUID inválido')
            pk = row[fields[0]]
            if not pk or pk in ids:
                raise ValueError('ID ausente o repetido')
            ids.add(pk)
            if name == 'tarjetas' and row['ultimos_cuatro'] is not None and (len(row['ultimos_cuatro']) != 4 or not row['ultimos_cuatro'].isdigit()):
                raise ValueError('Tarjeta sin enmascarar')
    return {name:len(rows) for name,rows in records.items()}

OTAY_QUERIES = {
 'cuentas': 'SELECT id_cuenta_global,saldo,estatus FROM cuentas WHERE id_sucursal=2',
 'movimientos': 'SELECT m.id_movimiento_global,m.id_cuenta_global,m.id_tipo_movimiento,m.monto,m.saldo_anterior,m.saldo_posterior,m.fecha_hora FROM movimientos m JOIN cuentas c ON c.id_cuenta_global=m.id_cuenta_global WHERE c.id_sucursal=2',
 'tarjetas': 'SELECT id_tarjeta_global,id_cuenta_global,tipo,RIGHT(numero_enmascarado,4),estatus FROM tarjetas',
 'creditos': 'SELECT id_credito_global,id_tarjeta_global,limite_credito,saldo_utilizado,estado FROM creditos_tarjeta',
}
CENTRAL_QUERIES = {
 'cuentas': 'SELECT a.id_cuenta_global,a.saldo,d.estatus FROM central_cuentas a JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1',
 'movimientos': 'SELECT m.id_movimiento_global,m.id_cuenta_global,m.id_tipo_movimiento,m.monto,m.saldo_anterior,m.saldo_posterior,m.fecha_movimiento FROM central_movimientos m JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1',
 'tarjetas': 'SELECT t.id_tarjeta_global,t.id_cuenta_global,t.tipo,t.ultimos_cuatro,t.estatus FROM central_tarjetas t JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1',
 'creditos': 'SELECT c.id_credito_global,c.id_tarjeta_global,c.limite_credito,c.saldo_utilizado,c.estatus FROM central_creditos c JOIN central_tarjetas t USING(id_tarjeta_global) JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1',
}
