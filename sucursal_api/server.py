"""API REST de la sucursal Otay (SQL Server Express).

Se instala en la PC correspondiente con su base local. Solo datos ficticios
para curso. No implementar depósitos interbancarios de fondos reales.
"""
import os
from decimal import Decimal, InvalidOperation
from functools import wraps
from uuid import uuid4
from contextlib import contextmanager
from flask import Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()
app=Flask(__name__)
app.config['JSON_AS_ASCII']=False
MOTOR='sqlserver'
SUCURSAL=int(os.getenv('SUCURSAL_ID','2'))
API_TOKEN=os.getenv('SUCURSAL_API_TOKEN','')


def autorizado(funcion):
    @wraps(funcion)
    def protegida(*args,**kwargs):
        import hmac
        recibido=request.headers.get('X-BMT-API-Key','')
        if not API_TOKEN or not hmac.compare_digest(API_TOKEN,recibido):
            return jsonify(error='No autorizado'),401
        return funcion(*args,**kwargs)
    return protegida


@contextmanager
def conexion():
    # Otay usa exclusivamente SQL Server Express mediante ODBC.
    import pyodbc
    db=pyodbc.connect(os.environ['SUCURSAL_ODBC_CONNECTION_STRING'],timeout=5,autocommit=False)
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@app.get('/api/sucursal/salud')
@autorizado
def salud():
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor();cur.execute('SELECT 1');cur.fetchone();cur.close()
        return {'estado':'ok','id_sucursal':SUCURSAL,'motor':MOTOR}
    except Exception:
        app.logger.exception('No se pudo conectar con base de datos local')
        return {'estado':'error','mensaje':'No se pudo consultar la sucursal'},503


@app.get('/api/sucursal/cuentas/<id_cuenta>')
@autorizado
def cuenta(id_cuenta):
    from uuid import UUID
    try: UUID(id_cuenta)
    except ValueError: return {'error':'Identificador inválido'},400
    # Administra el recurso mediante un contexto.
    with conexion() as db:
        cur=db.cursor()
        cur.execute('SELECT id_cuenta_global,numero_cuenta,saldo,estatus FROM cuentas WHERE id_cuenta_global=? AND id_sucursal=?',(id_cuenta,SUCURSAL))
        row=cur.fetchone();cur.close()
    if not row: return {'error':'Cuenta no encontrada'},404
    return {'id_cuenta_global':str(row[0]),'numero_cuenta':row[1], 'saldo':str(row[2]),'estatus':row[3]}


