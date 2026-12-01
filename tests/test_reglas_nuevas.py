"""Permisos y lógica de altas sin conectar a MySQL/SQL Server reales."""
from contextlib import contextmanager
import re
import pytest
from app import crear_app
from app.repositories.operaciones.modulos_repository import ModulosRepository
from app.services.tarjetas_creditos.solicitudes_credito import solicitar, pendientes, reservar_tarjeta, resolver


def cliente(rol, sucursal=None):
    c=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as sesion:
        sesion['usuario_id']='11111111-1111-1111-1111-111111111111'
        sesion['rol']=rol
        sesion['identificador']='usuario_prueba'
        if sucursal is not None:
            sesion['sucursal_id']=sucursal
            sesion['sucursal_nombre']='Banco Central' if sucursal==1 else 'Sucursal Otay'
    return c


def test_cajero_no_puede_ver_transferencias_ni_movimientos():
    c=cliente('CAJERO',2)
    assert c.get('/banco/movimientos').status_code==403
    assert c.get('/banco/transferencias').status_code==200  # el cajero sí puede tramitar transferencias
    assert c.post('/banco/clientes/nuevo').status_code==403
    assert c.get('/banco/creditos').status_code==403
    assert c.post('/creditos/resolver').status_code==404


def test_cliente_solo_su_portal():
    c=cliente('CLIENTE')
    assert c.get('/banco/clientes').status_code==403
    assert c.get('/sucursal/operaciones').status_code==403
    assert c.post('/cliente/transferir').status_code==404
    assert c.post('/banco/cuentas/nuevo').status_code==403


def test_gerente_central_tiene_admin_menos_credito(monkeypatch):
    from app.repositories.operaciones import modulos_repository as modulo_repo
    monkeypatch.setattr(modulo_repo.ModulosRepository,'listar',lambda self,*args,**kwargs:[])
    monkeypatch.setattr(modulo_repo.ModulosRepository,'opciones',lambda self,*args,**kwargs:{'sucursal':[],'cliente':[],'cuenta':[],'tipo_cuenta':[]})
    c=cliente('GERENTE',1)
    assert c.get('/banco/usuarios').status_code==200
    assert c.get('/banco/clientes').status_code==200
    assert c.post('/banco/creditos/resolver').status_code==403
    assert c.get('/banco/clientes').data.count(b'modal-registro')>=1


def test_gerente_otay_solo_registra_sucursal(monkeypatch):
    from app.repositories.operaciones import modulos_repository as modulo_repo
    monkeypatch.setattr(modulo_repo.ModulosRepository,'listar',lambda self,*args,**kwargs:[])
    monkeypatch.setattr(modulo_repo.ModulosRepository,'opciones',lambda self,*args,**kwargs:{
        'sucursal':[{'id_sucursal':2,'nombre':'Sucursal Otay'}],
        'cliente':[], 'cuenta':[], 'tipo_cuenta':[]})
    c=cliente('GERENTE',2)
    resp=c.get('/banco/clientes')
    assert resp.status_code==200
    assert b'Registrar cliente' in resp.data
    assert b'cuenta de d' in resp.data
    assert c.get('/banco/usuarios').status_code==403
    resp=c.get('/banco/cuentas')
    assert resp.status_code==200
    assert b'modal-registro' not in resp.data
    assert b'name="numero_cuenta"' not in resp.data


def test_central_puede_abrir_pantalla_operaciones_otay(monkeypatch):
    from app.routes.operaciones import operaciones as mod
    monkeypatch.setattr(mod,'_cuentas',lambda *args:[])
    monkeypatch.setattr(mod,'_historial',lambda *args:[])
    monkeypatch.setattr(mod.SucursalesAPIService,'configuracion',lambda self,x:('https://localhost','a'*40))
    assert cliente('ADMINISTRADOR',1).get('/sucursal/operaciones').status_code==200
    assert cliente('GERENTE',1).get('/sucursal/operaciones').status_code==200
    assert cliente('GERENTE',2).get('/sucursal/operaciones').status_code==200
    assert cliente('CAJERO',1).get('/sucursal/operaciones').status_code==200
    assert b'ltimos movimientos' not in cliente('CAJERO',2).get('/sucursal/operaciones').data


