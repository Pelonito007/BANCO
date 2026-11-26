"""API REST de la sucursal Otay (SQL Server Express).

Se instala en la PC correspondiente con su base local. Solo datos ficticios
para curso. No implementar depósitos interbancarios de fondos reales.
"""
# Importa las dependencias necesarias para este módulo.
import os
# Importa las dependencias necesarias para este módulo.
from decimal import Decimal, InvalidOperation
# Importa las dependencias necesarias para este módulo.
from functools import wraps
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4
# Importa las dependencias necesarias para este módulo.
from contextlib import contextmanager
# Importa las dependencias necesarias para este módulo.
from flask import Flask, request, jsonify
# Importa las dependencias necesarias para este módulo.
from dotenv import load_dotenv

# Ejecuta load_dotenv.
load_dotenv()
# Actualiza app.
app=Flask(__name__)
# Actualiza app.config['JSON_AS_ASCII'].
app.config['JSON_AS_ASCII']=False
# Actualiza MOTOR.
MOTOR='sqlserver'
# Actualiza SUCURSAL.
SUCURSAL=int(os.getenv('SUCURSAL_ID','2'))
# Actualiza API_TOKEN.
API_TOKEN=os.getenv('SUCURSAL_API_TOKEN','')


# Define la función autorizado.
def autorizado(funcion):
    # Define la función protegida.
    @wraps(funcion)
    def protegida(*args,**kwargs):
        # Importa las dependencias necesarias para este módulo.
        import hmac
        # Actualiza recibido.
        recibido=request.headers.get('X-BMT-API-Key','')
        # Evalúa la condición antes de continuar.
        if not API_TOKEN or not hmac.compare_digest(API_TOKEN,recibido):
            # Devuelve el resultado al código que llamó la función.
            return jsonify(error='No autorizado'),401
        # Devuelve el resultado al código que llamó la función.
        return funcion(*args,**kwargs)
    # Devuelve el resultado al código que llamó la función.
    return protegida


# Define la función conexion.
@contextmanager
def conexion():
    # Otay usa exclusivamente SQL Server Express mediante ODBC.
    import pyodbc
    db=pyodbc.connect(os.environ['SUCURSAL_ODBC_CONNECTION_STRING'],timeout=5,autocommit=False)
    # Ejecuta el bloque con manejo de excepciones.
    try:
        yield db
    except Exception:
        # Ejecuta db.rollback.
        db.rollback()
        # Interrumpe la operación y comunica el error.
        raise
    finally:
        # Ejecuta db.close.
        db.close()


# Define la función salud.
@app.get('/api/sucursal/salud')
@autorizado
def salud():
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur=db.cursor();cur.execute('SELECT 1');cur.fetchone();cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado':'ok','id_sucursal':SUCURSAL,'motor':MOTOR}
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('No se pudo conectar con base de datos local')
        # Devuelve el resultado al código que llamó la función.
        return {'estado':'error','mensaje':'No se pudo consultar la sucursal'},503


# Define la función cuenta.
@app.get('/api/sucursal/cuentas/<id_cuenta>')
@autorizado
def cuenta(id_cuenta):
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Ejecuta el bloque con manejo de excepciones.
    try: UUID(id_cuenta)
    except ValueError: return {'error':'Identificador inválido'},400
    # Administra el recurso mediante un contexto.
    with conexion() as db:
        # Actualiza cur.
        cur=db.cursor()
        # Ejecuta cur.execute.
        cur.execute('SELECT id_cuenta_global,numero_cuenta,saldo,estatus FROM cuentas WHERE id_cuenta_global=? AND id_sucursal=?',(id_cuenta,SUCURSAL))
        # Actualiza row.
        row=cur.fetchone();cur.close()
    # Evalúa la condición antes de continuar.
    if not row: return {'error':'Cuenta no encontrada'},404
    # Devuelve el resultado al código que llamó la función.
    return {'id_cuenta_global':str(row[0]),'numero_cuenta':row[1], 'saldo':str(row[2]),'estatus':row[3]}


