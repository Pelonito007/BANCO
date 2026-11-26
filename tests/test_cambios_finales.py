"""Regresiones de la entrega: UI, roles y estados sin redes reales."""
# Importa las dependencias necesarias para este módulo.
from contextlib import contextmanager
# Importa las dependencias necesarias para este módulo.
from uuid import uuid4

# Importa las dependencias necesarias para este módulo.
import pytest
# Importa las dependencias necesarias para este módulo.
from app import crear_app
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import ModulosRepository
# Importa las dependencias necesarias para este módulo.
from app.services import estados_cuenta

# Actualiza UID.
UID = str(uuid4())


# Define la función cliente.
def cliente(rol, sucursal):
    # Actualiza c.
    c = crear_app({'TESTING': True, 'SECRET_KEY': 'test-secret'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:
        # Ejecuta s.update.
        s.update(usuario_id=str(uuid4()), rol=rol, sucursal_id=sucursal,
                 identificador='operador-prueba', sucursal_nombre='Banco Central' if sucursal == 1 else 'Sucursal Otay')
    # Devuelve el resultado al código que llamó la función.
    return c


# Define la función test botones de cuentas y tarjetas.
def test_botones_de_cuentas_y_tarjetas(monkeypatch):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository, 'listar', lambda self, *a, **k: [
        {'id_cuenta_global': UID, 'numero_cuenta': '28000000000001', 'estatus': 'PENDIENTE',
         'cliente': 'Fernando Pérez López', 'id_sucursal': 2}])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository, 'opciones', lambda self, *a, **k: {'cuenta': []})
    # Recorre los elementos de la colección.
    for rol, sucursal in [('ADMINISTRADOR', 1), ('GERENTE', 2)]:
        # Actualiza c.
        c = cliente(rol, sucursal)
        # Actualiza resp.
        resp = c.get('/banco/cuentas')
        # Comprueba el resultado esperado de la prueba.
        assert resp.status_code == 200
        # Comprueba el resultado esperado de la prueba.
        assert b'modal-estado' in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'value="ACTIVA"' in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'value="PENDIENTE"' in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'value="CANCELADA"' in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'Crear cuenta' not in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'Solicitar cr' not in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert c.post('/banco/cuentas/nuevo').status_code == 403
        # Actualiza resp.
        resp = c.get('/banco/tarjetas')
        # Comprueba el resultado esperado de la prueba.
        assert b'modal-solicitar-credito' in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'modal-tarjeta' not in resp.data
        # Comprueba el resultado esperado de la prueba.
        assert b'Tarjeta de d' not in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert cliente('CAJERO', 2).post('/banco/cuentas/estado').status_code == 403


# Define la clase BaseFalsa.
class BaseFalsa:
    # Define la función   init  .
    def __init__(self):
        # Actualiza self.cuenta.
        self.cuenta = {'id_cuenta_global': UID, 'numero_cuenta': '28000000000001',
                       'id_cliente_global': str(uuid4()), 'id_tipo_cuenta': 2,
                       'id_sucursal': 2, 'estatus': 'PENDIENTE'}
        # Actualiza self.guardados.
        self.guardados = 0
        # Actualiza self.consultas.
        self.consultas = []

    # Define la función abrir.
    @contextmanager
    def abrir(self):
        yield self

    # Define la función cursor.
    def cursor(self, dictionary=False):
        # Devuelve el resultado al código que llamó la función.
        return CursorFalso(self)

    # Define la función commit.
    def commit(self):
        # Actualiza self.guardados.
        self.guardados += 1

    # Define la función rollback.
    def rollback(self):
        pass


# Define la clase CursorFalso.
class CursorFalso:
    # Define la función   init  .
    def __init__(self, base):
        # Actualiza self.base.
        self.base = base
        # Actualiza self.resultado.
        self.resultado = None
        # Actualiza self.rowcount.
        self.rowcount = 0

    # Define la función execute.
    def execute(self, sql, parametros=None):
        # Ejecuta self.base.consultas.append.
        self.base.consultas.append((sql, parametros))
        # Evalúa la condición antes de continuar.
        if sql.strip().startswith(('SELECT id_cuenta_global,numero_cuenta,id_cliente_global',
                                   'SELECT id_cuenta_global,numero_cuenta,id_sucursal,estatus')):
            # Actualiza self.resultado.
            self.resultado = self.base.cuenta.copy()
        elif sql.startswith('SHOW COLUMNS'):
            # Actualiza self.resultado.
            self.resultado = [{'Field': 'estatus', 'Type': 'varchar(20)'}]
        elif sql.strip().startswith('UPDATE directorio_cuentas'):
            # Actualiza (destino, uid, sucursal, actual).
            destino, uid, sucursal, actual = parametros
            # Evalúa la condición antes de continuar.
            if uid == UID and sucursal == 2 and actual == self.base.cuenta['estatus']:
                # Actualiza self.base.cuenta['estatus'].
                self.base.cuenta['estatus'] = destino
                # Actualiza self.rowcount.
                self.rowcount = 1
        else:
            # Interrumpe la operación y comunica el error.
            raise AssertionError('Consulta inesperada: ' + sql)

    # Define la función fetchone.
    def fetchone(self):
        # Devuelve el resultado al código que llamó la función.
        return self.resultado

    # Define la función fetchall.
    def fetchall(self):
        # Devuelve el resultado al código que llamó la función.
        return self.resultado or []

    # Define la función close.
    def close(self):
        pass