@app.post('/api/sucursal/operaciones')
@autorizado
def operacion():
    """Depósito/retiro local atómico (no transferencia distribuida)."""
    from uuid import UUID
    if not request.is_json: return {'error':'Se requiere JSON'},415
    data=request.get_json(silent=True) or {}
    tipo=data.get('tipo')
    if tipo not in ('DEPOSITO','RETIRO','TRANSFERENCIA_ENTRADA','TRANSFERENCIA_SALIDA'):
        return {'error':'Tipo permitido: DEPOSITO o RETIRO'},400
    try:
        cuenta_id=str(UUID(data['id_cuenta_global']))
        referencia=str(UUID(data['referencia_operacion']))  # Idempotencia
        monto=Decimal(str(data['monto']))
    except (KeyError,ValueError,TypeError,InvalidOperation):
        return {'error':'Identificador, referencia o monto inválido'},400
    if not monto.is_finite() or monto<=0 or monto.as_tuple().exponent < -2 or monto>Decimal('9999999999999.99'):
        return {'error':'Monto fuera de rango'},400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor()
            if MOTOR=='sqlserver':
                cur.execute("IF @@TRANCOUNT=0 BEGIN TRANSACTION; DECLARE @r int; EXEC @r=sp_getapplock @Resource='BMT_OPERACIONES',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=5000; SELECT @r")
                if cur.fetchone()[0]<0:raise ValueError('Operaciones ocupadas')
            # La referencia es única por operación: ver migración de índice en docs.
            cur.execute('SELECT id_movimiento_global,id_cuenta_global,monto FROM movimientos WHERE referencia_operacion=?',(referencia,))
            previo=cur.fetchone()
            if previo:
                if str(previo[1]).lower()!=cuenta_id.lower() or Decimal(str(previo[2]))!=monto:return {'error':'Referencia incompatible'},409
                return {'estado':'YA_APLICADA','id_movimiento':str(previo[0])},200
            cur.execute('SELECT saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?',(cuenta_id,SUCURSAL))
            row=cur.fetchone()
            if not row: return {'error':'Cuenta no encontrada'},404
            saldo,estado=Decimal(str(row[0])),row[1]
            if estado!='ACTIVA': return {'error':'Cuenta no activa'},409
            if tipo in ('RETIRO','TRANSFERENCIA_SALIDA') and saldo<monto: return {'error':'Fondos insuficientes'},409
            nuevo=saldo+monto if tipo in ('DEPOSITO','TRANSFERENCIA_ENTRADA') else saldo-monto
            cur.execute('UPDATE cuentas SET saldo=? WHERE id_cuenta_global=?',(nuevo,cuenta_id))
            id_movimiento=str(uuid4())
            cur.execute('SELECT id_tipo_movimiento FROM replica_tipos_movimiento WHERE nombre=?',(tipo,))
            tipo_row=cur.fetchone()
            if not tipo_row: raise ValueError('Catálogo de movimientos no sincronizado: '+tipo)
            cur.execute('INSERT INTO movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,monto,saldo_anterior,saldo_posterior,referencia_operacion) VALUES (?,?,?,?,?,?,?)',
                        (id_movimiento,cuenta_id,tipo_row[0],monto,saldo,nuevo,referencia))
            db.commit();cur.close()
        return {'estado':'APLICADA','id_movimiento':id_movimiento,'saldo_posterior':str(nuevo)},201
    except ValueError as exc:
        return {'error':str(exc)},409
    except Exception:
        app.logger.exception('Error de operación local')
        return {'error':'La operación no se pudo confirmar. Consulte su estado antes de reintentar.'},503



@app.post('/api/sucursal/cuentas')
@autorizado
def abrir_cuenta():
    """Apertura idempotente en sucursal; saldo inicial siempre cero."""
    from uuid import UUID
    data=request.get_json(silent=True) or {}
    try:
        uid=str(UUID(str(data['id_cuenta_global'])))
        cliente=str(UUID(str(data['id_cliente_global'])))
        numero=str(data['numero_cuenta']).strip()
        tipo=int(data['id_tipo_cuenta'])
        if not numero.isdigit() or not (8<=len(numero)<=20) or tipo<1:raise ValueError()
    except (KeyError,ValueError,TypeError):
        return {'error':'Datos de apertura inválidos'},400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor()
            cur.execute('SELECT numero_cuenta,id_cliente_global,estatus FROM cuentas WHERE id_cuenta_global=?',(uid,))
            actual=cur.fetchone()
            if actual:
                if str(actual[0])!=numero or str(actual[1]).lower()!=cliente.lower():
                    return {'error':'Identificador ya registrado para otra cuenta'},409
                if actual[2]!='ACTIVA':return {'error':'La cuenta existente no está activa'},409
                return {'estado':'YA_EXISTE','id_cuenta_global':uid},200
            cur.execute('''INSERT INTO cuentas (id_cuenta_global,numero_cuenta,id_cliente_global,id_tipo_cuenta,id_sucursal,saldo,fecha_apertura,estatus)
                VALUES (?,?,?,?,?,0,CAST(GETDATE() AS DATE),'ACTIVA')''',(uid,numero,cliente,tipo,SUCURSAL))
            db.commit();cur.close()
        return {'estado':'CREADA','id_cuenta_global':uid},201
    except Exception:
        app.logger.exception('Error creando cuenta en sucursal')
        return {'error':'No se pudo confirmar apertura; comprueba si existe antes de reintentar'},503