# Define la función operacion.
@app.post('/api/sucursal/operaciones')
@autorizado
def operacion():
    """Depósito/retiro local atómico (no transferencia distribuida)."""
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Evalúa la condición antes de continuar.
    if not request.is_json: return {'error':'Se requiere JSON'},415
    # Actualiza data.
    data=request.get_json(silent=True) or {}
    # Actualiza tipo.
    tipo=data.get('tipo')
    # Evalúa la condición antes de continuar.
    if tipo not in ('DEPOSITO','RETIRO','TRANSFERENCIA_ENTRADA','TRANSFERENCIA_SALIDA'):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Tipo permitido: DEPOSITO o RETIRO'},400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza cuenta_id.
        cuenta_id=str(UUID(data['id_cuenta_global']))
        # Actualiza referencia.
        referencia=str(UUID(data['referencia_operacion']))  # Idempotencia
        # Actualiza monto.
        monto=Decimal(str(data['monto']))
    except (KeyError,ValueError,TypeError,InvalidOperation):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Identificador, referencia o monto inválido'},400
    # Evalúa la condición antes de continuar.
    if not monto.is_finite() or monto<=0 or monto.as_tuple().exponent < -2 or monto>Decimal('9999999999999.99'):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Monto fuera de rango'},400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur=db.cursor()
            # Evalúa la condición antes de continuar.
            if MOTOR=='sqlserver':
                # Ejecuta cur.execute.
                cur.execute("IF @@TRANCOUNT=0 BEGIN TRANSACTION; DECLARE @r int; EXEC @r=sp_getapplock @Resource='BMT_OPERACIONES',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=5000; SELECT @r")
                # Evalúa la condición antes de continuar.
                if cur.fetchone()[0]<0:raise ValueError('Operaciones ocupadas')
            # La referencia es única por operación: ver migración de índice en docs.
            cur.execute('SELECT id_movimiento_global,id_cuenta_global,monto FROM movimientos WHERE referencia_operacion=?',(referencia,))
            # Actualiza previo.
            previo=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if previo:
                # Evalúa la condición antes de continuar.
                if str(previo[1]).lower()!=cuenta_id.lower() or Decimal(str(previo[2]))!=monto:return {'error':'Referencia incompatible'},409
                # Devuelve el resultado al código que llamó la función.
                return {'estado':'YA_APLICADA','id_movimiento':str(previo[0])},200
            # Ejecuta cur.execute.
            cur.execute('SELECT saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?',(cuenta_id,SUCURSAL))
            # Actualiza row.
            row=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not row: return {'error':'Cuenta no encontrada'},404
            # Actualiza (saldo, estado).
            saldo,estado=Decimal(str(row[0])),row[1]
            # Evalúa la condición antes de continuar.
            if estado!='ACTIVA': return {'error':'Cuenta no activa'},409
            # Evalúa la condición antes de continuar.
            if tipo in ('RETIRO','TRANSFERENCIA_SALIDA') and saldo<monto: return {'error':'Fondos insuficientes'},409
            # Actualiza nuevo.
            nuevo=saldo+monto if tipo in ('DEPOSITO','TRANSFERENCIA_ENTRADA') else saldo-monto
            # Ejecuta cur.execute.
            cur.execute('UPDATE cuentas SET saldo=? WHERE id_cuenta_global=?',(nuevo,cuenta_id))
            # Actualiza id_movimiento.
            id_movimiento=str(uuid4())
            # Ejecuta cur.execute.
            cur.execute('SELECT id_tipo_movimiento FROM replica_tipos_movimiento WHERE nombre=?',(tipo,))
            # Actualiza tipo_row.
            tipo_row=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not tipo_row: raise ValueError('Catálogo de movimientos no sincronizado: '+tipo)
            # Ejecuta cur.execute.
            cur.execute('INSERT INTO movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,monto,saldo_anterior,saldo_posterior,referencia_operacion) VALUES (?,?,?,?,?,?,?)',
                        (id_movimiento,cuenta_id,tipo_row[0],monto,saldo,nuevo,referencia))
            # Ejecuta db.commit.
            db.commit();cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado':'APLICADA','id_movimiento':id_movimiento,'saldo_posterior':str(nuevo)},201
    except ValueError as exc:
        # Devuelve el resultado al código que llamó la función.
        return {'error':str(exc)},409
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Error de operación local')
        # Devuelve el resultado al código que llamó la función.
        return {'error':'La operación no se pudo confirmar. Consulte su estado antes de reintentar.'},503



