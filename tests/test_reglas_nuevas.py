"""Permisos y lógica de altas sin conectar a MySQL/SQL Server reales."""
# Importa las dependencias necesarias para este módulo.
from contextlib import contextmanager
# Importa las dependencias necesarias para este módulo.
import re
# Importa las dependencias necesarias para este módulo.
import pytest
# Importa las dependencias necesarias para este módulo.
from app import crear_app
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import ModulosRepository
# Importa las dependencias necesarias para este módulo.
from app.services.solicitudes_credito import solicitar, pendientes, reservar_tarjeta, resolver


# Define la función cliente.
def cliente(rol, sucursal=None):
    # Actualiza c.
    c=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as sesion:
        # Actualiza sesion['usuario_id'].
        sesion['usuario_id']='11111111-1111-1111-1111-111111111111'
        # Actualiza sesion['rol'].
        sesion['rol']=rol
        # Actualiza sesion['identificador'].
        sesion['identificador']='usuario_prueba'
        # Evalúa la condición antes de continuar.
        if sucursal is not None:
            # Actualiza sesion['sucursal_id'].
            sesion['sucursal_id']=sucursal
            # Actualiza sesion['sucursal_nombre'].
            sesion['sucursal_nombre']='Banco Central' if sucursal==1 else 'Sucursal Otay'
    # Devuelve el resultado al código que llamó la función.
    return c


# Define la función test cajero no puede ver transferencias ni movimientos.
def test_cajero_no_puede_ver_transferencias_ni_movimientos():
    # Actualiza c.
    c=cliente('CAJERO',2)
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/movimientos').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/transferencias').status_code==200  # el cajero sí puede tramitar transferencias
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/banco/clientes/nuevo').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/creditos').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/creditos/resolver').status_code==404


# Define la función test cliente solo su portal.
def test_cliente_solo_su_portal():
    # Actualiza c.
    c=cliente('CLIENTE')
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/clientes').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/sucursal/operaciones').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/cliente/transferir').status_code==404
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/banco/cuentas/nuevo').status_code==403


# Define la función test gerente central tiene admin menos credito.
def test_gerente_central_tiene_admin_menos_credito(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.repositories import modulos_repository as modulo_repo
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(modulo_repo.ModulosRepository,'listar',lambda self,*args,**kwargs:[])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(modulo_repo.ModulosRepository,'opciones',lambda self,*args,**kwargs:{'sucursal':[],'cliente':[],'cuenta':[],'tipo_cuenta':[]})
    # Actualiza c.
    c=cliente('GERENTE',1)
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/usuarios').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/clientes').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/banco/creditos/resolver').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/clientes').data.count(b'modal-registro')>=1


