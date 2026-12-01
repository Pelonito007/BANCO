from contextlib import contextmanager
import pytest
from test_reglas_nuevas import cliente
from app.routes.operaciones import operaciones
from app.repositories.operaciones.modulos_repository import ModulosRepository

@pytest.mark.parametrize('rol,sucursal', [('ADMINISTRADOR',1),('GERENTE',2),('CAJERO',2)])
def test_transferencias_dos_selectores(monkeypatch,rol,sucursal):
    monkeypatch.setattr(ModulosRepository,'listar',lambda *a,**k:[])
    respuesta=cliente(rol,sucursal).get('/banco/transferencias?modal=1')
    assert respuesta.status_code==200
    assert respuesta.data.count(b'data-account-picker')==2
    assert b'name="origen" data-account-id' in respuesta.data
    assert b'name="destino" data-account-id' in respuesta.data
    assert b'/sucursal/transferencias/destinos/buscar' in respuesta.data
    assert b'<select name="origen"' not in respuesta.data

@pytest.mark.parametrize('rol,sucursal', [('ADMINISTRADOR',1),('GERENTE',2)])
def test_credito_selector(monkeypatch,rol,sucursal):
    monkeypatch.setattr(ModulosRepository,'listar',lambda *a,**k:[])
    respuesta=cliente(rol,sucursal).get('/banco/tarjetas?solicitar=1')
    assert respuesta.status_code==200
    assert b'name="cuenta" data-account-id' in respuesta.data
    assert b'<select name="cuenta"' not in respuesta.data

def test_alcance_busquedas(monkeypatch):
    llamadas=[]
    class Cursor:
        def execute(self,sql,params): llamadas.append((sql,params))
        def fetchall(self): return [{'id_cuenta_global':'uuid','numero_cuenta':'12345678','id_sucursal':2,'cliente':'Fernando Pérez López'}]
        def close(self): pass
    class Base:
        @contextmanager
        def abrir(self): yield self
        def cursor(self,**kwargs): return Cursor()
    monkeypatch.setattr(operaciones,'ConexionMySQL',Base)
    c=cliente('GERENTE',2)
    assert c.get('/sucursal/cuentas/buscar?sucursal=1&q=Fernando').status_code==403
    assert c.get('/sucursal/cuentas/buscar?sucursal=permitidas&q=Fernando').json['resultados'][0]['cliente']=='Fernando Pérez López'
    assert llamadas[-1][1]==(2,'%Fernando%','%Fernando%')
    assert c.get('/sucursal/transferencias/destinos/buscar?q=1234').status_code==200
    assert llamadas[-1][1]==(1,2,'%1234%','%1234%')
    assert "estatus='ACTIVA'" in llamadas[-1][0]
    assert 'LIMIT 12' in llamadas[-1][0]
    assert cliente('CLIENTE').get('/sucursal/transferencias/destinos/buscar?q=1234').status_code==403