# Define la función abrir cuenta.
@app.post('/api/sucursal/cuentas')
@autorizado
def abrir_cuenta():
    """Apertura idempotente en sucursal; saldo inicial siempre cero."""
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Actualiza data.
    data=request.get_json(silent=True) or {}
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza uid.
        uid=str(UUID(str(data['id_cuenta_global'])))
        # Actualiza cliente.
        cliente=str(UUID(str(data['id_cliente_global'])))
        # Actualiza numero.
        numero=str(data['numero_cuenta']).strip()
        # Actualiza tipo.
        tipo=int(data['id_tipo_cuenta'])
        # Evalúa la condición antes de continuar.
        if not numero.isdigit() or not (8<=len(numero)<=20) or tipo<1:raise ValueError()
    except (KeyError,ValueError,TypeError):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Datos de apertura inválidos'},400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur=db.cursor()
            # Ejecuta cur.execute.
            cur.execute('SELECT numero_cuenta,id_cliente_global,estatus FROM cuentas WHERE id_cuenta_global=?',(uid,))
            # Actualiza actual.
            actual=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if actual:
                # Evalúa la condición antes de continuar.
                if str(actual[0])!=numero or str(actual[1]).lower()!=cliente.lower():
                    # Devuelve el resultado al código que llamó la función.
                    return {'error':'Identificador ya registrado para otra cuenta'},409
                # Evalúa la condición antes de continuar.
                if actual[2]!='ACTIVA':return {'error':'La cuenta existente no está activa'},409
                # Devuelve el resultado al código que llamó la función.
                return {'estado':'YA_EXISTE','id_cuenta_global':uid},200
            # Ejecuta cur.execute.
            cur.execute('''INSERT INTO cuentas (id_cuenta_global,numero_cuenta,id_cliente_global,id_tipo_cuenta,id_sucursal,saldo,fecha_apertura,estatus)
                VALUES (?,?,?,?,?,0,CAST(GETDATE() AS DATE),'ACTIVA')''',(uid,numero,cliente,tipo,SUCURSAL))
            # Ejecuta db.commit.
            db.commit();cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado':'CREADA','id_cuenta_global':uid},201
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Error creando cuenta en sucursal')
        # Devuelve el resultado al código que llamó la función.
        return {'error':'No se pudo confirmar apertura; comprueba si existe antes de reintentar'},503


# Define la función modificar estado cuenta.
@app.patch('/api/sucursal/cuentas/<id_cuenta>/estado')
@autorizado
def modificar_estado_cuenta(id_cuenta):
    """Cambio de estado atómico en el libro mayor de Otay.

    PENDIENTE se guarda BLOQUEADA: el CHECK de SQL Server ya instalado
    no incluye PENDIENTE. No requiere migración ni modifica el esquema.
    """
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza uid.
        uid = str(UUID(id_cuenta))
    except ValueError:
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'Identificador inválido'}, 400
    # Actualiza datos.
    datos = request.get_json(silent=True) if request.is_json else None
    # Evalúa la condición antes de continuar.
    if not isinstance(datos, dict):
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'Se requiere JSON'}, 415
    # Actualiza destino.
    destino = datos.get('estatus')
    # Evalúa la condición antes de continuar.
    if destino not in ('ACTIVA', 'PENDIENTE', 'CANCELADA'):
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'Estado no permitido'}, 400
    # Actualiza estado_sql.
    estado_sql = 'BLOQUEADA' if destino == 'PENDIENTE' else destino
    # Actualiza numero.
    numero = str(datos.get('numero_cuenta', '')).strip()
    # Evalúa la condición antes de continuar.
    if not numero:
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'Número de cuenta obligatorio para verificación'}, 400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur = db.cursor()
            # Ejecuta cur.execute.
            cur.execute('SELECT numero_cuenta,saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?', (uid, SUCURSAL))
            # Actualiza cuenta.
            cuenta = cur.fetchone()
            # Evalúa la condición antes de continuar.
            if cuenta is None:
                # Devuelve el resultado al código que llamó la función.
                return {'error': 'Cuenta inexistente'}, 404
            # Evalúa la condición antes de continuar.
            if str(cuenta[0]) != numero:
                # Devuelve el resultado al código que llamó la función.
                return {'error': 'Número de cuenta diferente al solicitado'}, 409
            # Evalúa la condición antes de continuar.
            if destino == 'CANCELADA' and Decimal(str(cuenta[1])) != 0:
                # Devuelve el resultado al código que llamó la función.
                return {'error': 'Saldo no es cero; no se puede cancelar'}, 409
            # Evalúa la condición antes de continuar.
            if destino == 'CANCELADA':
                # Ejecuta cur.execute.
                cur.execute('''SELECT TOP 1 1 FROM creditos_tarjeta cr JOIN tarjetas t
                       ON t.id_tarjeta_global=cr.id_tarjeta_global
                       WHERE t.id_cuenta_global=? AND cr.saldo_utilizado>0''', (uid,))
                # Evalúa la condición antes de continuar.
                if cur.fetchone():
                    # Devuelve el resultado al código que llamó la función.
                    return {'error': 'Crédito pendiente de pagar'}, 409
            # Evalúa la condición antes de continuar.
            if cuenta[2] != estado_sql:
                # Ejecuta cur.execute.
                cur.execute('UPDATE cuentas SET estatus=? WHERE id_cuenta_global=? AND id_sucursal=?', (estado_sql, uid, SUCURSAL))
            # Ejecuta db.commit.
            db.commit()
            # Ejecuta cur.close.
            cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado': 'ACTUALIZADA', 'id_cuenta_global': uid,
                'numero_cuenta': numero, 'estatus': estado_sql,
                'id_sucursal': SUCURSAL}
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Error modificando estado de cuenta')
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'No se pudo confirmar el estado en Otay'}, 503