class CursorFalso:
    """Solo permite SELECT e INSERT necesarios, registra operaciones para comprobarlas."""
    def __init__(self, bd):self.bd=bd;self.filas=[]
    def execute(self,query,params=None):
        self.bd.consultas.append((query,params))
        consulta=query.lower()
        if 'show columns from' in consulta:
            tabla=query.split('`')[1]
            columnas={
                'directorio_clientes':['id_cliente_global','nombre','apellido_paterno','apellido_materno','curp','rfc','fecha_registro','estado_cliente','id_sucursal_origen'],
                'directorio_cuentas':['id_cuenta_global','numero_cuenta','id_cliente_global','id_tipo_cuenta','id_sucursal','fecha_registro','fecha_apertura','estatus'],
                'auditoria':[],
            }
            self.filas=[{'Field':k} for k in columnas[tabla]]
        elif 'select id_tipo_cuenta from tipos_cuenta' in consulta:
            self.filas=[{'id_tipo_cuenta':1 if params[0]=='AHORRO' else 2}]
        elif 'select usuario,correo,id_cliente_global from usuarios' in consulta:
            self.filas=[]
        elif 'select id_rol from roles' in consulta:
            self.filas=[{'id_rol':4}]
        elif 'select id_cliente_global from directorio_clientes' in consulta:
            self.filas=[{'id_cliente_global':'cliente-prueba'}]
        elif 'select id_cuenta_global from directorio_cuentas' in consulta:
            self.filas=[]
        elif 'select id_sucursal_origen from directorio_clientes' in consulta:
            self.filas=[{'id_sucursal_origen':self.bd.sucursal_cliente}]
        elif 'select 1 from directorio_cuentas' in consulta:
            self.filas=[]
        elif consulta.startswith('insert into'):
            self.bd.inserciones.append((query,params));self.filas=[]
        else:
            raise AssertionError('Consulta no simulada: '+query)
    def fetchone(self):return self.filas.pop(0) if self.filas else None
    def fetchall(self):result=self.filas;self.filas=[];return result
    def close(self):pass


class BDFalsa:
    def __init__(self,branch=2):self.sucursal_cliente=branch;self.consultas=[];self.inserciones=[];self.commits=0
    @contextmanager
    def abrir(self):yield self
    def cursor(self,dictionary=False):return CursorFalso(self)
    def commit(self):self.commits+=1
    def rollback(self):pass


def test_cliente_se_registra_con_cuenta_automatica_sin_credito_directo(monkeypatch):
    from flask import Flask
    b=BDFalsa()
    from app.services.operaciones import estados_cuenta
    def confirmar(cuenta, estado):
        assert cuenta['estatus'] == estado == 'ACTIVA'
        assert b.commits == 0
    monkeypatch.setattr(estados_cuenta, '_actualizar_otay', confirmar)
    repo=ModulosRepository(b)
    app=Flask(__name__)
    # Administra el recurso mediante un contexto.
    with app.test_request_context('/'):
        resultado=repo.crear('clientes',{
            'nombre':'Prueba','apellido_paterno':'Cliente',
            'id_sucursal_origen':'2','tipo_cuenta_inicial':'DEBITO',
            'correo_acceso':'cliente2@example.test','usuario_acceso':'cliente2',
            'password':'prueba-segura-2026','confirmar_password':'prueba-segura-2026'},
            'GERENTE','usuario-gerente',2)
    assert len(b.inserciones)==3
    assert 'directorio_clientes' in b.inserciones[0][0]
    sql,datos=b.inserciones[2]
    assert 'directorio_cuentas' in sql
    assert any(re.fullmatch(r'28\d{12}',str(d)) for d in datos)
    assert 'ACTIVA' in datos and 'PENDIENTE' not in datos
    assert resultado['solicitud_credito'] is False
    assert resultado['sucursal']==2 and len(resultado['cuentas'])==1
    assert b.commits==1


def test_no_crear_cuenta_de_otro_cliente():
    from flask import Flask
    b=BDFalsa(branch=1)
    repo=ModulosRepository(b)
    app=Flask(__name__)
    # Administra el recurso mediante un contexto.
    with app.test_request_context('/'):
        try:
            repo.crear('cuentas',{'id_cliente_global':'cliente-banco-central','tipo_cuenta_alta':'DEBITO','numero_cuenta':'12345678'},'GERENTE','usuario-gerente',2)
            assert False,'Debió fallar por sucursal'
        except PermissionError:pass
    assert b.commits==0 and not b.inserciones