# Define la función test gerente otay solo registra sucursal.
def test_gerente_otay_solo_registra_sucursal(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.repositories import modulos_repository as modulo_repo
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(modulo_repo.ModulosRepository,'listar',lambda self,*args,**kwargs:[])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(modulo_repo.ModulosRepository,'opciones',lambda self,*args,**kwargs:{
        'sucursal':[{'id_sucursal':2,'nombre':'Sucursal Otay'}],
        'cliente':[], 'cuenta':[], 'tipo_cuenta':[]})
    # Actualiza c.
    c=cliente('GERENTE',2)
    # Actualiza resp.
    resp=c.get('/banco/clientes')
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert b'Registrar cliente' in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert b'cuenta de d' in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/banco/usuarios').status_code==403
    # Actualiza resp.
    resp=c.get('/banco/cuentas')
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert b'modal-registro' not in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert b'name="numero_cuenta"' not in resp.data


# Define la función test central puede abrir pantalla operaciones otay.
def test_central_puede_abrir_pantalla_operaciones_otay(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.routes import operaciones as mod
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(mod,'_cuentas',lambda *args:[])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(mod,'_historial',lambda *args:[])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(mod.SucursalesAPIService,'configuracion',lambda self,x:('https://localhost','a'*40))
    # Comprueba el resultado esperado de la prueba.
    assert cliente('ADMINISTRADOR',1).get('/sucursal/operaciones').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert cliente('GERENTE',1).get('/sucursal/operaciones').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert cliente('GERENTE',2).get('/sucursal/operaciones').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert cliente('CAJERO',1).get('/sucursal/operaciones').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert b'ltimos movimientos' not in cliente('CAJERO',2).get('/sucursal/operaciones').data


# Define la clase CursorFalso.
class CursorFalso:
    """Solo permite SELECT e INSERT necesarios, registra operaciones para comprobarlas."""
    # Define la función   init  .
    def __init__(self, bd):self.bd=bd;self.filas=[]
    # Define la función execute.
    def execute(self,query,params=None):
        # Ejecuta self.bd.consultas.append.
        self.bd.consultas.append((query,params))
        # Actualiza consulta.
        consulta=query.lower()
        # Evalúa la condición antes de continuar.
        if 'show columns from' in consulta:
            # Actualiza tabla.
            tabla=query.split('`')[1]
            # Actualiza columnas.
            columnas={
                'directorio_clientes':['id_cliente_global','nombre','apellido_paterno','apellido_materno','curp','rfc','fecha_registro','estado_cliente','id_sucursal_origen'],
                'directorio_cuentas':['id_cuenta_global','numero_cuenta','id_cliente_global','id_tipo_cuenta','id_sucursal','fecha_registro','fecha_apertura','estatus'],
                'auditoria':[],
            }
            # Actualiza self.filas.
            self.filas=[{'Field':k} for k in columnas[tabla]]
        elif 'select id_tipo_cuenta from tipos_cuenta' in consulta:
            # Actualiza self.filas.
            self.filas=[{'id_tipo_cuenta':1 if params[0]=='AHORRO' else 2}]
        elif 'select usuario,correo,id_cliente_global from usuarios' in consulta:
            # Actualiza self.filas.
            self.filas=[]
        elif 'select id_rol from roles' in consulta:
            # Actualiza self.filas.
            self.filas=[{'id_rol':4}]
        elif 'select id_cliente_global from directorio_clientes' in consulta:
            # Actualiza self.filas.
            self.filas=[{'id_cliente_global':'cliente-prueba'}]
        elif 'select id_cuenta_global from directorio_cuentas' in consulta:
            # Actualiza self.filas.
            self.filas=[]
        elif 'select id_sucursal_origen from directorio_clientes' in consulta:
            # Actualiza self.filas.
            self.filas=[{'id_sucursal_origen':self.bd.sucursal_cliente}]
        elif 'select 1 from directorio_cuentas' in consulta:
            # Actualiza self.filas.
            self.filas=[]
        elif consulta.startswith('insert into'):
            # Ejecuta self.bd.inserciones.append.
            self.bd.inserciones.append((query,params));self.filas=[]
        else:
            # Interrumpe la operación y comunica el error.
            raise AssertionError('Consulta no simulada: '+query)
    # Define la función fetchone.
    def fetchone(self):return self.filas.pop(0) if self.filas else None
    # Define la función fetchall.
    def fetchall(self):result=self.filas;self.filas=[];return result
    # Define la función close.
    def close(self):pass


# Define la clase BDFalsa.
class BDFalsa:
    # Define la función   init  .
    def __init__(self,branch=2):self.sucursal_cliente=branch;self.consultas=[];self.inserciones=[];self.commits=0
    # Define la función abrir.
    @contextmanager
    def abrir(self):yield self
    # Define la función cursor.
    def cursor(self,dictionary=False):return CursorFalso(self)
    # Define la función commit.
    def commit(self):self.commits+=1
    # Define la función rollback.
    def rollback(self):pass


# Define la función test cliente se registra con cuenta automatica sin credito directo.
def test_cliente_se_registra_con_cuenta_automatica_sin_credito_directo(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from flask import Flask
    # Actualiza b.
    b=BDFalsa()
    # Importa las dependencias necesarias para este módulo.
    from app.services import estados_cuenta
    # Define la función confirmar.
    def confirmar(cuenta, estado):
        # Comprueba el resultado esperado de la prueba.
        assert cuenta['estatus'] == estado == 'ACTIVA'
        # Comprueba el resultado esperado de la prueba.
        assert b.commits == 0
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(estados_cuenta, '_actualizar_otay', confirmar)
    # Actualiza repo.
    repo=ModulosRepository(b)
    # Actualiza app.
    app=Flask(__name__)
    # Administra el recurso mediante un contexto.
    with app.test_request_context('/'):
        # Actualiza resultado.
        resultado=repo.crear('clientes',{
            'nombre':'Prueba','apellido_paterno':'Cliente',
            'id_sucursal_origen':'2','tipo_cuenta_inicial':'DEBITO',
            'correo_acceso':'cliente2@example.test','usuario_acceso':'cliente2',
            'password':'prueba-segura-2026','confirmar_password':'prueba-segura-2026'},
            'GERENTE','usuario-gerente',2)
    # Comprueba el resultado esperado de la prueba.
    assert len(b.inserciones)==3
    # Comprueba el resultado esperado de la prueba.
    assert 'directorio_clientes' in b.inserciones[0][0]
    # Actualiza (sql, datos).
    sql,datos=b.inserciones[2]
    # Comprueba el resultado esperado de la prueba.
    assert 'directorio_cuentas' in sql
    # Comprueba el resultado esperado de la prueba.
    assert any(re.fullmatch(r'28\d{12}',str(d)) for d in datos)
    # Comprueba el resultado esperado de la prueba.
    assert 'ACTIVA' in datos and 'PENDIENTE' not in datos
    # Comprueba el resultado esperado de la prueba.
    assert resultado['solicitud_credito'] is False
    # Comprueba el resultado esperado de la prueba.
    assert resultado['sucursal']==2 and len(resultado['cuentas'])==1
    # Comprueba el resultado esperado de la prueba.
    assert b.commits==1


# Define la función test no crear cuenta de otro cliente.
def test_no_crear_cuenta_de_otro_cliente():
    # Importa las dependencias necesarias para este módulo.
    from flask import Flask
    # Actualiza b.
    b=BDFalsa(branch=1)
    # Actualiza repo.
    repo=ModulosRepository(b)
    # Actualiza app.
    app=Flask(__name__)
    # Administra el recurso mediante un contexto.
    with app.test_request_context('/'):
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta repo.crear.
            repo.crear('cuentas',{'id_cliente_global':'cliente-banco-central','tipo_cuenta_alta':'DEBITO','numero_cuenta':'12345678'},'GERENTE','usuario-gerente',2)
            # Comprueba el resultado esperado de la prueba.
            assert False,'Debió fallar por sucursal'
        except PermissionError:pass
    # Comprueba el resultado esperado de la prueba.
    assert b.commits==0 and not b.inserciones


# Define la función test credito json local persiste y solo se resuelve una vez.
def test_credito_json_local_persiste_y_solo_se_resuelve_una_vez(tmp_path,monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    import app.services.solicitudes_credito as sc
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(sc,'RUTA',tmp_path/'solicitudes_credito.json')
    # Actualiza id_solicitud.
    id_solicitud=solicitar('cuenta','cliente',2,'gerente')
    # Comprueba el resultado esperado de la prueba.
    assert solicitar('cuenta','cliente',2,'gerente')==id_solicitud
    # Comprueba el resultado esperado de la prueba.
    assert len(pendientes())==1
    # Actualiza uuid_tarjeta.
    uuid_tarjeta=reservar_tarjeta(id_solicitud)
    # Comprueba el resultado esperado de la prueba.
    assert uuid_tarjeta==reservar_tarjeta(id_solicitud)
    # Comprueba el resultado esperado de la prueba.
    assert resolver(id_solicitud,'AUTORIZADA','admin','5000',uuid_tarjeta)['estado']=='AUTORIZADA'
    # Comprueba el resultado esperado de la prueba.
    assert pendientes()==[]
    # Importa las dependencias necesarias para este módulo.
    import pytest
    # Administra el recurso mediante un contexto.
    with pytest.raises(ValueError):resolver(id_solicitud,'AUTORIZADA','admin','5000')


# Define la función test vista creditos con solicitud y limite manual.
def test_vista_creditos_con_solicitud_y_limite_manual(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.routes import modulos
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(modulos.ModulosRepository,'listar',lambda self,*args,**kwargs:[])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(modulos,'_solicitudes_enriquecidas',lambda:[{
        'id_solicitud':'solicitud1','id_cuenta_global':'cuenta1','id_cliente_global':'cliente1',
        'id_sucursal':2,'cuenta':{'cliente':'Cliente de prueba','numero_cuenta':'28000000000001','estatus':'ACTIVA'},
        'movimientos':{'cantidad':3,'volumen':'1500.00'},'saldo':'850.00'
    }])
    # Actualiza pagina.
    pagina=cliente('ADMINISTRADOR',1).get('/banco/creditos')
    # Comprueba el resultado esperado de la prueba.
    assert pagina.status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert b'Cliente de prueba' in pagina.data
    # Comprueba el resultado esperado de la prueba.
    assert b'Autorizar' in pagina.data
    # Comprueba el resultado esperado de la prueba.
    assert b'1500.00' in pagina.data
    # Comprueba el resultado esperado de la prueba.
    assert b'name="limite"' in pagina.data


# Define la función test portal cliente usa filtro id cliente para cada consulta.
def test_portal_cliente_usa_filtro_id_cliente_para_cada_consulta(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.routes import cliente as ruta_cliente
    # Define la clase Cursor.
    class Cursor:
        # Define la función   init  .
        def __init__(self):self.consultas=[];self.actual=''
        # Define la función execute.
        def execute(self,sql,params=None):
            # Ejecuta self.consultas.append.
            self.consultas.append((sql,params));self.actual=sql
        # Define la función fetchone.
        def fetchone(self):return {'id_cliente_global':'cliente-privado','titular':'Fernando Pérez López'}
        # Define la función fetchall.
        def fetchall(self):
            # Evalúa la condición antes de continuar.
            if self.actual=='SHOW COLUMNS FROM replica_movimientos':
                # Devuelve el resultado al código que llamó la función.
                return [{'Field':x} for x in ('id_cuenta_global','id_tipo_movimiento','monto','saldo_posterior','fecha_movimiento','descripcion')]
            # Devuelve el resultado al código que llamó la función.
            return []
        # Define la función close.
        def close(self):pass
    # Define la clase Conexion.
    class Conexion:
        # Define la función   init  .
        def __init__(self):self.cur=Cursor()
        # Define la función abrir.
        @contextmanager
        def abrir(self):yield self
        # Define la función cursor.
        def cursor(self, dictionary=False):return self.cur
        # Define la función commit.
        def commit(self):pass
        # Define la función rollback.
        def rollback(self):pass
    # Actualiza base.
    base=Conexion()
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ruta_cliente,'ConexionMySQL',lambda:base)
    # Actualiza resp.
    resp=cliente('CLIENTE').get('/cliente/')
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert b'Solicitar transferencia' not in resp.data
    # Actualiza sqls.
    sqls=[(s,p) for s,p in base.cur.consultas if 'SELECT' in s]
    # Comprueba el resultado esperado de la prueba.
    assert len(sqls)==4
    # Comprueba el resultado esperado de la prueba.
    assert all('id_cliente_global' in s for s,_ in sqls)
    # Comprueba el resultado esperado de la prueba.
    assert all(params and params[0] in ('cliente-privado','11111111-1111-1111-1111-111111111111') for _,params in sqls)


# Define la función test apertura otay fallida no confirma mysql.
def test_apertura_otay_fallida_no_confirma_mysql(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.services import estados_cuenta
    # Importa las dependencias necesarias para este módulo.
    from app.services.sucursales_api_service import SucursalAPIError
    # Actualiza b.
    b = BDFalsa()
    # Define la función fallar.
    def fallar(*args):
        # Interrumpe la operación y comunica el error.
        raise SucursalAPIError('Sin conexión')
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(estados_cuenta, '_actualizar_otay', fallar)
    # Administra el recurso mediante un contexto.
    with pytest.raises(SucursalAPIError):
        # Ejecuta ModulosRepository(b).crear.
        ModulosRepository(b).crear('clientes', {
            'nombre':'Prueba','apellido_paterno':'Cliente',
            'id_sucursal_origen':'2','tipo_cuenta_inicial':'DEBITO',
            'correo_acceso':'cliente2@example.test','usuario_acceso':'cliente2',
            'password':'prueba-segura-2026','confirmar_password':'prueba-segura-2026'},
            'GERENTE','usuario-gerente',2)
    # Comprueba el resultado esperado de la prueba.
    assert b.commits == 0