# Define la función snapshot.
@app.get('/api/sucursal/snapshot')
@autorizado
def snapshot():
    """Exportación de datos NO secretos para réplica central autorizada."""
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza salida.
        salida={}
        # Actualiza consultas.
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
            # Actualiza cur.
            cur=db.cursor()
            # Recorre los elementos de la colección.
            for clave,base in consultas.items():
                # SUCURSAL proviene de la configuración del servidor, nunca del usuario.
                consulta=(base+'?').replace('SELECT ', 'SELECT TOP 1000 ',1)
                # Ejecuta cur.execute.
                cur.execute(consulta,(SUCURSAL,))
                # Actualiza nombres.
                nombres=[col[0] for col in cur.description]
                # Actualiza salida[clave].
                salida[clave]=[{n:str(v) if v is not None else None for n,v in zip(nombres,registro)} for registro in cur.fetchall()]
            # Ejecuta cur.close.
            cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'id_sucursal':SUCURSAL,'registros':salida}
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Snapshot de sucursal falló')
        # Devuelve el resultado al código que llamó la función.
        return {'error':'No se pudo construir snapshot'},503


# Define la función debito automatico.
@app.post('/api/sucursal/cuentas/<id_cuenta>/debito-automatico')
@autorizado
def debito_automatico(id_cuenta):
    """Garantiza como máximo un débito vigente por cliente, idempotente."""
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Importa las dependencias necesarias para este módulo.
    import secrets
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza uid.
        uid = str(UUID(id_cuenta))
    except ValueError:
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'Cuenta inválida'}, 400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur = db.cursor()
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cliente_global,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?', (uid, SUCURSAL))
            # Actualiza cuenta.
            cuenta = cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not cuenta or cuenta[1] != 'ACTIVA':
                # Devuelve el resultado al código que llamó la función.
                return {'error': 'Cuenta no activa'}, 409
            # Ejecuta cur.execute.
            cur.execute("SELECT id_tarjeta_global FROM tarjetas WITH (UPDLOCK,HOLDLOCK) WHERE id_cliente_global=? AND tipo='DEBITO' AND estatus<>'CANCELADA'", (str(cuenta[0]),))
            # Actualiza existente.
            existente = cur.fetchone()
            # Evalúa la condición antes de continuar.
            if existente:
                # Devuelve el resultado al código que llamó la función.
                return {'estado': 'YA_EXISTE', 'id_tarjeta_global': str(existente[0]),
                        'id_sucursal': SUCURSAL}, 200
            # Actualiza tarjeta.
            tarjeta = str(uuid4())
            # Actualiza enmascarado.
            enmascarado = '**** **** **** ' + str(secrets.randbelow(10000)).zfill(4)
            # Ejecuta cur.execute.
            cur.execute("INSERT INTO tarjetas (id_tarjeta_global,id_cuenta_global,id_cliente_global,tipo,numero_enmascarado,estatus) VALUES (?,?,?,'DEBITO',?,'ACTIVA')", (tarjeta, uid, str(cuenta[0]), enmascarado))
            # Ejecuta db.commit.
            db.commit()
            # Ejecuta cur.close.
            cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado': 'EMITIDA', 'id_tarjeta_global': tarjeta, 'id_sucursal': SUCURSAL}, 201
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Error generando tarjeta de débito automáticamente')
        # Devuelve el resultado al código que llamó la función.
        return {'error': 'No se pudo confirmar la tarjeta automática'}, 503