@app.patch('/api/sucursal/cuentas/<id_cuenta>/estado')
@autorizado
def modificar_estado_cuenta(id_cuenta):
    """Cambio de estado atómico en el libro mayor de Otay.

    PENDIENTE se guarda BLOQUEADA: el CHECK de SQL Server ya instalado
    no incluye PENDIENTE. No requiere migración ni modifica el esquema.
    """
    from uuid import UUID
    try:
        uid = str(UUID(id_cuenta))
    except ValueError:
        return {'error': 'Identificador inválido'}, 400
    datos = request.get_json(silent=True) if request.is_json else None
    if not isinstance(datos, dict):
        return {'error': 'Se requiere JSON'}, 415
    destino = datos.get('estatus')
    if destino not in ('ACTIVA', 'PENDIENTE', 'CANCELADA'):
        return {'error': 'Estado no permitido'}, 400
    estado_sql = 'BLOQUEADA' if destino == 'PENDIENTE' else destino
    numero = str(datos.get('numero_cuenta', '')).strip()
    if not numero:
        return {'error': 'Número de cuenta obligatorio para verificación'}, 400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur = db.cursor()
            cur.execute('SELECT numero_cuenta,saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?', (uid, SUCURSAL))
            cuenta = cur.fetchone()
            if cuenta is None:
                return {'error': 'Cuenta inexistente'}, 404
            if str(cuenta[0]) != numero:
                return {'error': 'Número de cuenta diferente al solicitado'}, 409
            if destino == 'CANCELADA' and Decimal(str(cuenta[1])) != 0:
                return {'error': 'Saldo no es cero; no se puede cancelar'}, 409
            if destino == 'CANCELADA':
                cur.execute('''SELECT TOP 1 1 FROM creditos_tarjeta cr JOIN tarjetas t
                       ON t.id_tarjeta_global=cr.id_tarjeta_global
                       WHERE t.id_cuenta_global=? AND cr.saldo_utilizado>0''', (uid,))
                if cur.fetchone():
                    return {'error': 'Crédito pendiente de pagar'}, 409
            if cuenta[2] != estado_sql:
                cur.execute('UPDATE cuentas SET estatus=? WHERE id_cuenta_global=? AND id_sucursal=?', (estado_sql, uid, SUCURSAL))
            db.commit()
            cur.close()
        return {'estado': 'ACTUALIZADA', 'id_cuenta_global': uid,
                'numero_cuenta': numero, 'estatus': estado_sql,
                'id_sucursal': SUCURSAL}
    except Exception:
        app.logger.exception('Error modificando estado de cuenta')
        return {'error': 'No se pudo confirmar el estado en Otay'}, 503


@app.get('/api/sucursal/snapshot')
@autorizado
def snapshot():
    """Exportación de datos NO secretos para réplica central autorizada."""
    try:
        salida={}
        consultas={
          'cuentas':'SELECT id_cuenta_global,id_sucursal,saldo,estatus FROM cuentas WHERE id_sucursal=',
          'movimientos':'''SELECT m.id_movimiento_global,m.id_cuenta_global,m.id_tipo_movimiento,m.monto,
             m.saldo_anterior,m.saldo_posterior,m.fecha_hora,m.referencia_operacion
             FROM movimientos m JOIN cuentas c ON c.id_cuenta_global=m.id_cuenta_global WHERE c.id_sucursal=''',
          'tarjetas':'''SELECT t.id_tarjeta_global,t.id_cuenta_global,t.id_cliente_global,t.tipo,t.numero_enmascarado,t.fecha_vencimiento,t.estatus
             FROM tarjetas t JOIN cuentas c ON c.id_cuenta_global=t.id_cuenta_global WHERE c.id_sucursal=''',
          'creditos':'''SELECT k.id_credito_global,k.id_tarjeta_global,k.limite_credito,k.saldo_utilizado,k.fecha_corte,k.estado
             FROM creditos_tarjeta k JOIN tarjetas t ON t.id_tarjeta_global=k.id_tarjeta_global
             JOIN cuentas c ON c.id_cuenta_global=t.id_cuenta_global WHERE c.id_sucursal='''
        }
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor()
            for clave,base in consultas.items():
                # SUCURSAL proviene de la configuración del servidor, nunca del usuario.
                consulta=(base+'?').replace('SELECT ', 'SELECT TOP 1000 ',1)
                cur.execute(consulta,(SUCURSAL,))
                nombres=[col[0] for col in cur.description]
                salida[clave]=[{n:str(v) if v is not None else None for n,v in zip(nombres,registro)} for registro in cur.fetchall()]
            cur.close()
        return {'id_sucursal':SUCURSAL,'registros':salida}
    except Exception:
        app.logger.exception('Snapshot de sucursal falló')
        return {'error':'No se pudo construir snapshot'},503


