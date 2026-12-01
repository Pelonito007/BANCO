"""Regresiones de la entrega: UI, roles y estados sin redes reales."""
from contextlib import contextmanager
from uuid import uuid4

import pytest
from app import crear_app
from app.repositories.operaciones.modulos_repository import ModulosRepository
from app.services.operaciones import estados_cuenta

UID = str(uuid4())


def cliente(rol, sucursal):
    c = crear_app({'TESTING': True, 'SECRET_KEY': 'test-secret'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:
        s.update(usuario_id=str(uuid4()), rol=rol, sucursal_id=sucursal,
                 identificador='operador-prueba', sucursal_nombre='Banco Central' if sucursal == 1 else 'Sucursal Otay')
    return c


def test_botones_de_cuentas_y_tarjetas(monkeypatch):
    monkeypatch.setattr(ModulosRepository, 'listar', lambda self, *a, **k: [
        {'id_cuenta_global': UID, 'numero_cuenta': '28000000000001', 'estatus': 'PENDIENTE',
         'cliente': 'Fernando Pérez López', 'id_sucursal': 2}])
    monkeypatch.setattr(ModulosRepository, 'opciones', lambda self, *a, **k: {'cuenta': []})
    for rol, sucursal in [('ADMINISTRADOR', 1), ('GERENTE', 2)]:
        c = cliente(rol, sucursal)
        resp = c.get('/banco/cuentas')
        assert resp.status_code == 200
        assert b'modal-estado' in resp.data
        assert b'value="ACTIVA"' in resp.data
        assert b'value="PENDIENTE"' in resp.data
        assert b'value="CANCELADA"' in resp.data
        assert b'Crear cuenta' not in resp.data
        assert b'Solicitar cr' not in resp.data
        assert c.post('/banco/cuentas/nuevo').status_code == 403
        resp = c.get('/banco/tarjetas')
        assert b'modal-solicitar-credito' in resp.data
        assert b'modal-tarjeta' not in resp.data
        assert b'Tarjeta de d' not in resp.data
    assert cliente('CAJERO', 2).post('/banco/cuentas/estado').status_code == 403


class BaseFalsa:
    def __init__(self):
        self.cuenta = {'id_cuenta_global': UID, 'numero_cuenta': '28000000000001',
                       'id_cliente_global': str(uuid4()), 'id_tipo_cuenta': 2,
                       'id_sucursal': 2, 'estatus': 'PENDIENTE'}
        self.guardados = 0
        self.consultas = []

    @contextmanager
    def abrir(self):
        yield self

    def cursor(self, dictionary=False):
        return CursorFalso(self)

    def commit(self):
        self.guardados += 1

    def rollback(self):
        pass


class CursorFalso:
    def __init__(self, base):
        self.base = base
        self.resultado = None
        self.rowcount = 0

    def execute(self, sql, parametros=None):
        self.base.consultas.append((sql, parametros))
        if sql.strip().startswith(('SELECT id_cuenta_global,numero_cuenta,id_cliente_global',
                                   'SELECT id_cuenta_global,numero_cuenta,id_sucursal,estatus')):
            self.resultado = self.base.cuenta.copy()
        elif sql.startswith('SHOW COLUMNS'):
            self.resultado = [{'Field': 'estatus', 'Type': 'varchar(20)'}]
        elif sql.strip().startswith('UPDATE directorio_cuentas'):
            destino, uid, sucursal, actual = parametros
            if uid == UID and sucursal == 2 and actual == self.base.cuenta['estatus']:
                self.base.cuenta['estatus'] = destino
                self.rowcount = 1
        else:
            raise AssertionError('Consulta inesperada: ' + sql)

    def fetchone(self):
        return self.resultado

    def fetchall(self):
        return self.resultado or []

    def close(self):
        pass


class OtayFalsa:
    def __init__(self, base):
        self.base = base
        self.remota = None
        self.acciones = []
        self.sincronizaciones = 0

    def solicitar(self, sucursal, ruta, metodo='GET', datos=None, **kwargs):
        assert sucursal == 2
        self.acciones.append((ruta, metodo, datos))
        if ruta.endswith('/salud'):
            return {'estado': 'ok', 'id_sucursal': 2}
        if ruta.endswith('/debito-automatico'):
            return {'estado': 'YA_EXISTE', 'id_sucursal': 2}
        if metodo == 'GET':
            return self.remota.copy() if self.remota else None
        if metodo == 'POST':
            self.remota = {'id_cuenta_global': UID, 'numero_cuenta': self.base.cuenta['numero_cuenta'], 'estatus': 'ACTIVA'}
            return {'estado': 'CREADA', 'id_cuenta_global': UID}
        if metodo == 'PATCH':
            self.remota['estatus'] = 'BLOQUEADA' if datos['estatus'] == 'PENDIENTE' else datos['estatus']
            return {'estado': 'ACTUALIZADA', 'id_sucursal': 2}
        raise AssertionError(ruta)

    def sincronizar(self, sucursal):
        assert sucursal == 2
        self.sincronizaciones += 1
        return {'cuentas': 1}


def test_estados_otay_se_verifican_y_se_sincronizan(monkeypatch):
    base = BaseFalsa()
    otay = OtayFalsa(base)
    monkeypatch.setattr(estados_cuenta, 'ConexionMySQL', lambda: base)
    monkeypatch.setattr(estados_cuenta, 'SucursalesAPIService', lambda: otay)
    monkeypatch.setattr(ModulosRepository, '_auditar', lambda *args: None)
    usuario = str(uuid4())
    assert estados_cuenta.cambiar_estado(UID, 'ACTIVA', usuario, 'GERENTE', 2) == 'ACTUALIZADA'
    assert base.cuenta['estatus'] == 'ACTIVA'
    assert otay.remota['estatus'] == 'ACTIVA'
    assert any('/debito-automatico' in ruta for ruta, _, _ in otay.acciones)
    assert estados_cuenta.cambiar_estado(UID, 'PENDIENTE', usuario, 'GERENTE', 2) == 'ACTUALIZADA'
    assert base.cuenta['estatus'] == 'PENDIENTE'
    assert otay.remota['estatus'] == 'BLOQUEADA'
    assert estados_cuenta.cambiar_estado(UID, 'CANCELADA', usuario, 'ADMINISTRADOR', 1) == 'ACTUALIZADA'
    assert base.cuenta['estatus'] == 'CANCELADA'
    assert otay.remota['estatus'] == 'CANCELADA'
    assert otay.sincronizaciones == 3


def test_gerente_ajeno_no_puede_cambiar_cuenta(monkeypatch):
    base = BaseFalsa()
    monkeypatch.setattr(estados_cuenta, 'ConexionMySQL', lambda: base)
    monkeypatch.setattr(estados_cuenta, 'SucursalesAPIService', lambda: pytest.fail('Nunca llamar a Otay'))
    # Administra el recurso mediante un contexto.
    with pytest.raises(PermissionError):
        estados_cuenta.cambiar_estado(UID, 'ACTIVA', str(uuid4()), 'CAJERO', 2)
    # Administra el recurso mediante un contexto.
    with pytest.raises(ValueError):
        estados_cuenta.cambiar_estado(UID, 'DESCONOCIDA', str(uuid4()), 'ADMINISTRADOR', 1)
    # Administra el recurso mediante un contexto.
    with pytest.raises(PermissionError):
        estados_cuenta.cambiar_estado(UID, 'ACTIVA', str(uuid4()), 'GERENTE', 3)


def test_operaciones_tienen_buscador_y_sucursales(monkeypatch):
    from app.routes.operaciones import operaciones
    monkeypatch.setattr(operaciones, '_cuentas', lambda *args: [])
    monkeypatch.setattr(operaciones, '_historial', lambda *args: [])
    monkeypatch.setattr(operaciones.SucursalesAPIService, 'configuracion', lambda *args: ('https://localhost', 'x' * 40))
    resp = cliente('ADMINISTRADOR', 1).get('/sucursal/operaciones?sucursal=2')
    assert resp.status_code == 200
    assert b'branch-switch' in resp.data
    assert b'data-account-picker' in resp.data
    assert b'data-account-query' in resp.data
    assert b'<select name="cuenta"' not in resp.data
    assert cliente('GERENTE', 2).get('/sucursal/cuentas/buscar?sucursal=1&q=Fernando').status_code == 403
    assert cliente('ADMINISTRADOR', 1).get('/sucursal/cuentas/buscar?sucursal=1&q=F').json == {'resultados': []}


def test_unicidad_nombre_no_elimina_indices_de_curp_o_compuestos():
    from scripts.verificacion.revisar_unicidad_clientes import indices_unicos_nombre
    indices = [
        {'Key_name': 'PRIMARY', 'Non_unique': 0, 'Column_name': 'id_cliente_global'},
        {'Key_name': 'uk_curp', 'Non_unique': 0, 'Column_name': 'curp'},
        {'Key_name': 'uk_nombre', 'Non_unique': 0, 'Column_name': 'nombre'},
        {'Key_name': 'uk_persona', 'Non_unique': 0, 'Column_name': 'nombre'},
        {'Key_name': 'uk_persona', 'Non_unique': 0, 'Column_name': 'apellido_paterno'},
        {'Key_name': 'idx_nombre', 'Non_unique': 1, 'Column_name': 'nombre'},
    ]
    assert indices_unicos_nombre(indices) == ['uk_nombre']


def test_api_otay_rechaza_cancelar_con_saldo_y_mapea_pendiente(monkeypatch):
    """La API no debe cancelar fondos y adapta PENDIENTE al CHECK SQL Server."""
    from decimal import Decimal
    from sucursal_api import server

    class CursorSQL:
        def __init__(self, db):
            self.db = db
            self.resultado = None

        def execute(self, consulta, datos=None):
            if 'SELECT numero_cuenta,saldo,estatus FROM cuentas' in consulta:
                self.resultado = ('28000000000001', self.db.saldo, self.db.estado)
            elif 'SELECT TOP 1 1 FROM creditos_tarjeta' in consulta:
                self.resultado = None
            elif consulta.startswith('UPDATE cuentas SET estatus='):
                self.db.estado = datos[0]
                self.db.modificaciones += 1
            else:
                raise AssertionError(consulta)

        def fetchone(self):
            return self.resultado

        def close(self):
            pass

    class SqlFalsa:
        saldo = Decimal('50.00')
        estado = 'ACTIVA'
        modificaciones = 0

        def cursor(self):
            return CursorSQL(self)

        def commit(self):
            pass

        def rollback(self):
            pass

    db = SqlFalsa()

    @contextmanager
    def abrir_falsa():
        yield db

    monkeypatch.setattr(server, 'conexion', abrir_falsa)
    monkeypatch.setattr(server, 'API_TOKEN', 'token-prueba'*4)
    monkeypatch.setattr(server, 'SUCURSAL', 2)
    monkeypatch.setattr(server, 'MOTOR', 'sqlserver')
    c = server.app.test_client()
    ruta = f'/api/sucursal/cuentas/{UID}/estado'
    header = {'X-BMT-API-Key': server.API_TOKEN}
    resp = c.patch(ruta, json={'estatus': 'CANCELADA', 'numero_cuenta': '28000000000001'}, headers=header)
    assert resp.status_code == 409
    assert db.modificaciones == 0
    resp = c.patch(ruta, json={'estatus': 'PENDIENTE', 'numero_cuenta': '28000000000001'}, headers=header)
    assert resp.status_code == 200
    assert resp.json['estatus'] == 'BLOQUEADA'
    assert db.estado == 'BLOQUEADA'
    db.saldo = Decimal('0.00')
    resp = c.patch(ruta, json={'estatus': 'CANCELADA', 'numero_cuenta': '28000000000001'}, headers=header)
    assert resp.status_code == 200
    assert db.estado == 'CANCELADA'


def test_verificacion_integrada_en_directorio(monkeypatch):
    monkeypatch.setattr(ModulosRepository, 'listar', lambda *a, **k: [
        {'id_cuenta_global': UID, 'numero_cuenta': '28000000000001',
         'estatus': 'PENDIENTE', 'cliente': 'Fernando Pérez', 'id_sucursal': 2}])
    monkeypatch.setattr(ModulosRepository, 'opciones', lambda *a, **k: {'cuenta': []})
    c = cliente('GERENTE', 2)
    assert b'Verificar Otay' not in c.get('/banco/cuentas').data
    assert c.post('/banco/cuentas/verificar-otay').status_code == 404
    assert cliente('CAJERO', 2).post('/banco/cuentas/verificar-otay').status_code == 404


def test_apertura_siempre_activa():
    assert ModulosRepository._estado_apertura({'Type': 'varchar(12)'}) == 'ACTIVA'
    assert ModulosRepository._estado_apertura({'Type': "enum('ACTIVA','PENDIENTE','CANCELADA')"}) == 'ACTIVA'
