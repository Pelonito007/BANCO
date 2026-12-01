"""Prueba sin MySQL real para validar el repositorio."""
from contextlib import contextmanager
from app.repositories.sucursales.sucursales_repository import SucursalesRepository


class CursorFalso:
    def execute(self, consulta):
        assert "FROM sucursales" in consulta

    def fetchall(self):
        return [{"id_sucursal": 1, "nombre": "Banco Central"}]

    def close(self):
        self.cerrado = True


class BDFalsa:
    def cursor(self, dictionary=False):
        assert dictionary
        return CursorFalso()


class ConexionFalsa:
    @contextmanager
    def abrir(self):
        yield BDFalsa()


def test_listar_sucursales():
    resultado = SucursalesRepository(ConexionFalsa()).listar()
    assert resultado[0]["nombre"] == "Banco Central"
