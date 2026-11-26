"""Decoradores para restringir páginas por sesión y rol."""
# Importa las dependencias necesarias para este módulo.
from functools import wraps
# Importa las dependencias necesarias para este módulo.
from flask import abort, redirect, request, session, url_for

# Define la función requiere rol.
def requiere_rol(*roles):
    # Define la función decorar.
    def decorar(funcion):
        # Define la función protegida.
        @wraps(funcion)
        def protegida(*args, **kwargs):
            # Evalúa la condición antes de continuar.
            if not session.get('usuario_id'):
                # Devuelve el resultado al código que llamó la función.
                return redirect(url_for('autenticacion.login'))
            # Evalúa la condición antes de continuar.
            if session.get('rol') not in roles:
                # Ejecuta abort.
                abort(403)
            # Devuelve el resultado al código que llamó la función.
            return funcion(*args, **kwargs)
        # Devuelve el resultado al código que llamó la función.
        return protegida
    # Devuelve el resultado al código que llamó la función.
    return decorar


# Define la función requiere central.
def requiere_central(funcion):
    """Administrador o gerente de Banco Central (sucursal 1)."""
    # Define la función protegida.
    @wraps(funcion)
    def protegida(*args, **kwargs):
        # Evalúa la condición antes de continuar.
        if not session.get('usuario_id'):
            # Devuelve el resultado al código que llamó la función.
            return redirect(url_for('autenticacion.login'))
        # Importa las dependencias necesarias para este módulo.
        from app.services.alcance import es_central
        # Evalúa la condición antes de continuar.
        if not es_central():
            # Ejecuta abort.
            abort(403)
        # Devuelve el resultado al código que llamó la función.
        return funcion(*args, **kwargs)
    # Devuelve el resultado al código que llamó la función.
    return protegida