# Define la función emitir tarjeta.
@app.post('/api/sucursal/tarjetas')
@autorizado
def emitir_tarjeta():
    """Emite SOLO tarjeta ficticia: sin PAN completo, PIN ni CVV."""
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Actualiza data.
    data=request.get_json(silent=True) or {}
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza tarjeta_id.
        tarjeta_id=str(UUID(str(data['id_tarjeta_global'])))
        # Actualiza cuenta_id.
        cuenta_id=str(UUID(str(data['id_cuenta_global'])))
        # Actualiza tipo.
        tipo=data['tipo']
        # Actualiza cuatro.
        cuatro=str(data['ultimos_cuatro']).strip()
        # Evalúa la condición antes de continuar.
        if tipo not in ('DEBITO','CREDITO') or len(cuatro)!=4 or not cuatro.isdigit():raise ValueError()
        # Actualiza limite.
        limite=Decimal(str(data.get('limite_credito','0')))
        # Evalúa la condición antes de continuar.
        if tipo=='CREDITO' and (not limite.is_finite() or limite<=0 or limite>Decimal('9999999.99') or limite.as_tuple().exponent < -2):raise ValueError()
    except (KeyError,ValueError,TypeError,InvalidOperation):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Datos de tarjeta inválidos'},400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur=db.cursor()
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cliente_global,estatus FROM cuentas WHERE id_cuenta_global=? AND id_sucursal=?',(cuenta_id,SUCURSAL))
            # Actualiza cuenta.
            cuenta=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not cuenta or cuenta[1]!='ACTIVA':return {'error':'La cuenta no está activa en esta sucursal'},409
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cuenta_global,tipo FROM tarjetas WHERE id_tarjeta_global=?',(tarjeta_id,))
            # Actualiza anterior.
            anterior=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if anterior:
                # Evalúa la condición antes de continuar.
                if str(anterior[0]).lower()!=cuenta_id.lower() or anterior[1]!=tipo:
                    # Devuelve el resultado al código que llamó la función.
                    return {'error':'El identificador de tarjeta pertenece a otra cuenta'},409
                # Devuelve el resultado al código que llamó la función.
                return {'estado':'YA_EXISTE','id_tarjeta_global':tarjeta_id},200
            # Ejecuta cur.execute.
            cur.execute('SELECT id_tarjeta_global FROM tarjetas WITH (UPDLOCK,HOLDLOCK) WHERE id_cliente_global=? AND tipo=? AND estatus<>?',(str(cuenta[0]),tipo,'CANCELADA'))
            # Evalúa la condición antes de continuar.
            if cur.fetchone():return {'error':'El cliente ya tiene una tarjeta de este tipo'},409
            # Ejecuta cur.execute.
            cur.execute('''INSERT INTO tarjetas (id_tarjeta_global,id_cuenta_global,id_cliente_global,tipo,numero_enmascarado,estatus)
                        VALUES (?,?,?,?,?,'ACTIVA')''',(tarjeta_id,cuenta_id,str(cuenta[0]),tipo,'**** **** **** '+cuatro))
            # Evalúa la condición antes de continuar.
            if tipo=='CREDITO':
                # Actualiza credito_id.
                credito_id=str(UUID(str(data['id_credito_global'])))
                # Ejecuta cur.execute.
                cur.execute('''INSERT INTO creditos_tarjeta (id_credito_global,id_tarjeta_global,limite_credito,saldo_utilizado,estado)
                        VALUES (?,?,?,0,'ACTIVO')''',(credito_id,tarjeta_id,limite))
            # Ejecuta db.commit.
            db.commit();cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado':'EMITIDA','id_tarjeta_global':tarjeta_id},201
    except (KeyError,ValueError,TypeError):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Identificador de crédito inválido'},400
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Error de emisión de tarjeta')
        # Devuelve el resultado al código que llamó la función.
        return {'error':'No se pudo confirmar emisión. Verifica estado antes de reintentar.'},503


