"""Pruebas unitarias del catálogo de módulos (sin conexión externa)."""
from app.repositories.operaciones.modulos_repository import MODULOS

def test_alta_solo_central():
    assert MODULOS['clientes']['alta']
    assert not MODULOS['cuentas']['alta']
    assert MODULOS['transferencias']['alta']
    assert not MODULOS['movimientos']['alta']
    assert not MODULOS['saldos']['alta']

def test_cada_modulo_tiene_tabla_autorizada():
    assert all(x['tabla'] and x['roles'] for x in MODULOS.values())
