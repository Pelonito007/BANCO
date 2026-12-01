"""Verificación de credenciales y asignación de acceso según rol."""
from werkzeug.security import check_password_hash
from app.repositories.administracion.usuarios_repository import UsuariosRepository

ROLES_VALIDOS = {'ADMINISTRADOR', 'GERENTE', 'CAJERO', 'CLIENTE'}

class AutenticacionService:
    def __init__(self, repositorio=None):
        self.repositorio = repositorio or UsuariosRepository()

    @staticmethod
    def esta_activo(valor):
        return valor is True or valor == 1 or str(valor).upper() in {'ACTIVO', 'ACTIVE', 'HABILITADO'}

    def validar(self, identificador, password):
        usuario = self.repositorio.buscar_por_identificador(identificador)
        if not usuario:
            return None
        try:
            coincide = check_password_hash(usuario['password_hash'], password)
        except (ValueError, TypeError):
            coincide = False
        rol = str(usuario.get('rol') or '').upper().strip()
        if not coincide or not self.esta_activo(usuario['estado_acceso']) or rol not in ROLES_VALIDOS:
            return None
        return {'id':str(usuario['id_usuario']), 'rol':rol, 'identificador':identificador}