@app.post('/api/sucursal/cuentas/<id_cuenta>/debito-automatico')
@autorizado
def debito_automatico(id_cuenta):
    """Garantiza como máximo un débito vigente por cliente, idempotente."""
    from uuid import UUID
    import secrets
    try:
        uid = str(UUID(id_cuenta))
    except ValueError:
        return {'error': 'Cuenta inválida'}, 400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur = db.cursor()
            cur.execute('SELECT id_cliente_global,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?', (uid, SUCURSAL))
            cuenta = cur.fetchone()
            if not cuenta or cuenta[1] != 'ACTIVA':
                return {'error': 'Cuenta no activa'}, 409
            cur.execute("SELECT id_tarjeta_global FROM tarjetas WITH (UPDLOCK,HOLDLOCK) WHERE id_cliente_global=? AND tipo='DEBITO' AND estatus<>'CANCELADA'", (str(cuenta[0]),))
            existente = cur.fetchone()
            if existente:
                return {'estado': 'YA_EXISTE', 'id_tarjeta_global': str(existente[0]),
                        'id_sucursal': SUCURSAL}, 200
            tarjeta = str(uuid4())
            enmascarado = '**** **** **** ' + str(secrets.randbelow(10000)).zfill(4)
            cur.execute("INSERT INTO tarjetas (id_tarjeta_global,id_cuenta_global,id_cliente_global,tipo,numero_enmascarado,estatus) VALUES (?,?,?,'DEBITO',?,'ACTIVA')", (tarjeta, uid, str(cuenta[0]), enmascarado))
            db.commit()
            cur.close()
        return {'estado': 'EMITIDA', 'id_tarjeta_global': tarjeta, 'id_sucursal': SUCURSAL}, 201
    except Exception:
        app.logger.exception('Error generando tarjeta de débito automáticamente')
        return {'error': 'No se pudo confirmar la tarjeta automática'}, 503


@app.post('/api/sucursal/tarjetas')
@autorizado
def emitir_tarjeta():
    """Emite SOLO tarjeta ficticia: sin PAN completo, PIN ni CVV."""
    from uuid import UUID
    data=request.get_json(silent=True) or {}
    try:
        tarjeta_id=str(UUID(str(data['id_tarjeta_global'])))
        cuenta_id=str(UUID(str(data['id_cuenta_global'])))
        tipo=data['tipo']
        cuatro=str(data['ultimos_cuatro']).strip()
        if tipo not in ('DEBITO','CREDITO') or len(cuatro)!=4 or not cuatro.isdigit():raise ValueError()
        limite=Decimal(str(data.get('limite_credito','0')))
        if tipo=='CREDITO' and (not limite.is_finite() or limite<=0 or limite>Decimal('9999999.99') or limite.as_tuple().exponent < -2):raise ValueError()
    except (KeyError,ValueError,TypeError,InvalidOperation):
        return {'error':'Datos de tarjeta inválidos'},400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor()
            cur.execute('SELECT id_cliente_global,estatus FROM cuentas WHERE id_cuenta_global=? AND id_sucursal=?',(cuenta_id,SUCURSAL))
            cuenta=cur.fetchone()
            if not cuenta or cuenta[1]!='ACTIVA':return {'error':'La cuenta no está activa en esta sucursal'},409
            cur.execute('SELECT id_cuenta_global,tipo FROM tarjetas WHERE id_tarjeta_global=?',(tarjeta_id,))
            anterior=cur.fetchone()
            if anterior:
                if str(anterior[0]).lower()!=cuenta_id.lower() or anterior[1]!=tipo:
                    return {'error':'El identificador de tarjeta pertenece a otra cuenta'},409
                return {'estado':'YA_EXISTE','id_tarjeta_global':tarjeta_id},200
            cur.execute('SELECT id_tarjeta_global FROM tarjetas WITH (UPDLOCK,HOLDLOCK) WHERE id_cliente_global=? AND tipo=? AND estatus<>?',(str(cuenta[0]),tipo,'CANCELADA'))
            if cur.fetchone():return {'error':'El cliente ya tiene una tarjeta de este tipo'},409
            cur.execute('''INSERT INTO tarjetas (id_tarjeta_global,id_cuenta_global,id_cliente_global,tipo,numero_enmascarado,estatus)
                        VALUES (?,?,?,?,?,'ACTIVA')''',(tarjeta_id,cuenta_id,str(cuenta[0]),tipo,'**** **** **** '+cuatro))
            if tipo=='CREDITO':
                credito_id=str(UUID(str(data['id_credito_global'])))
                cur.execute('''INSERT INTO creditos_tarjeta (id_credito_global,id_tarjeta_global,limite_credito,saldo_utilizado,estado)
                        VALUES (?,?,?,0,'ACTIVO')''',(credito_id,tarjeta_id,limite))
            db.commit();cur.close()
        return {'estado':'EMITIDA','id_tarjeta_global':tarjeta_id},201
    except (KeyError,ValueError,TypeError):
        return {'error':'Identificador de crédito inválido'},400
    except Exception:
        app.logger.exception('Error de emisión de tarjeta')
        return {'error':'No se pudo confirmar emisión. Verifica estado antes de reintentar.'},503


