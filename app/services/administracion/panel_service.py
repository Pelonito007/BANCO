"""Reglas de presentación del panel (POO)."""
from mysql.connector import Error
from app.repositories.administracion.panel_repository import PanelRepository

class PanelService:
    def __init__(self, repositorio=None):
        self._repositorio = repositorio or PanelRepository()

    def obtener_panel(self):
        try:
            datos = self._repositorio.resumen()
            datos['conectado'] = True
            datos['error'] = None
            return datos
        except (Error, OSError, ValueError) as exc:
            # No se muestra el detalle interno de la base de datos en HTML.
            return {
                'sucursales': None, 'clientes':None,
                'cuentas':None, 'transferencias':None,
                'listado': [], 'conectado':False,
                'error':'No se pudo consultar MySQL. Revisa tu archivo .env y el servidor local.'
            }