# Define la clase OtayFalsa.
class OtayFalsa:
    # Define la función   init  .
    def __init__(self, base):
        # Actualiza self.base.
        self.base = base
        # Actualiza self.remota.
        self.remota = None
        # Actualiza self.acciones.
        self.acciones = []
        # Actualiza self.sincronizaciones.
        self.sincronizaciones = 0

    # Define la función solicitar.
    def solicitar(self, sucursal, ruta, metodo='GET', datos=None, **kwargs):
        # Comprueba el resultado esperado de la prueba.
        assert sucursal == 2
        # Ejecuta self.acciones.append.
        self.acciones.append((ruta, metodo, datos))
        # Evalúa la condición antes de continuar.
        if ruta.endswith('/salud'):
            # Devuelve el resultado al código que llamó la función.
            return {'estado': 'ok', 'id_sucursal': 2}
        # Evalúa la condición antes de continuar.
        if ruta.endswith('/debito-automatico'):
            # Devuelve el resultado al código que llamó la función.
            return {'estado': 'YA_EXISTE', 'id_sucursal': 2}
        # Evalúa la condición antes de continuar.
        if metodo == 'GET':
            # Devuelve el resultado al código que llamó la función.
            return self.remota.copy() if self.remota else None
        # Evalúa la condición antes de continuar.
        if metodo == 'POST':
            # Actualiza self.remota.
            self.remota = {'id_cuenta_global': UID, 'numero_cuenta': self.base.cuenta['numero_cuenta'], 'estatus': 'ACTIVA'}
            # Devuelve el resultado al código que llamó la función.
            return {'estado': 'CREADA', 'id_cuenta_global': UID}
        # Evalúa la condición antes de continuar.
        if metodo == 'PATCH':
            # Actualiza self.remota['estatus'].
            self.remota['estatus'] = 'BLOQUEADA' if datos['estatus'] == 'PENDIENTE' else datos['estatus']
            # Devuelve el resultado al código que llamó la función.
            return {'estado': 'ACTUALIZADA', 'id_sucursal': 2}
        # Interrumpe la operación y comunica el error.
        raise AssertionError(ruta)

    # Define la función sincronizar.
    def sincronizar(self, sucursal):
        # Comprueba el resultado esperado de la prueba.
        assert sucursal == 2
        # Actualiza self.sincronizaciones.
        self.sincronizaciones += 1
        # Devuelve el resultado al código que llamó la función.
        return {'cuentas': 1}


# Define la función test estados otay se verifican y se sincronizan.
def test_estados_otay_se_verifican_y_se_sincronizan(monkeypatch):
    # Actualiza base.
    base = BaseFalsa()
    # Actualiza otay.
    otay = OtayFalsa(base)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(estados_cuenta, 'ConexionMySQL', lambda: base)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(estados_cuenta, 'SucursalesAPIService', lambda: otay)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository, '_auditar', lambda *args: None)
    # Actualiza usuario.
    usuario = str(uuid4())
    # Comprueba el resultado esperado de la prueba.
    assert estados_cuenta.cambiar_estado(UID, 'ACTIVA', usuario, 'GERENTE', 2) == 'ACTUALIZADA'
    # Comprueba el resultado esperado de la prueba.
    assert base.cuenta['estatus'] == 'ACTIVA'
    # Comprueba el resultado esperado de la prueba.
    assert otay.remota['estatus'] == 'ACTIVA'
    # Comprueba el resultado esperado de la prueba.
    assert any('/debito-automatico' in ruta for ruta, _, _ in otay.acciones)
    # Comprueba el resultado esperado de la prueba.
    assert estados_cuenta.cambiar_estado(UID, 'PENDIENTE', usuario, 'GERENTE', 2) == 'ACTUALIZADA'
    # Comprueba el resultado esperado de la prueba.
    assert base.cuenta['estatus'] == 'PENDIENTE'
    # Comprueba el resultado esperado de la prueba.
    assert otay.remota['estatus'] == 'BLOQUEADA'
    # Comprueba el resultado esperado de la prueba.
    assert estados_cuenta.cambiar_estado(UID, 'CANCELADA', usuario, 'ADMINISTRADOR', 1) == 'ACTUALIZADA'
    # Comprueba el resultado esperado de la prueba.
    assert base.cuenta['estatus'] == 'CANCELADA'
    # Comprueba el resultado esperado de la prueba.
    assert otay.remota['estatus'] == 'CANCELADA'
    # Comprueba el resultado esperado de la prueba.
    assert otay.sincronizaciones == 3