@app.post('/api/sucursal/tarjetas/pago')
@autorizado
def pagar_tarjeta():
    """Pago ficticio de crédito: débito local y reducción de adeudo atómicos."""
    from uuid import UUID
    data=request.get_json(silent=True) or {}
    try:
        pago_id=str(UUID(str(data['id_pago_global'])))
        origen=str(UUID(str(data['id_cuenta_origen_global'])))
        credito=str(UUID(str(data['id_credito_global'])))
        monto=Decimal(str(data['monto']))
        if not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:raise ValueError()
    except (KeyError,ValueError,TypeError,InvalidOperation):
        return {'error':'Datos de pago inválidos'},400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor()
            cur.execute('SELECT estado FROM pagos_tarjeta_credito WHERE id_pago_global=?',(pago_id,))
            anterior=cur.fetchone()
            if anterior:return {'estado':'YA_APLICADO' if anterior[0]=='APLICADO' else anterior[0],'id_pago_global':pago_id},200
            cur.execute('SELECT saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?',(origen,SUCURSAL))
            cuenta=cur.fetchone()
            if not cuenta or cuenta[1]!='ACTIVA':return {'error':'Cuenta no activa'},409
            saldo=Decimal(str(cuenta[0]))
            if saldo<monto:return {'error':'Saldo insuficiente'},409
            cur.execute('''SELECT c.saldo_utilizado,c.estado FROM creditos_tarjeta c WITH (UPDLOCK,ROWLOCK)
                         JOIN tarjetas t ON t.id_tarjeta_global=c.id_tarjeta_global
                         JOIN cuentas a ON a.id_cuenta_global=t.id_cuenta_global
                         WHERE c.id_credito_global=? AND a.id_sucursal=?''',(credito,SUCURSAL))
            cuenta_credito=cur.fetchone()
            if not cuenta_credito or cuenta_credito[1]!='ACTIVO':return {'error':'Crédito no activo'},409
            utilizado=Decimal(str(cuenta_credito[0]))
            if monto>utilizado:return {'error':'Pago mayor al adeudo'},409
            cur.execute('UPDATE cuentas SET saldo=? WHERE id_cuenta_global=?',(saldo-monto,origen))
            cur.execute('UPDATE creditos_tarjeta SET saldo_utilizado=? WHERE id_credito_global=?',(utilizado-monto,credito))
            cur.execute('''INSERT INTO pagos_tarjeta_credito (id_pago_global,id_credito_global,id_cuenta_origen_global,monto,estado)
                        VALUES (?,?,?,?,'APLICADO')''',(pago_id,credito,origen,monto))
            cur.execute('SELECT id_tipo_movimiento FROM replica_tipos_movimiento WHERE nombre=?',('PAGO_TARJETA_CREDITO',))
            tipo=cur.fetchone()
            if not tipo:raise ValueError('Falta catálogo PAGO_TARJETA_CREDITO')
            cur.execute('''INSERT INTO movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,monto,saldo_anterior,saldo_posterior,referencia_operacion)
                        VALUES (?,?,?,?,?,?,?)''',(str(uuid4()),origen,tipo[0],monto,saldo,saldo-monto,pago_id))
            db.commit();cur.close()
        return {'estado':'APLICADO','id_pago_global':pago_id},201
    except ValueError as exc:
        return {'error':str(exc)},409
    except Exception:
        app.logger.exception('Fallo pago crédito en sucursal')
        return {'error':'Pago no confirmado. Verifica el resultado antes de reintentar.'},503