def test_credito_json_local_persiste_y_solo_se_resuelve_una_vez(tmp_path,monkeypatch):
    import app.services.tarjetas_creditos.solicitudes_credito as sc
    monkeypatch.setattr(sc,'RUTA',tmp_path/'solicitudes_credito.json')
    id_solicitud=solicitar('cuenta','cliente',2,'gerente')
    assert solicitar('cuenta','cliente',2,'gerente')==id_solicitud
    assert len(pendientes())==1
    uuid_tarjeta=reservar_tarjeta(id_solicitud)
    assert uuid_tarjeta==reservar_tarjeta(id_solicitud)
    assert resolver(id_solicitud,'AUTORIZADA','admin','5000',uuid_tarjeta)['estado']=='AUTORIZADA'
    assert pendientes()==[]
    import pytest
    # Administra el recurso mediante un contexto.
    with pytest.raises(ValueError):resolver(id_solicitud,'AUTORIZADA','admin','5000')


def test_vista_creditos_con_solicitud_y_limite_manual(monkeypatch):
    from app.routes.administracion import modulos
    monkeypatch.setattr(modulos.ModulosRepository,'listar',lambda self,*args,**kwargs:[])
    monkeypatch.setattr(modulos,'_solicitudes_enriquecidas',lambda:[{
        'id_solicitud':'solicitud1','id_cuenta_global':'cuenta1','id_cliente_global':'cliente1',
        'id_sucursal':2,'cuenta':{'cliente':'Cliente de prueba','numero_cuenta':'28000000000001','estatus':'ACTIVA'},
        'movimientos':{'cantidad':3,'volumen':'1500.00'},'saldo':'850.00'
    }])
    pagina=cliente('ADMINISTRADOR',1).get('/banco/creditos')
    assert pagina.status_code==200
    assert b'Cliente de prueba' in pagina.data
    assert b'Autorizar' in pagina.data
    assert b'1500.00' in pagina.data
    assert b'name="limite"' in pagina.data


def test_portal_cliente_usa_filtro_id_cliente_para_cada_consulta(monkeypatch):
    from app.routes.portal_cliente import cliente as ruta_cliente
    class Cursor:
        def __init__(self):self.consultas=[];self.actual=''
        def execute(self,sql,params=None):
            self.consultas.append((sql,params));self.actual=sql
        def fetchone(self):return {'id_cliente_global':'cliente-privado','titular':'Fernando Pérez López'}
        def fetchall(self):
            if self.actual=='SHOW COLUMNS FROM replica_movimientos':
                return [{'Field':x} for x in ('id_cuenta_global','id_tipo_movimiento','monto','saldo_posterior','fecha_movimiento','descripcion')]
            return []
        def close(self):pass
    class Conexion:
        def __init__(self):self.cur=Cursor()
        @contextmanager
        def abrir(self):yield self
        def cursor(self, dictionary=False):return self.cur
        def commit(self):pass
        def rollback(self):pass
    base=Conexion()
    monkeypatch.setattr(ruta_cliente,'ConexionMySQL',lambda:base)
    resp=cliente('CLIENTE').get('/cliente/')
    assert resp.status_code==200
    assert b'Solicitar transferencia' not in resp.data
    sqls=[(s,p) for s,p in base.cur.consultas if 'SELECT' in s]
    assert len(sqls)==4
    assert all('id_cliente_global' in s for s,_ in sqls)
    assert all(params and params[0] in ('cliente-privado','11111111-1111-1111-1111-111111111111') for _,params in sqls)


def test_apertura_otay_fallida_no_confirma_mysql(monkeypatch):
    from app.services.operaciones import estados_cuenta
    from app.services.sucursales.sucursales_api_service import SucursalAPIError
    b = BDFalsa()
    def fallar(*args):
        raise SucursalAPIError('Sin conexión')
    monkeypatch.setattr(estados_cuenta, '_actualizar_otay', fallar)
    # Administra el recurso mediante un contexto.
    with pytest.raises(SucursalAPIError):
        ModulosRepository(b).crear('clientes', {
            'nombre':'Prueba','apellido_paterno':'Cliente',
            'id_sucursal_origen':'2','tipo_cuenta_inicial':'DEBITO',
            'correo_acceso':'cliente2@example.test','usuario_acceso':'cliente2',
            'password':'prueba-segura-2026','confirmar_password':'prueba-segura-2026'},
            'GERENTE','usuario-gerente',2)
    assert b.commits == 0