# Define la función test gerente ajeno no puede cambiar cuenta.
def test_gerente_ajeno_no_puede_cambiar_cuenta(monkeypatch):
    # Actualiza base.
    base = BaseFalsa()
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(estados_cuenta, 'ConexionMySQL', lambda: base)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(estados_cuenta, 'SucursalesAPIService', lambda: pytest.fail('Nunca llamar a Otay'))
    # Administra el recurso mediante un contexto.
    with pytest.raises(PermissionError):
        # Ejecuta estados_cuenta.cambiar_estado.
        estados_cuenta.cambiar_estado(UID, 'ACTIVA', str(uuid4()), 'CAJERO', 2)
    # Administra el recurso mediante un contexto.
    with pytest.raises(ValueError):
        # Ejecuta estados_cuenta.cambiar_estado.
        estados_cuenta.cambiar_estado(UID, 'DESCONOCIDA', str(uuid4()), 'ADMINISTRADOR', 1)
    # Administra el recurso mediante un contexto.
    with pytest.raises(PermissionError):
        # Ejecuta estados_cuenta.cambiar_estado.
        estados_cuenta.cambiar_estado(UID, 'ACTIVA', str(uuid4()), 'GERENTE', 3)


# Define la función test operaciones tienen buscador y sucursales.
def test_operaciones_tienen_buscador_y_sucursales(monkeypatch):
    # Importa las dependencias necesarias para este módulo.
    from app.routes import operaciones
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(operaciones, '_cuentas', lambda *args: [])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(operaciones, '_historial', lambda *args: [])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(operaciones.SucursalesAPIService, 'configuracion', lambda *args: ('https://localhost', 'x' * 40))
    # Actualiza resp.
    resp = cliente('ADMINISTRADOR', 1).get('/sucursal/operaciones?sucursal=2')
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code == 200
    # Comprueba el resultado esperado de la prueba.
    assert b'branch-switch' in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert b'data-account-picker' in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert b'data-account-query' in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert b'<select name="cuenta"' not in resp.data
    # Comprueba el resultado esperado de la prueba.
    assert cliente('GERENTE', 2).get('/sucursal/cuentas/buscar?sucursal=1&q=Fernando').status_code == 403
    # Comprueba el resultado esperado de la prueba.
    assert cliente('ADMINISTRADOR', 1).get('/sucursal/cuentas/buscar?sucursal=1&q=F').json == {'resultados': []}


# Define la función test unicidad nombre no elimina indices de curp o compuestos.
def test_unicidad_nombre_no_elimina_indices_de_curp_o_compuestos():
    # Importa las dependencias necesarias para este módulo.
    from scripts.revisar_unicidad_clientes import indices_unicos_nombre
    # Actualiza indices.
    indices = [
        {'Key_name': 'PRIMARY', 'Non_unique': 0, 'Column_name': 'id_cliente_global'},
        {'Key_name': 'uk_curp', 'Non_unique': 0, 'Column_name': 'curp'},
        {'Key_name': 'uk_nombre', 'Non_unique': 0, 'Column_name': 'nombre'},
        {'Key_name': 'uk_persona', 'Non_unique': 0, 'Column_name': 'nombre'},
        {'Key_name': 'uk_persona', 'Non_unique': 0, 'Column_name': 'apellido_paterno'},
        {'Key_name': 'idx_nombre', 'Non_unique': 1, 'Column_name': 'nombre'},
    ]
    # Comprueba el resultado esperado de la prueba.
    assert indices_unicos_nombre(indices) == ['uk_nombre']


