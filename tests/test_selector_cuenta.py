# Importa las dependencias necesarias para este módulo.
from contextlib import contextmanager
# Importa las dependencias necesarias para este módulo.
import pytest
# Importa las dependencias necesarias para este módulo.
from test_reglas_nuevas import cliente
# Importa las dependencias necesarias para este módulo.
from app.routes import operaciones
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import ModulosRepository

# Define la función test transferencias dos selectores.
@pytest.mark.parametrize('rol,sucursal', [('ADMINISTRADOR',1),('GERENTE',2),('CAJERO',2)])
def test_transferencias_dos_selectores(monkeypatch,rol,sucursal):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository,'listar',lambda *a,**k:[])
    # Actualiza respuesta.
    respuesta=cliente(rol,sucursal).get('/banco/transferencias?modal=1')
    # Comprueba el resultado esperado de la prueba.
    assert respuesta.status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert respuesta.data.count(b'data-account-picker')==2
    # Comprueba el resultado esperado de la prueba.
    assert b'name="origen" data-account-id' in respuesta.data
    # Comprueba el resultado esperado de la prueba.
    assert b'name="destino" data-account-id' in respuesta.data
    # Comprueba el resultado esperado de la prueba.
    assert b'/sucursal/transferencias/destinos/buscar' in respuesta.data
    # Comprueba el resultado esperado de la prueba.
    assert b'<select name="origen"' not in respuesta.data

# Define la función test credito selector.
@pytest.mark.parametrize('rol,sucursal', [('ADMINISTRADOR',1),('GERENTE',2)])
def test_credito_selector(monkeypatch,rol,sucursal):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(ModulosRepository,'listar',lambda *a,**k:[])
    # Actualiza respuesta.
    respuesta=cliente(rol,sucursal).get('/banco/tarjetas?solicitar=1')
    # Comprueba el resultado esperado de la prueba.
    assert respuesta.status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert b'name="cuenta" data-account-id' in respuesta.data
    # Comprueba el resultado esperado de la prueba.
    assert b'<select name="cuenta"' not in respuesta.data

# Define la función test alcance busquedas.
def test_alcance_busquedas(monkeypatch):
    # Actualiza llamadas.
    llamadas=[]
    # Define la clase Cursor.
    class Cursor:
        # Define la función execute.
        def execute(self,sql,params): llamadas.append((sql,params))
        # Define la función fetchall.
        def fetchall(self): return [{'id_cuenta_global':'uuid','numero_cuenta':'12345678','id_sucursal':2,'cliente':'Fernando Pérez López'}]
        # Define la función close.
        def close(self): pass
    # Define la clase Base.
    class Base:
        # Define la función abrir.
        @contextmanager
        def abrir(self): yield self
        # Define la función cursor.
        def cursor(self,**kwargs): return Cursor()
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(operaciones,'ConexionMySQL',Base)
    # Actualiza c.
    c=cliente('GERENTE',2)
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/sucursal/cuentas/buscar?sucursal=1&q=Fernando').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/sucursal/cuentas/buscar?sucursal=permitidas&q=Fernando').json['resultados'][0]['cliente']=='Fernando Pérez López'
    # Comprueba el resultado esperado de la prueba.
    assert llamadas[-1][1]==(2,'%Fernando%','%Fernando%')
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/sucursal/transferencias/destinos/buscar?q=1234').status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert llamadas[-1][1]==(1,2,'%1234%','%1234%')
    # Comprueba el resultado esperado de la prueba.
    assert "estatus='ACTIVA'" in llamadas[-1][0]
    # Comprueba el resultado esperado de la prueba.
    assert 'LIMIT 12' in llamadas[-1][0]
    # Comprueba el resultado esperado de la prueba.
    assert cliente('CLIENTE').get('/sucursal/transferencias/destinos/buscar?q=1234').status_code==403