# Define la función pagar tarjeta.
@app.post('/api/sucursal/tarjetas/pago')
@autorizado
def pagar_tarjeta():
    """Pago ficticio de crédito: débito local y reducción de adeudo atómicos."""
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID
    # Actualiza data.
    data=request.get_json(silent=True) or {}
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza pago_id.
        pago_id=str(UUID(str(data['id_pago_global'])))
        # Actualiza origen.
        origen=str(UUID(str(data['id_cuenta_origen_global'])))
        # Actualiza credito.
        credito=str(UUID(str(data['id_credito_global'])))
        # Actualiza monto.
        monto=Decimal(str(data['monto']))
        # Evalúa la condición antes de continuar.
        if not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:raise ValueError()
    except (KeyError,ValueError,TypeError,InvalidOperation):
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Datos de pago inválidos'},400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur=db.cursor()
            # Ejecuta cur.execute.
            cur.execute('SELECT estado FROM pagos_tarjeta_credito WHERE id_pago_global=?',(pago_id,))
            # Actualiza anterior.
            anterior=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if anterior:return {'estado':'YA_APLICADO' if anterior[0]=='APLICADO' else anterior[0],'id_pago_global':pago_id},200
            # Ejecuta cur.execute.
            cur.execute('SELECT saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?',(origen,SUCURSAL))
            # Actualiza cuenta.
            cuenta=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not cuenta or cuenta[1]!='ACTIVA':return {'error':'Cuenta no activa'},409
            # Actualiza saldo.
            saldo=Decimal(str(cuenta[0]))
            # Evalúa la condición antes de continuar.
            if saldo<monto:return {'error':'Saldo insuficiente'},409
            # Ejecuta cur.execute.
            cur.execute('''SELECT c.saldo_utilizado,c.estado FROM creditos_tarjeta c WITH (UPDLOCK,ROWLOCK)
                         JOIN tarjetas t ON t.id_tarjeta_global=c.id_tarjeta_global
                         JOIN cuentas a ON a.id_cuenta_global=t.id_cuenta_global
                         WHERE c.id_credito_global=? AND a.id_sucursal=?''',(credito,SUCURSAL))
            # Actualiza cuenta_credito.
            cuenta_credito=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not cuenta_credito or cuenta_credito[1]!='ACTIVO':return {'error':'Crédito no activo'},409
            # Actualiza utilizado.
            utilizado=Decimal(str(cuenta_credito[0]))
            # Evalúa la condición antes de continuar.
            if monto>utilizado:return {'error':'Pago mayor al adeudo'},409
            # Ejecuta cur.execute.
            cur.execute('UPDATE cuentas SET saldo=? WHERE id_cuenta_global=?',(saldo-monto,origen))
            # Ejecuta cur.execute.
            cur.execute('UPDATE creditos_tarjeta SET saldo_utilizado=? WHERE id_credito_global=?',(utilizado-monto,credito))
            # Ejecuta cur.execute.
            cur.execute('''INSERT INTO pagos_tarjeta_credito (id_pago_global,id_credito_global,id_cuenta_origen_global,monto,estado)
                        VALUES (?,?,?,?,'APLICADO')''',(pago_id,credito,origen,monto))
            # Ejecuta cur.execute.
            cur.execute('SELECT id_tipo_movimiento FROM replica_tipos_movimiento WHERE nombre=?',('PAGO_TARJETA_CREDITO',))
            # Actualiza tipo.
            tipo=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not tipo:raise ValueError('Falta catálogo PAGO_TARJETA_CREDITO')
            # Ejecuta cur.execute.
            cur.execute('''INSERT INTO movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,monto,saldo_anterior,saldo_posterior,referencia_operacion)
                        VALUES (?,?,?,?,?,?,?)''',(str(uuid4()),origen,tipo[0],monto,saldo,saldo-monto,pago_id))
            # Ejecuta db.commit.
            db.commit();cur.close()
        # Devuelve el resultado al código que llamó la función.
        return {'estado':'APLICADO','id_pago_global':pago_id},201
    except ValueError as exc:
        # Devuelve el resultado al código que llamó la función.
        return {'error':str(exc)},409
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Fallo pago crédito en sucursal')
        # Devuelve el resultado al código que llamó la función.
        return {'error':'Pago no confirmado. Verifica el resultado antes de reintentar.'},503