# Define la función test api otay rechaza cancelar con saldo y mapea pendiente.
def test_api_otay_rechaza_cancelar_con_saldo_y_mapea_pendiente(monkeypatch):
    """La API no debe cancelar fondos y adapta PENDIENTE al CHECK SQL Server."""
    # Importa las dependencias necesarias para este módulo.
    from decimal import Decimal
    # Importa las dependencias necesarias para este módulo.
    from sucursal_api import server

    # Define la clase CursorSQL.
    class CursorSQL:
        # Define la función   init  .
        def __init__(self, db):
            # Actualiza self.db.
            self.db = db
            # Actualiza self.resultado.
            self.resultado = None

        # Define la función execute.
        def execute(self, consulta, datos=None):
            # Evalúa la condición antes de continuar.
            if 'SELECT numero_cuenta,saldo,estatus FROM cuentas' in consulta:
                # Actualiza self.resultado.
                self.resultado = ('28000000000001', self.db.saldo, self.db.estado)
            elif 'SELECT TOP 1 1 FROM creditos_tarjeta' in consulta:
                # Actualiza self.resultado.
                self.resultado = None
            elif consulta.startswith('UPDATE cuentas SET estatus='):
                # Actualiza self.db.estado.
                self.db.estado = datos[0]
                # Actualiza self.db.modificaciones.
                self.db.modificaciones += 1
            else:
                # Interrumpe la operación y comunica el error.
                raise AssertionError(consulta)

        # Define la función fetchone.
        def fetchone(self):
            # Devuelve el resultado al código que llamó la función.
            return self.resultado

        # Define la función close.
        def close(self):
            pass

    # Define la clase SqlFalsa.
    class SqlFalsa:
        # Actualiza saldo.
        saldo = Decimal('50.00')
        # Actualiza estado.
        estado = 'ACTIVA'
        # Actualiza modificaciones.
        modificaciones = 0

        # Define la función cursor.
        def cursor(self):
            # Devuelve el resultado al código que llamó la función.
            return CursorSQL(self)

        # Define la función commit.
        def commit(self):
            pass

        # Define la función rollback.
        def rollback(self):
            pass

    # Actualiza db.
    db = SqlFalsa()

    # Define la función abrir falsa.
    @contextmanager
    def abrir_falsa():
        yield db

    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(server, 'conexion', abrir_falsa)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(server, 'API_TOKEN', 'token-prueba'*4)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(server, 'SUCURSAL', 2)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(server, 'MOTOR', 'sqlserver')
    # Actualiza c.
    c = server.app.test_client()
    # Actualiza ruta.
    ruta = f'/api/sucursal/cuentas/{UID}/estado'
    # Actualiza header.
    header = {'X-BMT-API-Key': server.API_TOKEN}
    # Actualiza resp.
    resp = c.patch(ruta, json={'estatus': 'CANCELADA', 'numero_cuenta': '28000000000001'}, headers=header)
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code == 409
    # Comprueba el resultado esperado de la prueba.
    assert db.modificaciones == 0
    # Actualiza resp.
    resp = c.patch(ruta, json={'estatus': 'PENDIENTE', 'numero_cuenta': '28000000000001'}, headers=header)
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code == 200
    # Comprueba el resultado esperado de la prueba.
    assert resp.json['estatus'] == 'BLOQUEADA'
    # Comprueba el resultado esperado de la prueba.
    assert db.estado == 'BLOQUEADA'
    # Actualiza db.saldo.
    db.saldo = Decimal('0.00')
    # Actualiza resp.
    resp = c.patch(ruta, json={'estatus': 'CANCELADA', 'numero_cuenta': '28000000000001'}, headers=header)
    # Comprueba el resultado esperado de la prueba.
    assert resp.status_code == 200
    # Comprueba el resultado esperado de la prueba.
    assert db.estado == 'CANCELADA'


# Define la función test verificacion integrada en directorio.
def test_verificacion_integrada_en_directorio(monkeypatch):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository, 'listar', lambda *a, **k: [
        {'id_cuenta_global': UID, 'numero_cuenta': '28000000000001',
         'estatus': 'PENDIENTE', 'cliente': 'Fernando Pérez', 'id_sucursal': 2}])
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository, 'opciones', lambda *a, **k: {'cuenta': []})
    # Actualiza c.
    c = cliente('GERENTE', 2)
    # Comprueba el resultado esperado de la prueba.
    assert b'Verificar Otay' not in c.get('/banco/cuentas').data
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/banco/cuentas/verificar-otay').status_code == 404
    # Comprueba el resultado esperado de la prueba.
    assert cliente('CAJERO', 2).post('/banco/cuentas/verificar-otay').status_code == 404


# Define la función test apertura siempre activa.
def test_apertura_siempre_activa():
    # Comprueba el resultado esperado de la prueba.
    assert ModulosRepository._estado_apertura({'Type': 'varchar(12)'}) == 'ACTIVA'
    # Comprueba el resultado esperado de la prueba.
    assert ModulosRepository._estado_apertura({'Type': "enum('ACTIVA','PENDIENTE','CANCELADA')"}) == 'ACTIVA'
