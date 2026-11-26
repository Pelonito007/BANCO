"""Acceso controlado a las 14 tablas de Banco Central.

Las operaciones de dinero NO se ejecutan contra directorios ni réplicas.
Todas las columnas y tablas usadas en SQL proceden de este catálogo estático.
"""
# Importa las dependencias necesarias para este módulo.
from datetime import date, datetime
# Importa las dependencias necesarias para este módulo.
from decimal import Decimal, InvalidOperation
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4
# Importa las dependencias necesarias para este módulo.
import logging
# Importa las dependencias necesarias para este módulo.
import re
# Importa las dependencias necesarias para este módulo.
import secrets
# Importa las dependencias necesarias para este módulo.
from werkzeug.security import generate_password_hash
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.services.alcance import es_central, sucursales_permitidas
# Importa las dependencias necesarias para este módulo.
from app.repositories.vistas_directorio import FUENTES, proyeccion, sucursal as etiqueta_sucursal, nombre as nombre_completo

# Actualiza LOG.
LOG = logging.getLogger(__name__)

# Define la clase EsquemaNoDisponible.
class EsquemaNoDisponible(Exception):
    pass

# (nombre form, texto, alternativas DB, tipo, obligatorio)
def f(nombre, etiqueta, columnas, tipo='text', obligatorio=True):
    # Devuelve el resultado al código que llamó la función.
    return (nombre, etiqueta, tuple(columnas.split('|')), tipo, obligatorio)

# Actualiza MODULOS.
MODULOS = {
 'sucursales': dict(titulo='Sucursales', tabla='sucursales', pk=('id_sucursal',), roles=('ADMINISTRADOR','GERENTE'), alta=False, campos=[], editable=True),
 'roles': dict(titulo='Roles', tabla='roles', pk=('id_rol',), roles=('ADMINISTRADOR',), alta=False, campos=[]),
 'tipos_cuenta': dict(titulo='Tipos de cuenta', tabla='tipos_cuenta', pk=('id_tipo_cuenta',), roles=('ADMINISTRADOR',), alta=False, campos=[]),
 'tipos_movimiento': dict(titulo='Tipos de movimiento', tabla='tipos_movimiento', pk=('id_tipo_movimiento',), roles=('ADMINISTRADOR',), alta=False, campos=[]),
 'clientes': dict(titulo='Clientes', tabla='directorio_clientes', pk=('id_cliente_global','id_cliente'), roles=('ADMINISTRADOR','GERENTE','CAJERO'), alta=True, editable=True, campos=[
     f('nombre','Nombre','nombre'),f('apellido_paterno','Apellido paterno','apellido_paterno'),
     f('apellido_materno','Apellido materno','apellido_materno',obligatorio=False),
     f('fecha_nacimiento','Fecha de nacimiento','fecha_nacimiento','date',False),
     f('curp','CURP','curp',obligatorio=False),f('rfc','RFC','rfc',obligatorio=False),
     f('id_sucursal_origen','Sucursal de origen','id_sucursal_origen|sucursal_registro','sucursal')]),
 'empleados': dict(titulo='Empleados', tabla='directorio_empleados', pk=('id_empleado_global','id_empleado'), roles=('ADMINISTRADOR',), alta=False, editable=True, campos=[]),
 'cuentas': dict(titulo='Directorio de cuentas', tabla='directorio_cuentas', pk=('id_cuenta_global','id_cuenta'), roles=('ADMINISTRADOR','GERENTE','CAJERO'), alta=False, editable=True, campos=[]),
 'usuarios': dict(titulo='Usuarios', tabla='usuarios', pk=('id_usuario',), roles=('ADMINISTRADOR',), alta=False, editable=True, campos=[]),
 'transferencias': dict(titulo='Transferencias', tabla='transferencias',pk=('id_transferencia_global','id_transferencia'), roles=('ADMINISTRADOR','GERENTE','CAJERO'), alta=True, campos=[
     f('origen','Cuenta origen','cuenta_origen_global|id_cuenta_origen|id_cuenta_global_origen','cuenta'),
     f('destino','Cuenta destino','cuenta_destino_global|id_cuenta_destino|id_cuenta_global_destino','cuenta'),
     f('monto','Monto MXN','monto','decimal'),f('referencia','Referencia','referencia|concepto',obligatorio=False)]),
 'auditoria': dict(titulo='Auditoría', tabla='auditoria',pk=('id_auditoria','id_evento_global'),roles=('ADMINISTRADOR',),alta=False,campos=[]),
 'saldos': dict(titulo='Saldos',tabla='replica_cuentas',pk=('id_cuenta_global',),roles=('ADMINISTRADOR','GERENTE','CAJERO'),alta=False,campos=[]),
 'movimientos': dict(titulo='Movimientos',tabla='replica_movimientos',pk=('id_movimiento_global',),roles=('ADMINISTRADOR','GERENTE'),alta=False,campos=[]),
 'tarjetas': dict(titulo='Tarjetas',tabla='replica_tarjetas',pk=('id_tarjeta_global',),roles=('ADMINISTRADOR','GERENTE'),alta=False,campos=[]),
 'creditos': dict(titulo='Créditos',tabla='replica_creditos_tarjeta',pk=('id_credito_global',),roles=('ADMINISTRADOR','GERENTE'),alta=False,campos=[]),
}

# Actualiza TABLAS.
TABLAS = {cfg['tabla'] for cfg in MODULOS.values()}
# Ocultar contraseñas incluso si aparecen nuevas columnas por compatibilidad.
SECRETOS = {'password_hash','password','token','secret','cvv','numero_tarjeta','numero_completo'}

