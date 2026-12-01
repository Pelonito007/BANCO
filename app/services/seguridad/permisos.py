"""Decoradores para restringir páginas por sesión y rol."""
from functools import wraps
from flask import abort, redirect, request, session, url_for

def requiere_rol(*roles):
    def decorar(funcion):
        @wraps(funcion)
        def protegida(*args, **kwargs):
            if not session.get('usuario_id'):
                return redirect(url_for('autenticacion.login'))
            if session.get('rol') not in roles:
                abort(403)
            return funcion(*args, **kwargs)
        return protegida
    return decorar


def requiere_central(funcion):
    """Administrador o gerente de Banco Central (sucursal 1)."""
    @wraps(funcion)
    def protegida(*args, **kwargs):
        if not session.get('usuario_id'):
            return redirect(url_for('autenticacion.login'))
        from app.services.seguridad.alcance import es_central
        if not es_central():
            abort(403)
        return funcion(*args, **kwargs)
    return protegida
