"""Proyección de lectura para las pantallas; los identificadores se conservan internamente."""
NOMBRE = "CONCAT_WS(' ', NULLIF({a}.nombre,''), NULLIF({a}.apellido_paterno,''), NULLIF({a}.apellido_materno,''))"
def nombre(a): return NOMBRE.format(a=a)
def sucursal(expr): return f"CASE {expr} WHEN 1 THEN 'Banco Central' WHEN 2 THEN 'Sucursal Otay' ELSE 'No operativa' END"

def proyeccion(modulo, tabla):
    # Las expresiones son constantes internas, nunca proceden de la petición.
    b=f'`{tabla}`'
    joins=[]; campos={}; filtros=[]
    def add(k,v): campos[k]=v
    def join(s): joins.append(s)
    if modulo=='clientes':
        add('cliente',nombre(b))
        add('cuentas',f"(SELECT GROUP_CONCAT(dc.numero_cuenta ORDER BY dc.numero_cuenta SEPARATOR ', ') FROM directorio_cuentas dc WHERE dc.id_cliente_global={b}.id_cliente_global AND dc.id_sucursal IN (1,2))")
        filtros.append(f"EXISTS (SELECT 1 FROM directorio_cuentas dc WHERE dc.id_cliente_global={b}.id_cliente_global AND dc.id_sucursal IN (1,2) AND dc.numero_cuenta LIKE %s)")
    if modulo in ('cuentas','saldos','movimientos','tarjetas','creditos'):
        if modulo=='creditos':
            join(f'LEFT JOIN (SELECT id_tarjeta_global,id_cuenta_global,ultimos_cuatro FROM replica_tarjetas WHERE id_sucursal=2 UNION ALL SELECT t.id_tarjeta_global,t.id_cuenta_global,t.ultimos_cuatro FROM central_tarjetas t JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1) rt ON rt.id_tarjeta_global={b}.id_tarjeta_global'); ref='rt.id_cuenta_global';add('tarjeta',"CONCAT('•••• ',rt.ultimos_cuatro)")
        else: ref=f'{b}.id_cuenta_global'
        join(f'LEFT JOIN directorio_cuentas dc ON dc.id_cuenta_global={ref} AND dc.id_sucursal IN (1,2)')
        join('LEFT JOIN directorio_clientes p ON p.id_cliente_global=dc.id_cliente_global')
        join('LEFT JOIN tipos_cuenta tc ON tc.id_tipo_cuenta=dc.id_tipo_cuenta')
        add('cliente',nombre('p'));add('cuenta', 'dc.numero_cuenta');add('tipo_cuenta','tc.nombre')
    if modulo=='usuarios':
        join(f'LEFT JOIN directorio_clientes p ON p.id_cliente_global={b}.id_cliente_global')
        join(f'LEFT JOIN directorio_empleados e ON e.id_empleado_global={b}.id_empleado_global')
        join(f'LEFT JOIN roles ro ON ro.id_rol={b}.id_rol')
        add('titular',f"CASE WHEN {b}.tipo_usuario='CLIENTE' THEN {nombre('p')} ELSE {nombre('e')} END")
        add('rol','ro.nombre');add('sucursal',sucursal("COALESCE(p.id_sucursal_origen,e.id_sucursal,CASE WHEN ro.nombre='ADMINISTRADOR' THEN 1 END)"))
        filtros.append(f"EXISTS (SELECT 1 FROM directorio_cuentas dc WHERE dc.id_cliente_global={b}.id_cliente_global AND dc.id_sucursal IN (1,2) AND dc.numero_cuenta LIKE %s)")
    if modulo=='transferencias':
        for lado in ('origen','destino'):
            join(f'LEFT JOIN directorio_cuentas d_{lado} ON d_{lado}.id_cuenta_global={b}.id_cuenta_{lado}')
            join(f'LEFT JOIN directorio_clientes p_{lado} ON p_{lado}.id_cliente_global=d_{lado}.id_cliente_global')
            add('cuenta_'+lado,f'd_{lado}.numero_cuenta');add('cliente_'+lado,nombre('p_'+lado))
    if modulo=='movimientos':
        join(f'LEFT JOIN tipos_movimiento tm ON tm.id_tipo_movimiento={b}.id_tipo_movimiento');add('tipo_movimiento','tm.nombre')
    if modulo=='auditoria':
        join(f'LEFT JOIN usuarios u ON u.id_usuario={b}.id_usuario');add('usuario','u.usuario')
    return joins,campos,filtros