# Define la función transferencia local.
@app.post('/api/sucursal/transferencias')
@autorizado
def transferencia_local():
    # Importa las dependencias necesarias para este módulo.
    from uuid import UUID,uuid5
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza d.
        d=request.get_json(); a,b=str(UUID(d['origen'])),str(UUID(d['destino'])); ref=UUID(d['referencia']); monto=Decimal(str(d['monto']))
        # Evalúa la condición antes de continuar.
        if a==b or not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:raise ValueError()
    except (ValueError,TypeError,KeyError,InvalidOperation):return {'error':'Datos inválidos'},400
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Administra el recurso mediante un contexto.
        with conexion() as db:
            # Actualiza cur.
            cur=db.cursor()
            # Evalúa la condición antes de continuar.
            if MOTOR!='sqlserver':raise ValueError('Solo SQL Server Otay')
            # Ejecuta cur.execute.
            cur.execute("IF @@TRANCOUNT=0 BEGIN TRANSACTION; DECLARE @r int; EXEC @r=sp_getapplock @Resource='BMT_OPERACIONES',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=5000; SELECT @r")
            # Evalúa la condición antes de continuar.
            if cur.fetchone()[0]<0:raise ValueError('Operaciones ocupadas')
            # Actualiza refs.
            refs=[str(uuid5(ref,t)) for t in ('TRANSFERENCIA_SALIDA','TRANSFERENCIA_ENTRADA')]
            # Ejecuta cur.execute.
            cur.execute('SELECT COUNT(*) FROM movimientos WHERE referencia_operacion IN (?,?)',tuple(refs)); n=cur.fetchone()[0]
            # Evalúa la condición antes de continuar.
            if n==2:return {'estado':'YA_APLICADA'}
            # Evalúa la condición antes de continuar.
            if n:raise ValueError('Referencia inconsistente')
            # Actualiza saldos.
            saldos={}
            # Recorre los elementos de la colección.
            for cuenta in sorted((a,b)):
                # Ejecuta cur.execute.
                cur.execute('SELECT saldo,estatus FROM cuentas WITH (UPDLOCK,ROWLOCK) WHERE id_cuenta_global=? AND id_sucursal=?',(cuenta,SUCURSAL));r=cur.fetchone()
                # Evalúa la condición antes de continuar.
                if not r or r[1]!='ACTIVA':raise ValueError('Cuenta no activa')
                # Actualiza saldos[cuenta].
                saldos[cuenta]=Decimal(str(r[0]))
            # Evalúa la condición antes de continuar.
            if saldos[a]<monto or saldos[b]+monto>Decimal('9999999999999.99'):raise ValueError('Saldo insuficiente o fuera de rango')
            # Recorre los elementos de la colección.
            for cuenta,tipo,delta,referencia in ((a,'TRANSFERENCIA_SALIDA',-monto,refs[0]),(b,'TRANSFERENCIA_ENTRADA',monto,refs[1])):
                # Ejecuta cur.execute.
                cur.execute('SELECT id_tipo_movimiento FROM replica_tipos_movimiento WHERE nombre=?',(tipo,));t=cur.fetchone()
                # Evalúa la condición antes de continuar.
                if not t:raise ValueError('Catálogo incompleto')
                # Actualiza antes.
                antes=saldos[cuenta];despues=antes+delta
                # Ejecuta cur.execute.
                cur.execute('UPDATE cuentas SET saldo=? WHERE id_cuenta_global=?',(despues,cuenta))
                # Ejecuta cur.execute.
                cur.execute('INSERT INTO movimientos (id_movimiento_global,id_cuenta_global,id_tipo_movimiento,monto,saldo_anterior,saldo_posterior,referencia_operacion) VALUES (?,?,?,?,?,?,?)',(str(uuid4()),cuenta,t[0],monto,antes,despues,referencia))
            # Ejecuta db.commit.
            db.commit();return {'estado':'APLICADA'}
    except Exception:
        # Ejecuta app.logger.exception.
        app.logger.exception('Transferencia Otay no confirmada');return {'error':'Verificar referencia antes de repetir'},409

# Evalúa la condición antes de continuar.
if __name__=='__main__':
    # Evalúa la condición antes de continuar.
    if not API_TOKEN or len(API_TOKEN)<32:
        # Interrumpe la operación y comunica el error.
        raise SystemExit('Configura SUCURSAL_API_TOKEN con al menos 32 caracteres')
    # Ejecuta app.run.
    app.run(host=os.getenv('SUCURSAL_BIND_HOST','127.0.0.1'),port=int(os.getenv('SUCURSAL_API_PORT','5101')),debug=False)
