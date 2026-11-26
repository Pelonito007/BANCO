"""Pruebas unitarias del catálogo de módulos (sin conexión externa)."""
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import MODULOS

# Define la función test alta solo central.
def test_alta_solo_central():
    # Comprueba el resultado esperado de la prueba.
    assert MODULOS['clientes']['alta']
    # Comprueba el resultado esperado de la prueba.
    assert not MODULOS['cuentas']['alta']
    # Comprueba el resultado esperado de la prueba.
    assert MODULOS['transferencias']['alta']
    # Comprueba el resultado esperado de la prueba.
    assert not MODULOS['movimientos']['alta']
    # Comprueba el resultado esperado de la prueba.
    assert not MODULOS['saldos']['alta']

# Define la función test cada modulo tiene tabla autorizada.
def test_cada_modulo_tiene_tabla_autorizada():
    # Comprueba el resultado esperado de la prueba.
    assert all(x['tabla'] and x['roles'] for x in MODULOS.values())
