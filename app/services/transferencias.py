"""Transfers: atomic locally, confirmed two-leg protocol across branches.
Uncertain remote outcomes are retained for reconciliation, never auto-refunded.
"""
# Importa las dependencias necesarias para este módulo.
from decimal import Decimal, InvalidOperation
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4, uuid5, UUID
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.services.central_local import movimiento
# Importa las dependencias necesarias para este módulo.
from app.services.sucursales_api_service import SucursalesAPIService
# Importa las dependencias necesarias para este módulo.
from app.services.alcance import sucursales_permitidas

# Define la función ejecutar.
def ejecutar(origen,destino,monto,concepto,usuario,rol,sucursal,referencia):
    # Ejecuta el bloque con manejo de excepciones.
    try: monto=Decimal(str(monto))
    except (InvalidOperation,ValueError):raise ValueError('Monto inválido')
    # Evalúa la condición antes de continuar.
    if not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:raise ValueError('Monto inválido')
    # Evalúa la condición antes de continuar.
    if origen==destino:raise ValueError('Selecciona dos cuentas distintas')
    # Ejecuta el bloque con manejo de excepciones.
    try:tid=str(UUID(referencia))
    except (ValueError,TypeError):raise ValueError('Formulario de transferencia inválido')
    # Actualiza api.
    api=SucursalesAPIService()
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur=cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cuenta_global,id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global IN (%s,%s) ORDER BY id_cuenta_global FOR UPDATE',(origen,destino))
            # Actualiza cuentas.
            cuentas={r['id_cuenta_global']:r for r in cur.fetchall()}
            # Evalúa la condición antes de continuar.
            if len(cuentas)!=2 or any(r['estatus']!='ACTIVA' for r in cuentas.values()):raise ValueError('Ambas cuentas deben existir y estar activas')
            # Actualiza (a, b).
            a,b=int(cuentas[origen]['id_sucursal']),int(cuentas[destino]['id_sucursal'])
            # Evalúa la condición antes de continuar.
            if a not in sucursales_permitidas(rol,sucursal) or b not in (1,2):raise PermissionError('Cuenta origen fuera de tu sucursal')
            # Ejecuta cur.execute.
            cur.execute('SELECT id_cuenta_origen,id_cuenta_destino,monto,id_usuario_solicitante,estado FROM transferencias WHERE id_transferencia=%s FOR UPDATE',(tid,))
            # Actualiza previa.
            previa=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if previa:
                # Evalúa la condición antes de continuar.
                if previa['id_cuenta_origen']!=origen or previa['id_cuenta_destino']!=destino or previa['monto']!=monto or str(previa['id_usuario_solicitante'])!=str(usuario):raise ValueError('Referencia ya utilizada')
                # Ejecuta cn.rollback.
                cn.rollback();return tid,previa['estado']
            # Check remote availability before any debit.
            if 2 in (a,b):
                # Recorre los elementos de la colección.
                for cuenta,branch in ((origen,a),(destino,b)):
                    # Evalúa la condición antes de continuar.
                    if branch==2:
                        # Actualiza info.
                        info=api.solicitar(2,'/api/sucursal/cuentas/'+cuenta)
                        # Evalúa la condición antes de continuar.
                        if info.get('estatus')!='ACTIVA':raise ValueError('Cuenta Otay no activa')
                        # Evalúa la condición antes de continuar.
                        if cuenta==origen and Decimal(info['saldo'])<monto:raise ValueError('Saldo insuficiente')
                    else:
                        # Ejecuta cur.execute.
                        cur.execute('SELECT saldo FROM central_cuentas WHERE id_cuenta_global=%s',(cuenta,)); r=cur.fetchone()
                        # Evalúa la condición antes de continuar.
                        if not r:raise ValueError('Cuenta central sin saldo inicial verificado')
                        # Evalúa la condición antes de continuar.
                        if cuenta==origen and r['saldo']<monto:raise ValueError('Saldo insuficiente')
            # Ejecuta cur.execute.
            cur.execute('INSERT INTO transferencias (id_transferencia,id_cuenta_origen,id_cuenta_destino,id_sucursal_origen,id_sucursal_destino,monto,concepto,estado,id_usuario_solicitante,referencia) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(tid,origen,destino,a,b,monto,str(concepto)[:200],'EN_PROCESO',usuario,tid))
            # Evalúa la condición antes de continuar.
            if a==b==1:
                # Ejecuta movimiento.
                movimiento(cur,origen,'TRANSFERENCIA_SALIDA',monto,usuario,tid,tid)
                # Ejecuta movimiento.
                movimiento(cur,destino,'TRANSFERENCIA_ENTRADA',monto,usuario,tid,tid)
                # Ejecuta cur.execute.
                cur.execute("UPDATE transferencias SET estado='COMPLETADA',fecha_finalizacion=NOW() WHERE id_transferencia=%s",(tid,));cn.commit();return tid,'COMPLETADA'
            # Ejecuta cn.commit.
            cn.commit()
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Evalúa la condición antes de continuar.
                if a==b==2:
                    # Actualiza r.
                    r=api.solicitar(2,'/api/sucursal/transferencias','POST',{'origen':origen,'destino':destino,'monto':str(monto),'referencia':tid})
                    # Evalúa la condición antes de continuar.
                    if r.get('estado') not in ('APLICADA','YA_APLICADA'):raise ValueError('Transferencia no confirmada')
                else:
                    # Recorre los elementos de la colección.
                    for cuenta,branch,tipo in ((origen,a,'TRANSFERENCIA_SALIDA'),(destino,b,'TRANSFERENCIA_ENTRADA')):
                        # Actualiza ref.
                        ref=str(uuid5(UUID(tid),tipo))
                        # Evalúa la condición antes de continuar.
                        if branch==1:
                            # Ejecuta movimiento.
                            movimiento(cur,cuenta,tipo,monto,usuario,ref,tid);cn.commit()
                        else:
                            # Actualiza r.
                            r=api.solicitar(2,'/api/sucursal/operaciones','POST',{'tipo':tipo,'id_cuenta_global':cuenta,'monto':str(monto),'referencia_operacion':ref})
                            # Evalúa la condición antes de continuar.
                            if r.get('estado') not in ('APLICADA','YA_APLICADA'):raise ValueError('Movimiento no confirmado')
                # Ejecuta cur.execute.
                cur.execute("UPDATE transferencias SET estado='COMPLETADA',fecha_finalizacion=NOW() WHERE id_transferencia=%s",(tid,));cn.commit()
                # Devuelve el resultado al código que llamó la función.
                return tid,'COMPLETADA'
            except Exception:
                # Ejecuta cn.rollback.
                cn.rollback();cur.execute("UPDATE transferencias SET estado='EN_REVISION',descripcion_error='Verificar ambos movimientos por referencia antes de repetir' WHERE id_transferencia=%s",(tid,));cn.commit();return tid,'EN_REVISION'
        except Exception:cn.rollback();raise
        finally:cur.close()