# Define la clase ModulosRepository.
class ModulosRepository:
    # Define la función   init  .
    def __init__(self, conexion=None):
        # Actualiza self.conexion.
        self.conexion=conexion or ConexionMySQL()

    # Define la función  columnas.
    @staticmethod
    def _columnas(cur, tabla):
        # Evalúa la condición antes de continuar.
        if tabla not in TABLAS: raise ValueError('Tabla no permitida')
        # Ejecuta cur.execute.
        cur.execute(f'SHOW COLUMNS FROM `{tabla}`')
        # Actualiza filas.
        filas=cur.fetchall()
        # Devuelve el resultado al código que llamó la función.
        return {r['Field'] if isinstance(r,dict) else r[0]:r for r in filas}

    # Define la función  primera.
    @staticmethod
    def _primera(cols, opciones):
        # Devuelve el resultado al código que llamó la función.
        return next((a for a in opciones if a in cols),None)

    # Define la función  estado columna.
    @staticmethod
    def _estado_columna(cols):
        # Devuelve el resultado al código que llamó la función.
        return next((c for c in ('estado_cliente','estado_empleado','estado_sucursal','estatus','estado','activo') if c in cols),None)

    # Define la función listar.
    def listar(self, modulo, rol, sucursal=None, buscar=''):
        # Actualiza cfg.
        cfg=MODULOS[modulo]
        # Evalúa la condición antes de continuar.
        if rol not in cfg['roles']:raise PermissionError('No autorizado')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza cols.
                cols=self._columnas(cur,cfg['tabla'])
                # Actualiza disponibles.
                disponibles=[c for c in cols if c.lower() not in SECRETOS and not any(x in c.lower() for x in ('password','cvv'))]
                # No SELECT * de credenciales ni PIN.
                where=[];params=[]
                # Evalúa la condición antes de continuar.
                if not es_central(rol,sucursal):
                    # Evalúa la condición antes de continuar.
                    if str(sucursal) not in ('1','2'):return []
                    # Actualiza fk.
                    fk=self._primera(cols,('id_sucursal','id_sucursal_origen','sucursal_registro'))
                    # Evalúa la condición antes de continuar.
                    if fk:
                        # Evalúa la condición antes de continuar.
                        if modulo=='transferencias' and 'id_sucursal_destino' in cols and fk=='id_sucursal_origen':
                            # Ejecuta where.append.
                            where.append('(`id_sucursal_origen`=%s OR `id_sucursal_destino`=%s)')
                            # Ejecuta params.extend.
                            params.extend((int(sucursal),int(sucursal)))
                        else:
                            # Ejecuta where.append.
                            where.append(f'`{fk}`=%s');params.append(int(sucursal))
                    elif modulo in ('movimientos','tarjetas'):
                        # Ejecuta where.append.
                        where.append(f'EXISTS (SELECT 1 FROM directorio_cuentas c WHERE c.id_cuenta_global=`{cfg["tabla"]}`.id_cuenta_global AND c.id_sucursal=%s)')
                        # Ejecuta params.append.
                        params.append(int(sucursal))
                    elif modulo=='creditos':
                        # Ejecuta where.append.
                        where.append('EXISTS (SELECT 1 FROM replica_tarjetas t JOIN directorio_cuentas c ON c.id_cuenta_global=t.id_cuenta_global WHERE t.id_tarjeta_global=replica_creditos_tarjeta.id_tarjeta_global AND c.id_sucursal=%s)')
                        # Ejecuta params.append.
                        params.append(int(sucursal))
                    else:return []
                else:
                    # No exponer antiguas terceras sucursales aunque sigan en MySQL.
                    col_sucursal=self._primera(cols,('id_sucursal','id_sucursal_origen','sucursal_registro'))
                    # Evalúa la condición antes de continuar.
                    if col_sucursal:
                        # Ejecuta where.append.
                        where.append(f'`{col_sucursal}` IN (1,2)')
                # Actualiza base.
                base=f'`{cfg["tabla"]}`'
                # Calificar filtros originales antes de agregar los JOIN.
                where=[re.sub(r'(?<![.\w])`(id_sucursal(?:_origen|_destino)?|sucursal_registro)`',lambda m:base+'.'+m.group(0),w) for w in where]
                # Actualiza (joins, etiquetas, extras).
                joins, etiquetas, extras=proyeccion(modulo,cfg['tabla'])
                # Recorre los elementos de la colección.
                for c in ('id_sucursal','id_sucursal_origen','id_sucursal_destino','sucursal_registro'):
                    # Evalúa la condición antes de continuar.
                    if c in cols and modulo!='sucursales':
                        # Actualiza etiquetas[{'id_sucursal': 'sucursal', 'id_sucursal_origen': 'sucursal_origen', 'id_sucursal_destino'.
                        etiquetas[{'id_sucursal':'sucursal','id_sucursal_origen':'sucursal_origen','id_sucursal_destino':'sucursal_destino','sucursal_registro':'sucursal'}[c]]=etiqueta_sucursal(base+'.`'+c+'`')
                # Evalúa la condición antes de continuar.
                if modulo=='sucursales':
                    # Actualiza etiquetas['nombre'].
                    etiquetas['nombre']=etiqueta_sucursal(base+'.id_sucursal')
                    # Actualiza etiquetas['codigo_sucursal'].
                    etiquetas['codigo_sucursal']="CASE "+base+".id_sucursal WHEN 1 THEN 'BMT Central' ELSE 'BMT Otay' END"
                # Evalúa la condición antes de continuar.
                if modulo=='usuarios':where.append('(COALESCE(p.id_sucursal_origen,e.id_sucursal) IN (1,2) OR (e.id_sucursal IS NULL AND ro.nombre=\'ADMINISTRADOR\'))')
                # Evalúa la condición antes de continuar.
                if modulo=='clientes' and not es_central(rol,sucursal):
                    # Actualiza etiquetas['cuentas'].
                    etiquetas['cuentas']=etiquetas['cuentas'].replace('dc.id_sucursal IN (1,2)',f'dc.id_sucursal={int(sucursal)}')
                    # Actualiza extras.
                    extras=[e.replace('dc.id_sucursal IN (1,2)',f'dc.id_sucursal={int(sucursal)}') for e in extras]
                # Evalúa la condición antes de continuar.
                if buscar:
                    # Actualiza expresiones.
                    expresiones=[base+'.`'+c+'`' for c in ('nombre','apellido_paterno','apellido_materno','numero_cuenta','usuario','correo','referencia','curp','rfc') if c in cols]
                    # Actualiza expresiones.
                    expresiones += list(etiquetas.values())
                    # Actualiza filtros.
                    filtros=[f'({e}) LIKE %s' for e in expresiones]+extras
                    # Evalúa la condición antes de continuar.
                    if filtros:
                        # Ejecuta where.append.
                        where.append('('+' OR '.join(filtros)+')')
                        # Actualiza params.
                        params += ['%'+buscar[:80]+'%']*len(filtros)
                # Actualiza orden.
                orden=self._primera(cols,('fecha_hora','fecha_movimiento','fecha_registro','fecha_creacion','id_sucursal','id_usuario')) or next(iter(cols))
                # Actualiza fuente.
                fuente='('+FUENTES[modulo]+') AS '+base if modulo in FUENTES else base
                # Actualiza sql.
                sql='SELECT '+','.join([base+'.`'+c+'`' for c in disponibles if c not in etiquetas]+[e+' AS `'+k+'`' for k,e in etiquetas.items()])+f' FROM {fuente} '+' '.join(joins)
                # Evalúa la condición antes de continuar.
                if where:sql+=' WHERE '+' AND '.join(where)
                # Actualiza sql.
                sql+=f' ORDER BY {base}.`{orden}` DESC LIMIT 200'
                # Ejecuta cur.execute.
                cur.execute(sql,tuple(params))
                # Actualiza filas.
                filas=cur.fetchall()
                # Evalúa la condición antes de continuar.
                if modulo=='clientes' and filas:
                    # Actualiza ids.
                    ids=[r['id_cliente_global'] for r in filas]
                    # Actualiza filtro.
                    filtro='id_sucursal IN (1,2)' if es_central(rol,sucursal) else 'id_sucursal=%s'
                    # Ejecuta cur.execute.
                    cur.execute('SELECT id_cliente_global,numero_cuenta FROM directorio_cuentas WHERE '+filtro+' AND id_cliente_global IN ('+','.join(['%s']*len(ids))+') ORDER BY numero_cuenta',tuple(([] if es_central(rol,sucursal) else [int(sucursal)])+ids))
                    # Actualiza cuentas.
                    cuentas={}
                    # Recorre los elementos de la colección.
                    for c in cur.fetchall():cuentas.setdefault(c['id_cliente_global'],[]).append(c['numero_cuenta'])
                    # Recorre los elementos de la colección.
                    for r in filas:r['cuentas']=', '.join(cuentas.get(r['id_cliente_global'],[])) or 'Sin cuentas'
                # Devuelve el resultado al código que llamó la función.
                return filas
            finally:cur.close()

    # Define la función opciones.
    def opciones(self, rol='ADMINISTRADOR', sucursal=None):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT id_sucursal, nombre FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal')
                # Actualiza alcance.
                alcance=sucursales_permitidas(rol,sucursal)
                # Actualiza su.
                su=[{'id_sucursal':r['id_sucursal'], 'nombre':'Banco Central' if int(r['id_sucursal'])==1 else 'Sucursal Otay'} for r in cur.fetchall() if int(r['id_sucursal']) in alcance]
                # Actualiza cols.
                cols=self._columnas(cur,'directorio_clientes')
                # Actualiza pk.
                pk=self._primera(cols,('id_cliente_global','id_cliente'))
                # Actualiza nombre.
                nombre=self._primera(cols,('nombre','nombre_completo'))
                # Actualiza fk.
                fk=self._primera(cols,('id_sucursal_origen','sucursal_registro'))
                # Evalúa la condición antes de continuar.
                if not pk or not nombre or not fk:raise EsquemaNoDisponible('Faltan columnas del cliente')
                # Actualiza filtro.
                filtro=f' WHERE `{fk}` IN (1,2)' if es_central(rol,sucursal) else f' WHERE `{fk}`=%s'
                # Actualiza params.
                params=() if es_central(rol,sucursal) else (int(sucursal),)
                # Ejecuta cur.execute.
                cur.execute(f"SELECT `{pk}` AS id, CONCAT_WS(' · ',CONCAT_WS(' ',`{nombre}`,apellido_paterno,apellido_materno),COALESCE(NULLIF(curp,''),RIGHT(CAST(`{pk}` AS CHAR),8))) AS nombre, `{fk}` AS id_sucursal FROM directorio_clientes"+filtro+f' ORDER BY `{nombre}` LIMIT 500',params)
                # Actualiza cli.
                cli=cur.fetchall()
                # Ejecuta cur.execute.
                cur.execute('SELECT id_tipo_cuenta AS id, nombre FROM tipos_cuenta ORDER BY nombre')
                # Actualiza tc.
                tc=cur.fetchall()
                # Devuelve el resultado al código que llamó la función.
                return {'sucursal':su,'cliente':cli,'tipo_cuenta':tc}
            finally:cur.close()

    # Define la función  validar texto.
    @staticmethod
    def _validar_texto(campo, etiqueta, valor, metadatos):
        # Actualiza tipo_sql.
        tipo_sql = str(metadatos.get('Type', '')).lower()
        # Actualiza limite_sql.
        limite_sql = re.match(r'(?:var)?char\((\d+)\)', tipo_sql)
        # Actualiza limite.
        limite = min(120, int(limite_sql.group(1))) if limite_sql else 120
        # Evalúa la condición antes de continuar.
        if campo in ('rfc', 'curp'):
            # Actualiza valor.
            valor = valor.strip().upper()
            # Actualiza longitudes.
            longitudes = (12, 13) if campo == 'rfc' else (18,)
            # Evalúa la condición antes de continuar.
            if len(valor) not in longitudes or not re.fullmatch(r'[A-Z0-9Ñ&]+', valor):
                # Interrumpe la operación y comunica el error.
                raise ValueError(etiqueta + (' debe tener 12 o 13 caracteres.' if campo == 'rfc' else ' debe tener 18 caracteres.'))
        # Evalúa la condición antes de continuar.
        if len(valor) > limite:
            # Interrumpe la operación y comunica el error.
            raise ValueError(f'{etiqueta} excede el máximo de {limite} caracteres admitidos por MySQL.')
        # Devuelve el resultado al código que llamó la función.
        return valor

    # Define la función  estado apertura.
    @staticmethod
    def _estado_apertura(metadatos):
        # Actualiza tipo.
        tipo = str(metadatos.get('Type', ''))
        # Evalúa la condición antes de continuar.
        if tipo.lower().startswith(('enum(', 'set(')):
            # Actualiza opciones.
            opciones = re.findall(r"'([^']*)'", tipo)
            # Evalúa la condición antes de continuar.
            if 'ACTIVA' not in opciones:
                # Interrumpe la operación y comunica el error.
                raise EsquemaNoDisponible('El estatus de cuenta no admite ACTIVA; revisa SHOW COLUMNS.')
            # Devuelve el resultado al código que llamó la función.
            return 'ACTIVA'
        # Actualiza longitud.
        longitud = re.match(r'(?:var)?char\((\d+)\)', tipo.lower())
        # Evalúa la condición antes de continuar.
        if longitud and int(longitud.group(1)) < len('ACTIVA'):
            # Interrumpe la operación y comunica el error.
            raise EsquemaNoDisponible('La columna de estado no admite ACTIVA.')
        # Devuelve el resultado al código que llamó la función.
        return 'ACTIVA'

    # Define la función  crear cuenta local.
    def _crear_cuenta_local(self,cur,id_cliente,sucursal,tipo,usuario):
        """Registra una cuenta ACTIVA; Otay debe confirmar antes del commit local."""
        # Evalúa la condición antes de continuar.
        if int(sucursal) not in (1,2) or tipo != 'DEBITO':
            # Interrumpe la operación y comunica el error.
            raise ValueError('Sucursal o tipo de cuenta no permitido')
        # Ejecuta cur.execute.
        cur.execute('SELECT id_tipo_cuenta FROM tipos_cuenta WHERE UPPER(nombre)=%s LIMIT 1',(tipo,))
        # Actualiza encontrado.
        encontrado=cur.fetchone()
        # Evalúa la condición antes de continuar.
        if not encontrado:raise EsquemaNoDisponible('Falta '+tipo+' en el catálogo tipos_cuenta')
        # Serialize account creation for this customer, including concurrent requests.
        cur.execute('SELECT id_cliente_global FROM directorio_clientes WHERE id_cliente_global=%s FOR UPDATE',(id_cliente,))
        # Evalúa la condición antes de continuar.
        if not cur.fetchone():raise ValueError('Cliente inexistente')
        # Ejecuta cur.execute.
        cur.execute('SELECT id_cuenta_global FROM directorio_cuentas WHERE id_cliente_global=%s AND id_sucursal=%s AND id_tipo_cuenta=%s AND estatus<>%s FOR UPDATE',(id_cliente,sucursal,encontrado['id_tipo_cuenta'],'CANCELADA'))
        # Evalúa la condición antes de continuar.
        if cur.fetchone():raise ValueError('El cliente ya tiene una cuenta de '+tipo.lower()+' en esta sucursal')
        # Actualiza cols.
        cols=self._columnas(cur,'directorio_cuentas')
        # Actualiza pk.
        pk=self._primera(cols,MODULOS['cuentas']['pk'])
        # Evalúa la condición antes de continuar.
        if not pk or not {'numero_cuenta','id_cliente_global','id_sucursal','id_tipo_cuenta'}.issubset(cols):
            # Interrumpe la operación y comunica el error.
            raise EsquemaNoDisponible('El directorio de cuentas no tiene columnas necesarias')
        # Actualiza numero.
        numero=None
        # Recorre los elementos de la colección.
        for _ in range(8):
            # Actualiza candidato.
            candidato='28'+str(secrets.randbelow(10**12)).zfill(12)
            # Ejecuta cur.execute.
            cur.execute('SELECT 1 FROM directorio_cuentas WHERE numero_cuenta=%s',(candidato,))
            # Evalúa la condición antes de continuar.
            if not cur.fetchone():numero=candidato;break
        # Evalúa la condición antes de continuar.
        if not numero:raise ValueError('No se pudo asignar número de cuenta único')
        # Actualiza identificador.
        identificador=str(uuid4())
        # Actualiza fila.
        fila={pk:identificador, 'numero_cuenta':numero,'id_cliente_global':id_cliente,
              'id_sucursal':int(sucursal),'id_tipo_cuenta':encontrado['id_tipo_cuenta']}
        # Evalúa la condición antes de continuar.
        if 'fecha_apertura' in cols:fila['fecha_apertura']=date.today()
        # Evalúa la condición antes de continuar.
        if 'fecha_registro' in cols:fila['fecha_registro']=datetime.now()
        # Evalúa la condición antes de continuar.
        if 'estatus' in cols:fila['estatus']=self._estado_apertura(cols['estatus'])
        elif 'estado' in cols:fila['estado']=self._estado_apertura(cols['estado'])
        else:raise EsquemaNoDisponible('Falta estatus de cuenta')
        # Actualiza columnas.
        columnas=list(fila)
        # Ejecuta cur.execute.
        cur.execute('INSERT INTO directorio_cuentas ('+','.join('`'+k+'`' for k in columnas)+') VALUES ('+','.join(['%s']*len(columnas))+')',tuple(fila.values()))
        # Evalúa la condición antes de continuar.
        if int(sucursal)==1:
            # Ejecuta cur.execute.
            cur.execute('INSERT INTO central_cuentas (id_cuenta_global) VALUES (%s)',(identificador,))
            # Evalúa la condición antes de continuar.
            if tipo=='DEBITO':
                # Importa las dependencias necesarias para este módulo.
                from app.services.central_local import tarjeta
                # Ejecuta tarjeta.
                tarjeta(cur,{'id_tarjeta_global':str(uuid4()),'id_cuenta_global':identificador,'tipo':'DEBITO','ultimos_cuatro':str(secrets.randbelow(10000)).zfill(4)},usuario)
        else:
            # Importa las dependencias necesarias para este módulo.
            from app.services.estados_cuenta import _actualizar_otay
            # Ejecuta _actualizar_otay.
            _actualizar_otay(fila, 'ACTIVA')
        # Ejecuta self._auditar.
        self._auditar(cur,usuario,'REGISTRAR_CUENTA','directorio_cuentas',identificador)
        # Devuelve el resultado al código que llamó la función.
        return identificador

    # Define la función crear.
    def crear(self,modulo,valores,rol,id_usuario,sucursal=None):
        # Actualiza cfg.
        cfg=MODULOS[modulo]
        # Actualiza central.
        central=es_central(rol,sucursal)
        # Actualiza autorizado.
        autorizado=central or (rol=='GERENTE' and str(sucursal)=='2' and modulo in ('clientes','transferencias'))
        # Evalúa la condición antes de continuar.
        if not cfg.get('alta') or not autorizado:raise PermissionError('No autorizado para registrar')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza cols.
                cols=self._columnas(cur,cfg['tabla'])
                # Actualiza pk.
                pk=self._primera(cols,cfg['pk'])
                # Evalúa la condición antes de continuar.
                if not pk:raise EsquemaNoDisponible('No está la llave primaria esperada')
                # Actualiza fila.
                fila={pk:str(uuid4())}
                # Recorre los elementos de la colección.
                for campo,etiqueta,alternativas,tipo,oblig in cfg['campos']:
                    # Actualiza valor.
                    valor=str(valores.get(campo,'')).strip()
                    # Evalúa la condición antes de continuar.
                    if oblig and not valor:raise ValueError('Completa '+etiqueta)
                    # Evalúa la condición antes de continuar.
                    if not valor:continue
                    # Actualiza columna.
                    columna=self._primera(cols,alternativas)
                    # Evalúa la condición antes de continuar.
                    if not columna:
                        # Evalúa la condición antes de continuar.
                        if oblig:raise EsquemaNoDisponible('Falta columna: '+etiqueta)
                        # Continúa con la siguiente iteración.
                        continue
                    # Evalúa la condición antes de continuar.
                    if tipo=='decimal':
                        # Ejecuta el bloque con manejo de excepciones.
                        try: numero=Decimal(valor)
                        except InvalidOperation:raise ValueError('Monto inválido')
                        # Evalúa la condición antes de continuar.
                        if not numero.is_finite() or numero<=0 or numero>Decimal('9999999999999.99') or numero.as_tuple().exponent < -2:raise ValueError('Monto debe ser positivo y de dos decimales máximo')
                        # Actualiza valor.
                        valor=numero
                    elif tipo=='sucursal':
                        # Evalúa la condición antes de continuar.
                        if not valor.isdigit() or int(valor) not in sucursales_permitidas(rol,sucursal):raise PermissionError('La sucursal no está autorizada')
                        # Actualiza valor.
                        valor=int(valor)
                    elif tipo=='tipo_cuenta':
                        # Evalúa la condición antes de continuar.
                        if not valor.isdigit():raise ValueError('Tipo de cuenta inválido')
                        # Actualiza valor.
                        valor=int(valor)
                    elif tipo=='date':
                        # Ejecuta el bloque con manejo de excepciones.
                        try: date.fromisoformat(valor)
                        except ValueError:raise ValueError('Fecha inválida')
                    elif tipo=='text':
                        # Actualiza valor.
                        valor=self._validar_texto(campo,etiqueta,valor,cols[columna])
                    # Actualiza fila[columna].
                    fila[columna]=valor
                # Evalúa la condición antes de continuar.
                if modulo=='clientes':
                    # Actualiza branch.
                    branch=fila.get('id_sucursal_origen',fila.get('sucursal_registro'))
                    # Evalúa la condición antes de continuar.
                    if branch is None:raise EsquemaNoDisponible('Falta sucursal de origen')
                    # Actualiza tipo_inicial.
                    tipo_inicial=str(valores.get('tipo_cuenta_inicial','DEBITO')).upper().strip()
                    # Evalúa la condición antes de continuar.
                    if tipo_inicial != 'DEBITO':
                        # Interrumpe la operación y comunica el error.
                        raise ValueError('El producto inicial debe ser débito')
                    # Evalúa la condición antes de continuar.
                    if 'fecha_registro' in cols:fila['fecha_registro']=datetime.now()
                    # Evalúa la condición antes de continuar.
                    if 'estado_cliente' in cols:fila['estado_cliente']='ACTIVO'
                    elif 'activo' in cols:fila['activo']=1
                    # Evalúa la condición antes de continuar.
                    if 'nombre_completo' in cols:fila['nombre_completo']=' '.join(filter(None,[valores.get('nombre'),valores.get('apellido_paterno'),valores.get('apellido_materno')]))[:190]
                    # Ejecuta self._validar_acceso.
                    self._validar_acceso(valores)
                    # Evalúa la condición antes de continuar.
                    if fila.get('curp'):
                        # Ejecuta cur.execute.
                        cur.execute('SELECT 1 FROM directorio_clientes WHERE curp=%s',(fila['curp'],))
                        # Evalúa la condición antes de continuar.
                        if cur.fetchone():raise ValueError('Ya existe un cliente con esta CURP. Busca su registro en Clientes.')
                elif modulo=='transferencias':
                    # Actualiza origen.
                    origen=str(valores.get('origen',''))
                    # Actualiza destino.
                    destino=str(valores.get('destino',''))
                    # Evalúa la condición antes de continuar.
                    if origen==destino:raise ValueError('Origen y destino deben ser diferentes')
                    # Actualiza cu_cols.
                    cu_cols=self._columnas(cur,'directorio_cuentas')
                    # Actualiza cu_pk.
                    cu_pk=self._primera(cu_cols,('id_cuenta_global','id_cuenta'))
                    # Ejecuta cur.execute.
                    cur.execute(f'SELECT `{cu_pk}` AS id, id_sucursal FROM directorio_cuentas WHERE `{cu_pk}` IN (%s,%s)',(origen,destino))
                    # Actualiza cuentas.
                    cuentas=cur.fetchall()
                    # Evalúa la condición antes de continuar.
                    if len(cuentas)!=2:raise ValueError('Las dos cuentas deben existir')
                    # Recorre los elementos de la colección.
                    for cuenta in cuentas:
                        # Actualiza nombre.
                        nombre='origen' if str(cuenta['id'])==origen else 'destino'
                        # Actualiza fk.
                        fk=self._primera(cols,(f'id_sucursal_{nombre}',f'sucursal_{nombre}'))
                        # Evalúa la condición antes de continuar.
                        if fk:fila[fk]=cuenta['id_sucursal']
                    # Evalúa la condición antes de continuar.
                    if 'estado' in cols:fila['estado']='PENDIENTE'
                    # Evalúa la condición antes de continuar.
                    if 'fecha_creacion' in cols:fila['fecha_creacion']=datetime.now()
                    # Evalúa la condición antes de continuar.
                    if 'referencia' in cols and not fila.get('referencia'):fila['referencia']='BMT-'+uuid4().hex[:15].upper()
                    # Evalúa la condición antes de continuar.
                    if 'id_usuario_solicitante' in cols:fila['id_usuario_solicitante']=id_usuario
                # Actualiza columnas.
                columnas=list(fila)
                # Ejecuta cur.execute.
                cur.execute(f'INSERT INTO `{cfg["tabla"]}` ('+','.join('`'+c+'`' for c in columnas)+') VALUES ('+','.join(['%s']*len(columnas))+')',tuple(fila.values()))
                # Evalúa la condición antes de continuar.
                if modulo=='clientes':
                    # Ejecuta self._insertar_acceso.
                    self._insertar_acceso(cur,fila[pk],valores)
                # Actualiza cuentas.
                cuentas=[]
                # Evalúa la condición antes de continuar.
                if modulo=='clientes':
                    # Cliente y su primera cuenta se crean dentro de una misma transacción.
                    cuentas=[self._crear_cuenta_local(cur,fila[pk],branch,
                        tipo_inicial,id_usuario)]
                # Ejecuta self._auditar.
                self._auditar(cur,id_usuario,'REGISTRAR_'+modulo.upper(),cfg['tabla'],str(fila[pk]))
                # Ejecuta cn.commit.
                cn.commit()
                # Devuelve el resultado al código que llamó la función.
                return {'id':fila[pk],'cuentas':cuentas,
                        'sucursal':int(branch) if modulo=='clientes' else None,
                        'solicitud_credito':modulo=='clientes' and tipo_inicial=='CREDITO',
                        'id_cliente':fila[pk] if modulo=='clientes' else None}
            except Exception:
                # Ejecuta cn.rollback.
                cn.rollback();raise
            finally:cur.close()

    # Define la función cambiar estado.
    def cambiar_estado(self,modulo,identificador,nuevo,id_usuario):
        """Cambios administrativos; nunca permite cambiar saldos ni aplicar fondos."""
        # Evalúa la condición antes de continuar.
        if modulo not in {'clientes','cuentas','sucursales','usuarios','empleados'}:raise PermissionError('No se puede editar este módulo')
        # Actualiza cfg.
        cfg=MODULOS[modulo]
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza cols.
                cols=self._columnas(cur,cfg['tabla'])
                # Actualiza pk.
                pk=self._primera(cols,cfg['pk'])
                # Actualiza estado.
                estado=self._estado_columna(cols)
                # Evalúa la condición antes de continuar.
                if not estado:raise EsquemaNoDisponible('No existe columna de estado')
                # Evalúa la condición antes de continuar.
                if modulo=='cuentas':
                    # Interrumpe la operación y comunica el error.
                    raise PermissionError('Usa el servicio de estados de cuenta que confirma la sucursal.')
                elif estado=='activo':permitidos={'0','1'}
                elif modulo=='sucursales':permitidos={'ACTIVA','INACTIVA'}
                else:permitidos={'ACTIVO','INACTIVO'}
                # Evalúa la condición antes de continuar.
                if nuevo not in permitidos:raise ValueError('Estado no permitido para este módulo')
                # Actualiza tipo_sql.
                tipo_sql=str(cols[estado].get('Type',''))
                # Evalúa la condición antes de continuar.
                if tipo_sql.lower().startswith('enum(') and nuevo not in re.findall(r"'([^']*)'",tipo_sql):
                    # Interrumpe la operación y comunica el error.
                    raise ValueError('Este estado no está admitido por la base de datos actual.')
                # Evalúa la condición antes de continuar.
                if modulo=='usuarios' and str(identificador)==str(id_usuario) and nuevo in ('INACTIVO','0'):
                    # Interrumpe la operación y comunica el error.
                    raise ValueError('No puedes deshabilitar tu propio usuario')
                # Ejecuta cur.execute.
                cur.execute(f'UPDATE `{cfg["tabla"]}` SET `{estado}`=%s WHERE `{pk}`=%s',(int(nuevo) if estado=='activo' else nuevo,identificador))
                # Evalúa la condición antes de continuar.
                if cur.rowcount!=1:raise ValueError('Registro no encontrado')
                # Ejecuta self._auditar.
                self._auditar(cur,id_usuario,'CAMBIAR_ESTADO',cfg['tabla'],str(identificador))
                # Ejecuta cn.commit.
                cn.commit()
            except Exception:cn.rollback();raise
            finally:cur.close()

    # Define la función  validar acceso.
    @staticmethod
    def _validar_acceso(valores):
        # Actualiza correo.
        correo=str(valores.get('correo_acceso','')).strip()
        # Actualiza usuario.
        usuario=str(valores.get('usuario_acceso','')).strip()
        # Actualiza clave.
        clave=valores.get('password','')
        # Evalúa la condición antes de continuar.
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',correo) or len(correo)>150:
            # Interrumpe la operación y comunica el error.
            raise ValueError('Escribe un correo de acceso válido.')
        # Evalúa la condición antes de continuar.
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,50}',usuario):
            # Interrumpe la operación y comunica el error.
            raise ValueError('Escribe un usuario sin espacios (letras, números, punto, guion).')
        # Evalúa la condición antes de continuar.
        if not clave.strip() or len(clave)>128:
            # Interrumpe la operación y comunica el error.
            raise ValueError('Escribe una contraseña no vacía de máximo 128 caracteres.')
        # Evalúa la condición antes de continuar.
        if clave != valores.get('confirmar_password',''):
            # Interrumpe la operación y comunica el error.
            raise ValueError('Las contraseñas no coinciden.')
        # Devuelve el resultado al código que llamó la función.
        return usuario,correo,clave

    # Define la función  insertar acceso.
    def _insertar_acceso(self,cur,cliente,valores):
        # Actualiza (usuario, correo, clave).
        usuario,correo,clave=self._validar_acceso(valores)
        # Ejecuta cur.execute.
        cur.execute('SELECT usuario,correo,id_cliente_global FROM usuarios WHERE usuario=%s OR correo=%s OR id_cliente_global=%s',(usuario,correo,cliente))
        # Recorre los elementos de la colección.
        for existente in cur.fetchall():
            # Evalúa la condición antes de continuar.
            if existente['id_cliente_global']==cliente:raise ValueError('El cliente ya tiene acceso al portal. Cambia su contraseña en Usuarios.')
            # Evalúa la condición antes de continuar.
            if existente['usuario'].casefold()==usuario.casefold():raise ValueError('Ese nombre de usuario ya está ocupado.')
            # Evalúa la condición antes de continuar.
            if existente['correo'].casefold()==correo.casefold():raise ValueError('Ese correo ya está registrado.')
            # Interrumpe la operación y comunica el error.
            raise ValueError('El usuario o correo ya existe.')
        # Ejecuta cur.execute.
        cur.execute("SELECT id_rol FROM roles WHERE UPPER(nombre)='CLIENTE' AND estado='ACTIVO' LIMIT 1")
        # Actualiza rol.
        rol=cur.fetchone()
        # Evalúa la condición antes de continuar.
        if not rol:raise ValueError('El rol CLIENTE no existe o está inactivo.')
        # Ejecuta cur.execute.
        cur.execute("INSERT INTO usuarios (id_rol,id_cliente_global,id_empleado_global,usuario,correo,password_hash,tipo_usuario,estado) VALUES (%s,%s,NULL,%s,%s,%s,'CLIENTE','ACTIVO')",(rol['id_rol'],cliente,usuario,correo,generate_password_hash(clave)))

    # Define la función crear acceso cliente.
    def crear_acceso_cliente(self,cliente,valores,rol,sucursal,id_usuario):
        # Evalúa la condición antes de continuar.
        if not es_central(rol,sucursal) and not (rol=='GERENTE' and str(sucursal)=='2'):
            # Interrumpe la operación y comunica el error.
            raise PermissionError('No autorizado')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT id_sucursal_origen FROM directorio_clientes WHERE id_cliente_global=%s FOR UPDATE',(cliente,))
                # Actualiza fila.
                fila=cur.fetchone()
                # Evalúa la condición antes de continuar.
                if not fila or fila['id_sucursal_origen'] not in sucursales_permitidas(rol,sucursal):raise PermissionError('Cliente fuera de tu sucursal')
                # Ejecuta self._insertar_acceso.
                self._insertar_acceso(cur,cliente,valores)
                # Ejecuta self._auditar.
                self._auditar(cur,id_usuario,'CREAR_PORTAL','usuarios',cliente)
                # Ejecuta cn.commit.
                cn.commit()
            except Exception:cn.rollback();raise
            finally:cur.close()

    # Define la función cambiar password.
    def cambiar_password(self,id_usuario_objetivo,clave,nombre_admin):
        # Evalúa la condición antes de continuar.
        if not clave.strip() or len(clave)>128:raise ValueError('Escribe una contraseña no vacía de máximo 128 caracteres')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('UPDATE usuarios SET password_hash=%s WHERE id_usuario=%s',(generate_password_hash(clave),id_usuario_objetivo))
                # Evalúa la condición antes de continuar.
                if cur.rowcount!=1:raise ValueError('Usuario no encontrado')
                # Ejecuta self._auditar.
                self._auditar(cur,nombre_admin,'RESTABLECER_CONTRASENA','usuarios',str(id_usuario_objetivo))
                # Ejecuta cn.commit.
                cn.commit()
            except Exception:cn.rollback();raise
            finally:cur.close()

    # Define la función  auditar.
    def _auditar(self,cur,usuario,accion,tabla,identificador):
        """Auditoría central tolerante a diferencias de nombres, sin perder FK."""
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Actualiza cols.
            cols=self._columnas(cur,'auditoria')
            # Actualiza data.
            data={'accion':accion}
            # Evalúa la condición antes de continuar.
            if 'id_evento_global' in cols:data['id_evento_global']=str(uuid4())
            elif 'id_auditoria' in cols:
                # Actualiza tipo.
                tipo=cols['id_auditoria'].get('Extra','') if isinstance(cols['id_auditoria'],dict) else ''
                # Evalúa la condición antes de continuar.
                if 'auto_increment' not in str(tipo).lower():data['id_auditoria']=str(uuid4())
            # Evalúa la condición antes de continuar.
            if 'id_usuario' in cols:data['id_usuario']=usuario
            # Evalúa la condición antes de continuar.
            if 'tabla_afectada' in cols:data['tabla_afectada']=tabla
            # Evalúa la condición antes de continuar.
            if 'entidad' in cols:data['entidad']=tabla
            # Evalúa la condición antes de continuar.
            if 'id_registro' in cols:data['id_registro']=identificador
            # Evalúa la condición antes de continuar.
            if 'id_entidad' in cols:data['id_entidad']=identificador
            # Evalúa la condición antes de continuar.
            if 'id_evento_global' not in cols and 'id_auditoria' not in cols:return
            # Evitar registros silenciosamente inválidos en esquemas diferentes.
            keys=list(data)
            # Ejecuta cur.execute.
            cur.execute('INSERT INTO auditoria ('+','.join('`'+k+'`' for k in keys)+') VALUES ('+','.join(['%s']*len(keys))+')',tuple(data.values()))
        except Exception:
            # Ejecuta LOG.warning.
            LOG.warning('No fue posible escribir auditoría en el esquema actual',exc_info=True)

    # Define la función solicitar transferencia cliente.
    def solicitar_transferencia_cliente(self,id_usuario,id_origen,numero_destino,monto_texto):
        """Registra SOLICITUD; no traslada fondos ni descuenta saldos."""
        # Ejecuta el bloque con manejo de excepciones.
        try:monto=Decimal(str(monto_texto))
        except (InvalidOperation,ValueError,TypeError):raise ValueError('Monto inválido')
        # Evalúa la condición antes de continuar.
        if not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:
            # Interrumpe la operación y comunica el error.
            raise ValueError('Monto inválido')
        # Evalúa la condición antes de continuar.
        if not re.fullmatch(r'[0-9]{8,20}',numero_destino):raise ValueError('Número de cuenta destino inválido')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            # Actualiza cur.
            cur=cn.cursor(dictionary=True)
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Ejecuta cur.execute.
                cur.execute('SELECT id_cliente_global FROM usuarios WHERE id_usuario=%s',(id_usuario,))
                # Actualiza cliente.
                cliente=cur.fetchone()
                # Evalúa la condición antes de continuar.
                if not cliente or not cliente['id_cliente_global']:raise PermissionError('No tienes un cliente asociado')
                # Ejecuta cur.execute.
                cur.execute('SELECT id_cuenta_global,id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s AND id_cliente_global=%s',(id_origen,cliente['id_cliente_global']))
                # Actualiza origen.
                origen=cur.fetchone()
                # Evalúa la condición antes de continuar.
                if not origen or origen['estatus']!='ACTIVA':raise PermissionError('No tienes acceso a esta cuenta o no está activa')
                # Ejecuta cur.execute.
                cur.execute('SELECT id_cuenta_global,id_sucursal,estatus FROM directorio_cuentas WHERE numero_cuenta=%s',(numero_destino,))
                # Actualiza destino.
                destino=cur.fetchone()
                # Evalúa la condición antes de continuar.
                if not destino or destino['estatus']!='ACTIVA':raise ValueError('Cuenta destino no disponible')
                # Evalúa la condición antes de continuar.
                if str(origen['id_cuenta_global'])==str(destino['id_cuenta_global']):raise ValueError('La cuenta destino debe ser distinta')
                # Actualiza columnas.
                columnas=self._columnas(cur,'transferencias')
                # Actualiza pk.
                pk=self._primera(columnas,MODULOS['transferencias']['pk'])
                # Evalúa la condición antes de continuar.
                if not pk:raise EsquemaNoDisponible('No existe clave de transferencias')
                # Actualiza datos.
                datos={pk:str(uuid4())}
                # Recorre los elementos de la colección.
                for nombre,valor,alternativas in [
                    ('origen',id_origen,('cuenta_origen_global','id_cuenta_origen','id_cuenta_global_origen')),
                    ('destino',destino['id_cuenta_global'],('cuenta_destino_global','id_cuenta_destino','id_cuenta_global_destino')),
                    ('sucursal origen',origen['id_sucursal'],('id_sucursal_origen','sucursal_origen')),
                    ('sucursal destino',destino['id_sucursal'],('id_sucursal_destino','sucursal_destino')),
                    ('monto',monto,('monto',))]:
                    # Actualiza col.
                    col=self._primera(columnas,alternativas)
                    # Evalúa la condición antes de continuar.
                    if not col:raise EsquemaNoDisponible('Falta campo de transferencia: '+nombre)
                    # Actualiza datos[col].
                    datos[col]=valor
                # Evalúa la condición antes de continuar.
                if 'estado' in columnas:datos['estado']='PENDIENTE'
                # Evalúa la condición antes de continuar.
                if 'referencia' in columnas:datos['referencia']='BMT-'+uuid4().hex[:15].upper()
                # Evalúa la condición antes de continuar.
                if 'fecha_creacion' in columnas:datos['fecha_creacion']=datetime.now()
                # Evalúa la condición antes de continuar.
                if 'id_usuario_solicitante' in columnas:datos['id_usuario_solicitante']=id_usuario
                # Actualiza campos.
                campos=list(datos)
                # Ejecuta cur.execute.
                cur.execute('INSERT INTO transferencias ('+','.join('`'+c+'`' for c in campos)+') VALUES ('+','.join(['%s']*len(campos))+')',tuple(datos.values()))
                # Ejecuta self._auditar.
                self._auditar(cur,id_usuario,'SOLICITUD_TRANSFERENCIA','transferencias',datos[pk])
                # Ejecuta cn.commit.
                cn.commit()
                # Devuelve el resultado al código que llamó la función.
                return datos[pk]
            except Exception:cn.rollback();raise
            finally:cur.close()
