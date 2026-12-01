"""Transfers: atomic locally, confirmed two-leg protocol across branches.
Uncertain remote outcomes are retained for reconciliation, never auto-refunded.
"""
from decimal import Decimal, InvalidOperation
from uuid import uuid4, uuid5, UUID
from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.services.sucursales.central_local import movimiento
from app.services.sucursales.sucursales_api_service import SucursalesAPIService
from app.services.seguridad.alcance import sucursales_permitidas

def ejecutar(origen,destino,monto,concepto,usuario,rol,sucursal,referencia):
    try: monto=Decimal(str(monto))
    except (InvalidOperation,ValueError):raise ValueError('Monto inválido')
    if not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:raise ValueError('Monto inválido')
    if origen==destino:raise ValueError('Selecciona dos cuentas distintas')
    try:tid=str(UUID(referencia))
    except (ValueError,TypeError):raise ValueError('Formulario de transferencia inválido')
    api=SucursalesAPIService()
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur=cn.cursor(dictionary=True)
        try:
            cur.execute('SELECT id_cuenta_global,id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global IN (%s,%s) ORDER BY id_cuenta_global FOR UPDATE',(origen,destino))
            cuentas={r['id_cuenta_global']:r for r in cur.fetchall()}
            if len(cuentas)!=2 or any(r['estatus']!='ACTIVA' for r in cuentas.values()):raise ValueError('Ambas cuentas deben existir y estar activas')
            a,b=int(cuentas[origen]['id_sucursal']),int(cuentas[destino]['id_sucursal'])
            if a not in sucursales_permitidas(rol,sucursal) or b not in (1,2):raise PermissionError('Cuenta origen fuera de tu sucursal')
            cur.execute('SELECT id_cuenta_origen,id_cuenta_destino,monto,id_usuario_solicitante,estado FROM transferencias WHERE id_transferencia=%s FOR UPDATE',(tid,))
            previa=cur.fetchone()
            if previa:
                if previa['id_cuenta_origen']!=origen or previa['id_cuenta_destino']!=destino or previa['monto']!=monto or str(previa['id_usuario_solicitante'])!=str(usuario):raise ValueError('Referencia ya utilizada')
                cn.rollback();return tid,previa['estado']
            # Check remote availability before any debit.
            if 2 in (a,b):
                for cuenta,branch in ((origen,a),(destino,b)):
                    if branch==2:
                        info=api.solicitar(2,'/api/sucursal/cuentas/'+cuenta)
                        if info.get('estatus')!='ACTIVA':raise ValueError('Cuenta Otay no activa')
                        if cuenta==origen and Decimal(info['saldo'])<monto:raise ValueError('Saldo insuficiente')
                    else:
                        cur.execute('SELECT saldo FROM central_cuentas WHERE id_cuenta_global=%s',(cuenta,)); r=cur.fetchone()
                        if not r:raise ValueError('Cuenta central sin saldo inicial verificado')
                        if cuenta==origen and r['saldo']<monto:raise ValueError('Saldo insuficiente')
            cur.execute('INSERT INTO transferencias (id_transferencia,id_cuenta_origen,id_cuenta_destino,id_sucursal_origen,id_sucursal_destino,monto,concepto,estado,id_usuario_solicitante,referencia) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(tid,origen,destino,a,b,monto,str(concepto)[:200],'EN_PROCESO',usuario,tid))
            if a==b==1:
                movimiento(cur,origen,'TRANSFERENCIA_SALIDA',monto,usuario,tid,tid)
                movimiento(cur,destino,'TRANSFERENCIA_ENTRADA',monto,usuario,tid,tid)
                cur.execute("UPDATE transferencias SET estado='COMPLETADA',fecha_finalizacion=NOW() WHERE id_transferencia=%s",(tid,));cn.commit();return tid,'COMPLETADA'
            cn.commit()
            try:
                if a==b==2:
                    r=api.solicitar(2,'/api/sucursal/transferencias','POST',{'origen':origen,'destino':destino,'monto':str(monto),'referencia':tid})
                    if r.get('estado') not in ('APLICADA','YA_APLICADA'):raise ValueError('Transferencia no confirmada')
                else:
                    for cuenta,branch,tipo in ((origen,a,'TRANSFERENCIA_SALIDA'),(destino,b,'TRANSFERENCIA_ENTRADA')):
                        ref=str(uuid5(UUID(tid),tipo))
                        if branch==1:
                            movimiento(cur,cuenta,tipo,monto,usuario,ref,tid);cn.commit()
                        else:
                            r=api.solicitar(2,'/api/sucursal/operaciones','POST',{'tipo':tipo,'id_cuenta_global':cuenta,'monto':str(monto),'referencia_operacion':ref})
                            if r.get('estado') not in ('APLICADA','YA_APLICADA'):raise ValueError('Movimiento no confirmado')
                cur.execute("UPDATE transferencias SET estado='COMPLETADA',fecha_finalizacion=NOW() WHERE id_transferencia=%s",(tid,));cn.commit()
                return tid,'COMPLETADA'
            except Exception:
                cn.rollback();cur.execute("UPDATE transferencias SET estado='EN_REVISION',descripcion_error='Verificar ambos movimientos por referencia antes de repetir' WHERE id_transferencia=%s",(tid,));cn.commit();return tid,'EN_REVISION'
        except Exception:cn.rollback();raise
        finally:cur.close()
