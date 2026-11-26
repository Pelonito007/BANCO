"""Verificación de credenciales y asignación de acceso según rol."""
# Importa las dependencias necesarias para este módulo.
from werkzeug.security import check_password_hash
# Importa las dependencias necesarias para este módulo.
from app.repositories.usuarios_repository import UsuariosRepository

# Actualiza ROLES_VALIDOS.
ROLES_VALIDOS = {'ADMINISTRADOR', 'GERENTE', 'CAJERO', 'CLIENTE'}

# Define la clase AutenticacionService.
class AutenticacionService:
    # Define la función   init  .
    def __init__(self, repositorio=None):
        # Actualiza self.repositorio.
        self.repositorio = repositorio or UsuariosRepository()

    # Define la función esta activo.
    @staticmethod
    def esta_activo(valor):
        # Devuelve el resultado al código que llamó la función.
        return valor is True or valor == 1 or str(valor).upper() in {'ACTIVO', 'ACTIVE', 'HABILITADO'}

    # Define la función validar.
    def validar(self, identificador, password):
        # Actualiza usuario.
        usuario = self.repositorio.buscar_por_identificador(identificador)
        # Evalúa la condición antes de continuar.
        if not usuario:
            # Devuelve el resultado al código que llamó la función.
            return None
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Actualiza coincide.
            coincide = check_password_hash(usuario['password_hash'], password)
        except (ValueError, TypeError):
            # Actualiza coincide.
            coincide = False
        # Actualiza rol.
        rol = str(usuario.get('rol') or '').upper().strip()
        # Evalúa la condición antes de continuar.
        if not coincide or not self.esta_activo(usuario['estado_acceso']) or rol not in ROLES_VALIDOS:
            # Devuelve el resultado al código que llamó la función.
            return None
        # Devuelve el resultado al código que llamó la función.
        return {'id':str(usuario['id_usuario']), 'rol':rol, 'identificador':identificador}
