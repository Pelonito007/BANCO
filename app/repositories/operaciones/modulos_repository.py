"""Acceso controlado a las 14 tablas de Banco Central.

Las operaciones de dinero NO se ejecutan contra directorios ni réplicas.
Todas las columnas y tablas usadas en SQL proceden de este catálogo estático.
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4
import logging
import re
import secrets
from werkzeug.security import generate_password_hash
from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.services.seguridad.alcance import es_central, sucursales_permitidas
from app.repositories.sucursales.vistas_directorio import FUENTES, proyeccion, sucursal as etiqueta_sucursal, nombre as nombre_completo

LOG = logging.getLogger(__name__)

class EsquemaNoDisponible(Exception):
    pass

# (nombre form, texto, alternativas DB, tipo, obligatorio)
def f(nombre, etiqueta, columnas, tipo='text', obligatorio=True):
    return (nombre, etiqueta, tuple(columnas.split('|')), tipo, obligatorio)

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

TABLAS = {cfg['tabla'] for cfg in MODULOS.values()}
# Ocultar contraseñas incluso si aparecen nuevas columnas por compatibilidad.
SECRETOS = {'password_hash','password','token','secret','cvv','numero_tarjeta','numero_completo'}

class ModulosRepository:
    def __init__(self, conexion=None):
        self.conexion=conexion or ConexionMySQL()

    @staticmethod
    def _columnas(cur, tabla):
        if tabla not in TABLAS: raise ValueError('Tabla no permitida')
        cur.execute(f'SHOW COLUMNS FROM `{tabla}`')
        filas=cur.fetchall()
        return {r['Field'] if isinstance(r,dict) else r[0]:r for r in filas}

    @staticmethod
    def _primera(cols, opciones):
        return next((a for a in opciones if a in cols),None)

    @staticmethod
    def _estado_columna(cols):
        return next((c for c in ('estado_cliente','estado_empleado','estado_sucursal','estatus','estado','activo') if c in cols),None)

    def listar(self, modulo, rol, sucursal=None, buscar=''):
        cfg=MODULOS[modulo]
        if rol not in cfg['roles']:raise PermissionError('No autorizado')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cols=self._columnas(cur,cfg['tabla'])
                disponibles=[c for c in cols if c.lower() not in SECRETOS and not any(x in c.lower() for x in ('password','cvv'))]
                # No SELECT * de credenciales ni PIN.
                where=[];params=[]
                if not es_central(rol,sucursal):
                    if str(sucursal) not in ('1','2'):return []
                    fk=self._primera(cols,('id_sucursal','id_sucursal_origen','sucursal_registro'))
                    if fk:
                        if modulo=='transferencias' and 'id_sucursal_destino' in cols and fk=='id_sucursal_origen':
                            where.append('(`id_sucursal_origen`=%s OR `id_sucursal_destino`=%s)')
                            params.extend((int(sucursal),int(sucursal)))
                        else:
                            where.append(f'`{fk}`=%s');params.append(int(sucursal))
                    elif modulo in ('movimientos','tarjetas'):
                        where.append(f'EXISTS (SELECT 1 FROM directorio_cuentas c WHERE c.id_cuenta_global=`{cfg["tabla"]}`.id_cuenta_global AND c.id_sucursal=%s)')
                        params.append(int(sucursal))
                    elif modulo=='creditos':
                        where.append('EXISTS (SELECT 1 FROM replica_tarjetas t JOIN directorio_cuentas c ON c.id_cuenta_global=t.id_cuenta_global WHERE t.id_tarjeta_global=replica_creditos_tarjeta.id_tarjeta_global AND c.id_sucursal=%s)')
                        params.append(int(sucursal))
                    else:return []
                else:
                    # No exponer antiguas terceras sucursales aunque sigan en MySQL.
                    col_sucursal=self._primera(cols,('id_sucursal','id_sucursal_origen','sucursal_registro'))
                    if col_sucursal:
                        if modulo == 'auditoria':
                            # Incluir eventos globales sin sucursal asignada.
                            where.append(f'(`{col_sucursal}` IN (1,2) OR `{col_sucursal}` IS NULL)')
                        else:
                            where.append(f'`{col_sucursal}` IN (1,2)')
                base=f'`{cfg["tabla"]}`'
                # Calificar filtros originales antes de agregar los JOIN.
                where=[re.sub(r'(?<![.\w])`(id_sucursal(?:_origen|_destino)?|sucursal_registro)`',lambda m:base+'.'+m.group(0),w) for w in where]
                joins, etiquetas, extras=proyeccion(modulo,cfg['tabla'])
                for c in ('id_sucursal','id_sucursal_origen','id_sucursal_destino','sucursal_registro'):
                    if c in cols and modulo!='sucursales':
                        etiquetas[{'id_sucursal':'sucursal','id_sucursal_origen':'sucursal_origen','id_sucursal_destino':'sucursal_destino','sucursal_registro':'sucursal'}[c]]=etiqueta_sucursal(base+'.`'+c+'`')
                if modulo=='sucursales':
                    etiquetas['nombre']=etiqueta_sucursal(base+'.id_sucursal')
                    etiquetas['codigo_sucursal']="CASE "+base+".id_sucursal WHEN 1 THEN 'BMT Central' ELSE 'BMT Otay' END"
                if modulo=='usuarios':where.append('(COALESCE(p.id_sucursal_origen,e.id_sucursal) IN (1,2) OR (e.id_sucursal IS NULL AND ro.nombre=\'ADMINISTRADOR\'))')
                if modulo=='clientes' and not es_central(rol,sucursal):
                    etiquetas['cuentas']=etiquetas['cuentas'].replace('dc.id_sucursal IN (1,2)',f'dc.id_sucursal={int(sucursal)}')
                    extras=[e.replace('dc.id_sucursal IN (1,2)',f'dc.id_sucursal={int(sucursal)}') for e in extras]
                if buscar:
                    expresiones=[base+'.`'+c+'`' for c in ('nombre','apellido_paterno','apellido_materno','numero_cuenta','usuario','correo','referencia','curp','rfc') if c in cols]
                    expresiones += list(etiquetas.values())
                    filtros=[f'({e}) LIKE %s' for e in expresiones]+extras
                    if filtros:
                        where.append('('+' OR '.join(filtros)+')')
                        params += ['%'+buscar[:80]+'%']*len(filtros)
                orden=self._primera(cols,('fecha_hora','fecha_movimiento','fecha_registro','fecha_creacion','id_sucursal','id_usuario')) or next(iter(cols))
                fuente='('+FUENTES[modulo]+') AS '+base if modulo in FUENTES else base
                sql='SELECT '+','.join([base+'.`'+c+'`' for c in disponibles if c not in etiquetas]+[e+' AS `'+k+'`' for k,e in etiquetas.items()])+f' FROM {fuente} '+' '.join(joins)
                if where:sql+=' WHERE '+' AND '.join(where)
                sql+=f' ORDER BY {base}.`{orden}` DESC LIMIT 200'
                cur.execute(sql,tuple(params))
                filas=cur.fetchall()
                if modulo=='clientes' and filas:
                    ids=[r['id_cliente_global'] for r in filas]
                    filtro='id_sucursal IN (1,2)' if es_central(rol,sucursal) else 'id_sucursal=%s'
                    cur.execute('SELECT id_cliente_global,numero_cuenta FROM directorio_cuentas WHERE '+filtro+' AND id_cliente_global IN ('+','.join(['%s']*len(ids))+') ORDER BY numero_cuenta',tuple(([] if es_central(rol,sucursal) else [int(sucursal)])+ids))
                    cuentas={}
                    for c in cur.fetchall():cuentas.setdefault(c['id_cliente_global'],[]).append(c['numero_cuenta'])
                    for r in filas:r['cuentas']=', '.join(cuentas.get(r['id_cliente_global'],[])) or 'Sin cuentas'
                return filas
            finally:cur.close()

    def opciones(self, rol='ADMINISTRADOR', sucursal=None):
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute('SELECT id_sucursal, nombre FROM sucursales WHERE id_sucursal IN (1,2) ORDER BY id_sucursal')
                alcance=sucursales_permitidas(rol,sucursal)
                su=[{'id_sucursal':r['id_sucursal'], 'nombre':'Banco Central' if int(r['id_sucursal'])==1 else 'Sucursal Otay'} for r in cur.fetchall() if int(r['id_sucursal']) in alcance]
                cols=self._columnas(cur,'directorio_clientes')
                pk=self._primera(cols,('id_cliente_global','id_cliente'))
                nombre=self._primera(cols,('nombre','nombre_completo'))
                fk=self._primera(cols,('id_sucursal_origen','sucursal_registro'))
                if not pk or not nombre or not fk:raise EsquemaNoDisponible('Faltan columnas del cliente')
                filtro=f' WHERE `{fk}` IN (1,2)' if es_central(rol,sucursal) else f' WHERE `{fk}`=%s'
                params=() if es_central(rol,sucursal) else (int(sucursal),)
                cur.execute(f"SELECT `{pk}` AS id, CONCAT_WS(' · ',CONCAT_WS(' ',`{nombre}`,apellido_paterno,apellido_materno),COALESCE(NULLIF(curp,''),RIGHT(CAST(`{pk}` AS CHAR),8))) AS nombre, `{fk}` AS id_sucursal FROM directorio_clientes"+filtro+f' ORDER BY `{nombre}` LIMIT 500',params)
                cli=cur.fetchall()
                cur.execute('SELECT id_tipo_cuenta AS id, nombre FROM tipos_cuenta ORDER BY nombre')
                tc=cur.fetchall()
                return {'sucursal':su,'cliente':cli,'tipo_cuenta':tc}
            finally:cur.close()

    @staticmethod
    def _validar_texto(campo, etiqueta, valor, metadatos):
        tipo_sql = str(metadatos.get('Type', '')).lower()
        limite_sql = re.match(r'(?:var)?char\((\d+)\)', tipo_sql)
        limite = min(120, int(limite_sql.group(1))) if limite_sql else 120
        if campo in ('rfc', 'curp'):
            valor = valor.strip().upper()
            longitudes = (12, 13) if campo == 'rfc' else (18,)
            if len(valor) not in longitudes or not re.fullmatch(r'[A-Z0-9Ñ&]+', valor):
                raise ValueError(etiqueta + (' debe tener 12 o 13 caracteres.' if campo == 'rfc' else ' debe tener 18 caracteres.'))
        if len(valor) > limite:
            raise ValueError(f'{etiqueta} excede el máximo de {limite} caracteres admitidos por MySQL.')
        return valor

    @staticmethod
    def _estado_apertura(metadatos):
        tipo = str(metadatos.get('Type', ''))
        if tipo.lower().startswith(('enum(', 'set(')):
            opciones = re.findall(r"'([^']*)'", tipo)
            if 'ACTIVA' not in opciones:
                raise EsquemaNoDisponible('El estatus de cuenta no admite ACTIVA; revisa SHOW COLUMNS.')
            return 'ACTIVA'
        longitud = re.match(r'(?:var)?char\((\d+)\)', tipo.lower())
        if longitud and int(longitud.group(1)) < len('ACTIVA'):
            raise EsquemaNoDisponible('La columna de estado no admite ACTIVA.')
        return 'ACTIVA'

    def _crear_cuenta_local(self,cur,id_cliente,sucursal,tipo,usuario):
        """Registra una cuenta ACTIVA; Otay debe confirmar antes del commit local."""
        if int(sucursal) not in (1,2) or tipo != 'DEBITO':
            raise ValueError('Sucursal o tipo de cuenta no permitido')
        cur.execute('SELECT id_tipo_cuenta FROM tipos_cuenta WHERE UPPER(nombre)=%s LIMIT 1',(tipo,))
        encontrado=cur.fetchone()
        if not encontrado:raise EsquemaNoDisponible('Falta '+tipo+' en el catálogo tipos_cuenta')
        # Serialize account creation for this customer, including concurrent requests.
        cur.execute('SELECT id_cliente_global FROM directorio_clientes WHERE id_cliente_global=%s FOR UPDATE',(id_cliente,))
        if not cur.fetchone():raise ValueError('Cliente inexistente')
        cur.execute('SELECT id_cuenta_global FROM directorio_cuentas WHERE id_cliente_global=%s AND id_sucursal=%s AND id_tipo_cuenta=%s AND estatus<>%s FOR UPDATE',(id_cliente,sucursal,encontrado['id_tipo_cuenta'],'CANCELADA'))
        if cur.fetchone():raise ValueError('El cliente ya tiene una cuenta de '+tipo.lower()+' en esta sucursal')
        cols=self._columnas(cur,'directorio_cuentas')
        pk=self._primera(cols,MODULOS['cuentas']['pk'])
        if not pk or not {'numero_cuenta','id_cliente_global','id_sucursal','id_tipo_cuenta'}.issubset(cols):
            raise EsquemaNoDisponible('El directorio de cuentas no tiene columnas necesarias')
        numero=None
        for _ in range(8):
            candidato='28'+str(secrets.randbelow(10**12)).zfill(12)
            cur.execute('SELECT 1 FROM directorio_cuentas WHERE numero_cuenta=%s',(candidato,))
            if not cur.fetchone():numero=candidato;break
        if not numero:raise ValueError('No se pudo asignar número de cuenta único')
        identificador=str(uuid4())
        fila={pk:identificador, 'numero_cuenta':numero,'id_cliente_global':id_cliente,
              'id_sucursal':int(sucursal),'id_tipo_cuenta':encontrado['id_tipo_cuenta']}
        if 'fecha_apertura' in cols:fila['fecha_apertura']=date.today()
        if 'fecha_registro' in cols:fila['fecha_registro']=datetime.now()
        if 'estatus' in cols:fila['estatus']=self._estado_apertura(cols['estatus'])
        elif 'estado' in cols:fila['estado']=self._estado_apertura(cols['estado'])
        else:raise EsquemaNoDisponible('Falta estatus de cuenta')
        columnas=list(fila)
        cur.execute('INSERT INTO directorio_cuentas ('+','.join('`'+k+'`' for k in columnas)+') VALUES ('+','.join(['%s']*len(columnas))+')',tuple(fila.values()))
        if int(sucursal)==1:
            cur.execute('INSERT INTO central_cuentas (id_cuenta_global) VALUES (%s)',(identificador,))
            if tipo=='DEBITO':
                from app.services.sucursales.central_local import tarjeta
                tarjeta(cur,{'id_tarjeta_global':str(uuid4()),'id_cuenta_global':identificador,'tipo':'DEBITO','ultimos_cuatro':str(secrets.randbelow(10000)).zfill(4)},usuario)
        else:
            from app.services.operaciones.estados_cuenta import _actualizar_otay
            _actualizar_otay(fila, 'ACTIVA')
        self._auditar(cur,usuario,'REGISTRAR_CUENTA','directorio_cuentas',identificador)
        return identificador

    def crear(self,modulo,valores,rol,id_usuario,sucursal=None):
        cfg=MODULOS[modulo]
        central=es_central(rol,sucursal)
        autorizado=central or (rol=='GERENTE' and str(sucursal)=='2' and modulo in ('clientes','transferencias'))
        if not cfg.get('alta') or not autorizado:raise PermissionError('No autorizado para registrar')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cols=self._columnas(cur,cfg['tabla'])
                pk=self._primera(cols,cfg['pk'])
                if not pk:raise EsquemaNoDisponible('No está la llave primaria esperada')
                fila={pk:str(uuid4())}
                for campo,etiqueta,alternativas,tipo,oblig in cfg['campos']:
                    valor=str(valores.get(campo,'')).strip()
                    if oblig and not valor:raise ValueError('Completa '+etiqueta)
                    if not valor:continue
                    columna=self._primera(cols,alternativas)
                    if not columna:
                        if oblig:raise EsquemaNoDisponible('Falta columna: '+etiqueta)
                        # Continúa con la siguiente iteración.
                        continue
                    if tipo=='decimal':
                        try: numero=Decimal(valor)
                        except InvalidOperation:raise ValueError('Monto inválido')
                        if not numero.is_finite() or numero<=0 or numero>Decimal('9999999999999.99') or numero.as_tuple().exponent < -2:raise ValueError('Monto debe ser positivo y de dos decimales máximo')
                        valor=numero
                    elif tipo=='sucursal':
                        if not valor.isdigit() or int(valor) not in sucursales_permitidas(rol,sucursal):raise PermissionError('La sucursal no está autorizada')
                        valor=int(valor)
                    elif tipo=='tipo_cuenta':
                        if not valor.isdigit():raise ValueError('Tipo de cuenta inválido')
                        valor=int(valor)
                    elif tipo=='date':
                        try: date.fromisoformat(valor)
                        except ValueError:raise ValueError('Fecha inválida')
                    elif tipo=='text':
                        valor=self._validar_texto(campo,etiqueta,valor,cols[columna])
                    fila[columna]=valor
                if modulo=='clientes':
                    branch=fila.get('id_sucursal_origen',fila.get('sucursal_registro'))
                    if branch is None:raise EsquemaNoDisponible('Falta sucursal de origen')
                    tipo_inicial=str(valores.get('tipo_cuenta_inicial','DEBITO')).upper().strip()
                    if tipo_inicial != 'DEBITO':
                        raise ValueError('El producto inicial debe ser débito')
                    if 'fecha_registro' in cols:fila['fecha_registro']=datetime.now()
                    if 'estado_cliente' in cols:fila['estado_cliente']='ACTIVO'
                    elif 'activo' in cols:fila['activo']=1
                    if 'nombre_completo' in cols:fila['nombre_completo']=' '.join(filter(None,[valores.get('nombre'),valores.get('apellido_paterno'),valores.get('apellido_materno')]))[:190]
                    self._validar_acceso(valores)
                    if fila.get('curp'):
                        cur.execute('SELECT 1 FROM directorio_clientes WHERE curp=%s',(fila['curp'],))
                        if cur.fetchone():raise ValueError('Ya existe un cliente con esta CURP. Busca su registro en Clientes.')
                elif modulo=='transferencias':
                    origen=str(valores.get('origen',''))
                    destino=str(valores.get('destino',''))
                    if origen==destino:raise ValueError('Origen y destino deben ser diferentes')
                    cu_cols=self._columnas(cur,'directorio_cuentas')
                    cu_pk=self._primera(cu_cols,('id_cuenta_global','id_cuenta'))
                    cur.execute(f'SELECT `{cu_pk}` AS id, id_sucursal FROM directorio_cuentas WHERE `{cu_pk}` IN (%s,%s)',(origen,destino))
                    cuentas=cur.fetchall()
                    if len(cuentas)!=2:raise ValueError('Las dos cuentas deben existir')
                    for cuenta in cuentas:
                        nombre='origen' if str(cuenta['id'])==origen else 'destino'
                        fk=self._primera(cols,(f'id_sucursal_{nombre}',f'sucursal_{nombre}'))
                        if fk:fila[fk]=cuenta['id_sucursal']
                    if 'estado' in cols:fila['estado']='PENDIENTE'
                    if 'fecha_creacion' in cols:fila['fecha_creacion']=datetime.now()
                    if 'referencia' in cols and not fila.get('referencia'):fila['referencia']='BMT-'+uuid4().hex[:15].upper()
                    if 'id_usuario_solicitante' in cols:fila['id_usuario_solicitante']=id_usuario
                columnas=list(fila)
                cur.execute(f'INSERT INTO `{cfg["tabla"]}` ('+','.join('`'+c+'`' for c in columnas)+') VALUES ('+','.join(['%s']*len(columnas))+')',tuple(fila.values()))
                if modulo=='clientes':
                    self._insertar_acceso(cur,fila[pk],valores)
                cuentas=[]
                if modulo=='clientes':
                    # Cliente y su primera cuenta se crean dentro de una misma transacción.
                    cuentas=[self._crear_cuenta_local(cur,fila[pk],branch,
                        tipo_inicial,id_usuario)]
                self._auditar(cur,id_usuario,'REGISTRAR_'+modulo.upper(),cfg['tabla'],str(fila[pk]))
                cn.commit()
                return {'id':fila[pk],'cuentas':cuentas,
                        'sucursal':int(branch) if modulo=='clientes' else None,
                        'solicitud_credito':modulo=='clientes' and tipo_inicial=='CREDITO',
                        'id_cliente':fila[pk] if modulo=='clientes' else None}
            except Exception:
                cn.rollback();raise
            finally:cur.close()

    def cambiar_estado(self,modulo,identificador,nuevo,id_usuario):
        """Cambios administrativos; nunca permite cambiar saldos ni aplicar fondos."""
        if modulo not in {'clientes','cuentas','sucursales','usuarios','empleados'}:raise PermissionError('No se puede editar este módulo')
        cfg=MODULOS[modulo]
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cols=self._columnas(cur,cfg['tabla'])
                pk=self._primera(cols,cfg['pk'])
                estado=self._estado_columna(cols)
                if not estado:raise EsquemaNoDisponible('No existe columna de estado')
                if modulo=='cuentas':
                    raise PermissionError('Usa el servicio de estados de cuenta que confirma la sucursal.')
                elif estado=='activo':permitidos={'0','1'}
                elif modulo=='sucursales':permitidos={'ACTIVA','INACTIVA'}
                else:permitidos={'ACTIVO','INACTIVO'}
                if nuevo not in permitidos:raise ValueError('Estado no permitido para este módulo')
                tipo_sql=str(cols[estado].get('Type',''))
                if tipo_sql.lower().startswith('enum(') and nuevo not in re.findall(r"'([^']*)'",tipo_sql):
                    raise ValueError('Este estado no está admitido por la base de datos actual.')
                if modulo=='usuarios' and str(identificador)==str(id_usuario) and nuevo in ('INACTIVO','0'):
                    raise ValueError('No puedes deshabilitar tu propio usuario')
                cur.execute(f'UPDATE `{cfg["tabla"]}` SET `{estado}`=%s WHERE `{pk}`=%s',(int(nuevo) if estado=='activo' else nuevo,identificador))
                if cur.rowcount!=1:raise ValueError('Registro no encontrado')
                self._auditar(cur,id_usuario,'CAMBIAR_ESTADO',cfg['tabla'],str(identificador))
                cn.commit()
            except Exception:cn.rollback();raise
            finally:cur.close()

    @staticmethod
    def _validar_acceso(valores):
        correo=str(valores.get('correo_acceso','')).strip()
        usuario=str(valores.get('usuario_acceso','')).strip()
        clave=valores.get('password','')
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',correo) or len(correo)>150:
            raise ValueError('Escribe un correo de acceso válido.')
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,50}',usuario):
            raise ValueError('Escribe un usuario sin espacios (letras, números, punto, guion).')
        if not clave.strip() or len(clave)>128:
            raise ValueError('Escribe una contraseña no vacía de máximo 128 caracteres.')
        if clave != valores.get('confirmar_password',''):
            raise ValueError('Las contraseñas no coinciden.')
        return usuario,correo,clave

    def _insertar_acceso(self,cur,cliente,valores):
        usuario,correo,clave=self._validar_acceso(valores)
        cur.execute('SELECT usuario,correo,id_cliente_global FROM usuarios WHERE usuario=%s OR correo=%s OR id_cliente_global=%s',(usuario,correo,cliente))
        for existente in cur.fetchall():
            if existente['id_cliente_global']==cliente:raise ValueError('El cliente ya tiene acceso al portal. Cambia su contraseña en Usuarios.')
            if existente['usuario'].casefold()==usuario.casefold():raise ValueError('Ese nombre de usuario ya está ocupado.')
            if existente['correo'].casefold()==correo.casefold():raise ValueError('Ese correo ya está registrado.')
            raise ValueError('El usuario o correo ya existe.')
        cur.execute("SELECT id_rol FROM roles WHERE UPPER(nombre)='CLIENTE' AND estado='ACTIVO' LIMIT 1")
        rol=cur.fetchone()
        if not rol:raise ValueError('El rol CLIENTE no existe o está inactivo.')
        cur.execute("INSERT INTO usuarios (id_rol,id_cliente_global,id_empleado_global,usuario,correo,password_hash,tipo_usuario,estado) VALUES (%s,%s,NULL,%s,%s,%s,'CLIENTE','ACTIVO')",(rol['id_rol'],cliente,usuario,correo,generate_password_hash(clave)))

    def crear_acceso_cliente(self,cliente,valores,rol,sucursal,id_usuario):
        if not es_central(rol,sucursal) and not (rol=='GERENTE' and str(sucursal)=='2'):
            raise PermissionError('No autorizado')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute('SELECT id_sucursal_origen FROM directorio_clientes WHERE id_cliente_global=%s FOR UPDATE',(cliente,))
                fila=cur.fetchone()
                if not fila or fila['id_sucursal_origen'] not in sucursales_permitidas(rol,sucursal):raise PermissionError('Cliente fuera de tu sucursal')
                self._insertar_acceso(cur,cliente,valores)
                self._auditar(cur,id_usuario,'CREAR_PORTAL','usuarios',cliente)
                cn.commit()
            except Exception:cn.rollback();raise
            finally:cur.close()

    def cambiar_password(self,id_usuario_objetivo,clave,nombre_admin):
        if not clave.strip() or len(clave)>128:raise ValueError('Escribe una contraseña no vacía de máximo 128 caracteres')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute('UPDATE usuarios SET password_hash=%s WHERE id_usuario=%s',(generate_password_hash(clave),id_usuario_objetivo))
                if cur.rowcount!=1:raise ValueError('Usuario no encontrado')
                self._auditar(cur,nombre_admin,'RESTABLECER_CONTRASENA','usuarios',str(id_usuario_objetivo))
                cn.commit()
            except Exception:cn.rollback();raise
            finally:cur.close()

    def _auditar(self,cur,usuario,accion,tabla,identificador):
        """Auditoría central tolerante a diferencias de nombres, sin perder FK."""
        try:
            cols=self._columnas(cur,'auditoria')
            data={'accion':accion}
            if 'id_evento_global' in cols:data['id_evento_global']=str(uuid4())
            elif 'id_auditoria' in cols:
                tipo=cols['id_auditoria'].get('Extra','') if isinstance(cols['id_auditoria'],dict) else ''
                if 'auto_increment' not in str(tipo).lower():data['id_auditoria']=str(uuid4())
            if 'id_usuario' in cols:data['id_usuario']=usuario

            # Identificar la sucursal del empleado que realiza la operación.
            if 'id_sucursal' in cols:
                cur.execute(
                    "SELECT CASE "
                    "WHEN e.id_sucursal IN (1,2) THEN e.id_sucursal "
                    "WHEN r.nombre='ADMINISTRADOR' THEN 1 "
                    "ELSE NULL END AS sucursal "
                    "FROM usuarios u "
                    "LEFT JOIN directorio_empleados e "
                    "ON e.id_empleado_global=u.id_empleado_global "
                    "LEFT JOIN roles r ON r.id_rol=u.id_rol "
                    "WHERE u.id_usuario=%s LIMIT 1",
                    (usuario,)
                )
                fila = cur.fetchone()
                if fila:
                    data['id_sucursal'] = fila['sucursal']

            if 'tabla_afectada' in cols:data['tabla_afectada']=tabla
            if 'entidad' in cols:data['entidad']=tabla
            if 'id_registro' in cols:data['id_registro']=identificador
            if 'id_entidad' in cols:data['id_entidad']=identificador
            if 'id_evento_global' not in cols and 'id_auditoria' not in cols:return
            # Evitar registros silenciosamente inválidos en esquemas diferentes.
            keys=list(data)
            cur.execute('INSERT INTO auditoria ('+','.join('`'+k+'`' for k in keys)+') VALUES ('+','.join(['%s']*len(keys))+')',tuple(data.values()))
        except Exception:
            LOG.warning('No fue posible escribir auditoría en el esquema actual',exc_info=True)

    def solicitar_transferencia_cliente(self,id_usuario,id_origen,numero_destino,monto_texto):
        """Registra SOLICITUD; no traslada fondos ni descuenta saldos."""
        try:monto=Decimal(str(monto_texto))
        except (InvalidOperation,ValueError,TypeError):raise ValueError('Monto inválido')
        if not monto.is_finite() or monto<=0 or monto>Decimal('9999999999999.99') or monto.as_tuple().exponent < -2:
            raise ValueError('Monto inválido')
        if not re.fullmatch(r'[0-9]{8,20}',numero_destino):raise ValueError('Número de cuenta destino inválido')
        # Administra el recurso mediante un contexto.
        with self.conexion.abrir() as cn:
            cur=cn.cursor(dictionary=True)
            try:
                cur.execute('SELECT id_cliente_global FROM usuarios WHERE id_usuario=%s',(id_usuario,))
                cliente=cur.fetchone()
                if not cliente or not cliente['id_cliente_global']:raise PermissionError('No tienes un cliente asociado')
                cur.execute('SELECT id_cuenta_global,id_sucursal,estatus FROM directorio_cuentas WHERE id_cuenta_global=%s AND id_cliente_global=%s',(id_origen,cliente['id_cliente_global']))
                origen=cur.fetchone()
                if not origen or origen['estatus']!='ACTIVA':raise PermissionError('No tienes acceso a esta cuenta o no está activa')
                cur.execute('SELECT id_cuenta_global,id_sucursal,estatus FROM directorio_cuentas WHERE numero_cuenta=%s',(numero_destino,))
                destino=cur.fetchone()
                if not destino or destino['estatus']!='ACTIVA':raise ValueError('Cuenta destino no disponible')
                if str(origen['id_cuenta_global'])==str(destino['id_cuenta_global']):raise ValueError('La cuenta destino debe ser distinta')
                columnas=self._columnas(cur,'transferencias')
                pk=self._primera(columnas,MODULOS['transferencias']['pk'])
                if not pk:raise EsquemaNoDisponible('No existe clave de transferencias')
                datos={pk:str(uuid4())}
                for nombre,valor,alternativas in [
                    ('origen',id_origen,('cuenta_origen_global','id_cuenta_origen','id_cuenta_global_origen')),
                    ('destino',destino['id_cuenta_global'],('cuenta_destino_global','id_cuenta_destino','id_cuenta_global_destino')),
                    ('sucursal origen',origen['id_sucursal'],('id_sucursal_origen','sucursal_origen')),
                    ('sucursal destino',destino['id_sucursal'],('id_sucursal_destino','sucursal_destino')),
                    ('monto',monto,('monto',))]:
                    col=self._primera(columnas,alternativas)
                    if not col:raise EsquemaNoDisponible('Falta campo de transferencia: '+nombre)
                    datos[col]=valor
                if 'estado' in columnas:datos['estado']='PENDIENTE'
                if 'referencia' in columnas:datos['referencia']='BMT-'+uuid4().hex[:15].upper()
                if 'fecha_creacion' in columnas:datos['fecha_creacion']=datetime.now()
                if 'id_usuario_solicitante' in columnas:datos['id_usuario_solicitante']=id_usuario
                campos=list(datos)
                cur.execute('INSERT INTO transferencias ('+','.join('`'+c+'`' for c in campos)+') VALUES ('+','.join(['%s']*len(campos))+')',tuple(datos.values()))
                self._auditar(cur,id_usuario,'SOLICITUD_TRANSFERENCIA','transferencias',datos[pk])
                cn.commit()
                return datos[pk]
            except Exception:cn.rollback();raise
            finally:cur.close()