@app.post('/api/sucursal/transferencias')
@autorizado
def transferencia_local():
    from uuid import UUID,uuid5
    try:
        d=request.get_json(); a,b=str(UUID(d['origen'])),str(UUID(d['destino'])); ref=UUID(d['referencia']); monto=Decimal(str(d['monto']))
        if a==b or not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:raise ValueError()
    except (ValueError,TypeError,KeyError,InvalidOperation):return {'error':'Datos inválidos'},400
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            cur=db.cursor()
            if MOTOR!='sqlserver':raise ValueError('Solo SQL Server Otay')
            cur.execute("IF @@TRANCOUNT=0 BEGIN TRANSACTION; DECLARE @r int; EXEC @r=sp_getapplock @Resource='BMT_OPERACIONES',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=5000; SELECT @r")
            if cur.fetchone()[0]<0:raise ValueError('Operaciones ocupadas')
            refs=[str(uuid5(ref,t)) for t in ('TRANSFERENCIA_SALIDA','TRANSFERENCIA_ENTRADA')]
            cur.execute('SELECT COUNT(*) FROM movimientos WHERE referencia_operacion IN (?,?)',tuple(refs)); n=cur.fetchone()[0]
            if n==2:return {'estado':'YA_APLICADA'}
            if n:raise ValueError('Referencia inconsistente')
            saldos={}
            for cuenta in sorted((a,b)):
                cur.execute('SELECT saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?',(cuenta,SUCURSAL));r=cur.fetchone()
                if not r or r[1]!='ACTIVA':raise ValueError('Cuenta no activa')
                saldos[cuenta]=Decimal(str(r[0]))
            if saldos[a]<monto or saldos[b]+monto>Decimal('9999999999999.99'):raise ValueError('Saldo insuficiente o fuera de rango')
            for cuenta,tipo,delta,referencia in ((a,'TRANSFERENCIA_SALIDA',-monto,refs[0]),(b,'TRANSFERENCIA_ENTRADA',monto,refs[1])):
                cur.execute('SELECT id_tipo_movimiento FROM replica_tipos_movimiento WHERE nombre=?',(tipo,));t=cur.fetchone()
                if not t:raise ValueError('Catálogo incompleto')
                antes=saldos[cuenta];despues=antes+delta
                cur.execute('UPDATE cuentas SET saldo=? WHERE id_cuenta_global=?',(despues,cuenta))
                cur.execute('INSERT INTO movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,monto,saldo_anterior,saldo_posterior,referencia_operacion) VALUES (?,?,?,?,?,?,?)',(str(uuid4()),cuenta,t[0],monto,antes,despues,referencia))
            db.commit();return {'estado':'APLICADA'}
    except Exception:
        app.logger.exception('Transferencia Otay no confirmada');return {'error':'Verificar referencia antes de repetir'},409

# Registro de rutas de espejo (token independiente).
try:
    from .replicacion.espejo_routes import instalar
except ImportError:
    from replicacion.espejo_routes import instalar
instalar(app, conexion)

if __name__=='__main__':
    if not API_TOKEN or len(API_TOKEN)<32:
        raise SystemExit('Configura SUCURSAL_API_TOKEN con al menos 32 caracteres')
    app.run(host=os.getenv('SUCURSAL_BIND_HOST','127.0.0.1'),port=int(os.getenv('SUCURSAL_API_PORT','5101')),debug=False)
