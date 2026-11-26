"""Prueba sin MySQL real para validar el repositorio."""
# Importa las dependencias necesarias para este módulo.
from contextlib import contextmanager
# Importa las dependencias necesarias para este módulo.
from app.repositories.sucursales_repository import SucursalesRepository


# Define la clase CursorFalso.
class CursorFalso:
    # Define la función execute.
    def execute(self, consulta):
        # Comprueba el resultado esperado de la prueba.
        assert "FROM sucursales" in consulta

    # Define la función fetchall.
    def fetchall(self):
        # Devuelve el resultado al código que llamó la función.
        return [{"id_sucursal": 1, "nombre": "Banco Central"}]

    # Define la función close.
    def close(self):
        # Actualiza self.cerrado.
        self.cerrado = True


# Define la clase BDFalsa.
class BDFalsa:
    # Define la función cursor.
    def cursor(self, dictionary=False):
        # Comprueba el resultado esperado de la prueba.
        assert dictionary
        # Devuelve el resultado al código que llamó la función.
        return CursorFalso()


# Define la clase ConexionFalsa.
class ConexionFalsa:
    # Define la función abrir.
    @contextmanager
    def abrir(self):
        yield BDFalsa()


# Define la función test listar sucursales.
def test_listar_sucursales():
    # Actualiza resultado.
    resultado = SucursalesRepository(ConexionFalsa()).listar()
    # Comprueba el resultado esperado de la prueba.
    assert resultado[0]["nombre"] == "Banco Central"