def columnas_visibles(registros,modulo):
    if not registros:return []
    columnas=[c for c in registros[0] if not c.startswith('id_') and c not in ('id','version_dato','id_registro','password_hash')]
    if modulo=='clientes': columnas=[c for c in columnas if c not in ('nombre','apellido_paterno','apellido_materno')]
    if modulo=='cuentas': columnas=[c for c in columnas if c!='numero_cuenta']
    # Ocultar columnas innecesarias solo en auditoría.
    if modulo == 'auditoria':
        columnas = [c for c in columnas
                    if c not in ('descripcion', 'direccion_ip')]

    prioritarias=('cliente','titular','cuentas','cuenta','cuenta_origen','cliente_origen','cuenta_destino','cliente_destino','sucursal','sucursal_origen','sucursal_destino','tipo_cuenta','rol')
    return [c for c in prioritarias if c in columnas]+[c for c in columnas if c not in prioritarias]

# Combina únicamente lecturas; no copia ni actualiza saldos.
FUENTES = {
 'saldos': "SELECT id_cuenta_global,id_sucursal,saldo,estatus,version_dato,fecha_actualizacion_origen,fecha_sincronizacion FROM replica_cuentas WHERE id_sucursal=2 UNION ALL SELECT a.id_cuenta_global,1,a.saldo,d.estatus,a.version_dato,a.fecha_actualizacion,NULL FROM central_cuentas a JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1",
 'movimientos': "SELECT id_movimiento_global,id_cuenta_global,id_sucursal,id_tipo_movimiento,id_transferencia,monto,saldo_anterior,saldo_posterior,descripcion,CONVERT_TZ(fecha_movimiento,'+00:00','-08:00') AS fecha_movimiento,fecha_sincronizacion FROM replica_movimientos WHERE id_sucursal=2 UNION ALL SELECT m.id_movimiento_global,m.id_cuenta_global,1,m.id_tipo_movimiento,m.id_transferencia,m.monto,m.saldo_anterior,m.saldo_posterior,m.descripcion,m.fecha_movimiento,NULL FROM central_movimientos m JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1",
 'tarjetas': "SELECT id_tarjeta_global,id_cuenta_global,id_sucursal,ultimos_cuatro,tipo,fecha_emision,fecha_vencimiento,estatus,fecha_sincronizacion FROM replica_tarjetas WHERE id_sucursal=2 UNION ALL SELECT t.id_tarjeta_global,t.id_cuenta_global,1,t.ultimos_cuatro,t.tipo,t.fecha_emision,t.fecha_vencimiento,t.estatus,NULL FROM central_tarjetas t JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1",
 'creditos': "SELECT id_credito_global,id_tarjeta_global,id_sucursal,limite_credito,saldo_utilizado,credito_disponible,fecha_corte,fecha_limite_pago,estatus,fecha_sincronizacion FROM replica_creditos_tarjeta WHERE id_sucursal=2 UNION ALL SELECT c.id_credito_global,c.id_tarjeta_global,1,c.limite_credito,c.saldo_utilizado,c.credito_disponible,c.fecha_corte,c.fecha_limite_pago,c.estatus,NULL FROM central_creditos c JOIN central_tarjetas t USING(id_tarjeta_global) JOIN directorio_cuentas d USING(id_cuenta_global) WHERE d.id_sucursal=1"
}
