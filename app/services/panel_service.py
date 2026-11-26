"""Reglas de presentación del panel (POO)."""
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error
# Importa las dependencias necesarias para este módulo.
from app.repositories.panel_repository import PanelRepository

# Define la clase PanelService.
class PanelService:
    # Define la función   init  .
    def __init__(self, repositorio=None):
        # Actualiza self._repositorio.
        self._repositorio = repositorio or PanelRepository()

    # Define la función obtener panel.
    def obtener_panel(self):
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Actualiza datos.
            datos = self._repositorio.resumen()
            # Actualiza datos['conectado'].
            datos['conectado'] = True
            # Actualiza datos['error'].
            datos['error'] = None
            # Devuelve el resultado al código que llamó la función.
            return datos
        except (Error, OSError, ValueError) as exc:
            # No se muestra el detalle interno de la base de datos en HTML.
            return {
                'sucursales': None, 'clientes':None,
                'cuentas':None, 'transferencias':None,
                'listado': [], 'conectado':False,
                'error':'No se pudo consultar MySQL. Revisa tu archivo .env y el servidor local.'
            }
