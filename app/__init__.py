"""Fábrica Flask y seguridad de sesiones."""
# Importa las dependencias necesarias para este módulo.
import os
# Importa las dependencias necesarias para este módulo.
import secrets
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Importa las dependencias necesarias para este módulo.
from datetime import timedelta
# Importa las dependencias necesarias para este módulo.
from flask import Flask, session
# Importa las dependencias necesarias para este módulo.
from dotenv import load_dotenv
# Importa las dependencias necesarias para este módulo.
from app.config import Configuracion
# Importa las dependencias necesarias para este módulo.
from app.routes.publico import publico_bp
# Importa las dependencias necesarias para este módulo.
from app.routes.central import central_bp
# Importa las dependencias necesarias para este módulo.
from app.routes.autenticacion import autenticacion_bp, token_csrf
# Importa las dependencias necesarias para este módulo.
from app.routes.empleados import empleados_bp
# Importa las dependencias necesarias para este módulo.
from app.routes.modulos import modulos_bp
# Importa las dependencias necesarias para este módulo.
from app.routes.cliente import cliente_bp
# Importa las dependencias necesarias para este módulo.
from app.routes.operaciones import operaciones_bp

# Actualiza ROOT.
ROOT=Path(__file__).resolve().parents[1]

# Define la función clave permanente.
def clave_permanente():
    """Genera una clave local una sola vez si .env no la especifica."""
    # Actualiza definida.
    definida=os.getenv('FLASK_SECRET_KEY','').strip()
    # Evalúa la condición antes de continuar.
    if definida:return definida
    # Actualiza ruta.
    ruta=ROOT/'.flask_secret'
    # Evalúa la condición antes de continuar.
    if ruta.is_file():
        # Actualiza valor.
        valor=ruta.read_text(encoding='utf-8').strip()
        # Evalúa la condición antes de continuar.
        if len(valor)>=32:return valor
    # Actualiza valor.
    valor=secrets.token_hex(32)
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza fd.
        fd=os.open(str(ruta),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        # Administra el recurso mediante un contexto.
        with os.fdopen(fd,'w',encoding='utf-8') as archivo:archivo.write(valor+'\n')
    except FileExistsError:
        # Actualiza valor.
        valor=ruta.read_text(encoding='utf-8').strip()
    # Devuelve el resultado al código que llamó la función.
    return valor

# Define la función crear app.
def crear_app(configuracion=None):
    # Ejecuta load_dotenv.
    load_dotenv(ROOT/'.env',override=True)
    # Actualiza app.
    app=Flask(__name__)
    # Ejecuta app.config.from_object.
    app.config.from_object(Configuracion)
    # Ejecuta app.config.update.
    app.config.update(SECRET_KEY=clave_permanente(),JSON_AS_ASCII=False,
        SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2))
    # Evalúa la condición antes de continuar.
    if configuracion:app.config.update(configuracion)
    # Recorre los elementos de la colección.
    for bp in [publico_bp,central_bp,autenticacion_bp,empleados_bp,modulos_bp,cliente_bp,operaciones_bp]:
        # Ejecuta app.register_blueprint.
        app.register_blueprint(bp)
    # Actualiza app.jinja_env.globals['token_csrf'].
    app.jinja_env.globals['token_csrf']=token_csrf

    # Define la función referencia corta.
    @app.template_filter('referencia_corta')
    def referencia_corta(valor,columna=''):
        # Importa las dependencias necesarias para este módulo.
        import re
        # Evalúa la condición antes de continuar.
        if valor is None:return '—'
        # Actualiza valor.
        valor=str(valor)
        # Evalúa la condición antes de continuar.
        if re.fullmatch(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}',valor):
            # Actualiza prefijo.
            prefijo={'id_cliente_global':'CLI','id_empleado_global':'EMP',
                'id_cuenta_global':'CTA','id_movimiento_global':'MOV','id_transferencia_global':'TRF',
                'id_tarjeta_global':'TAR','id_credito_global':'CRE'}
            # Devuelve el resultado al código que llamó la función.
            return prefijo.get(columna,'REF')+'-'+valor.replace('-','')[:10].upper()
        # Devuelve el resultado al código que llamó la función.
        return valor

    # Define la función contexto.
    @app.context_processor
    def contexto():
        # Importa las dependencias necesarias para este módulo.
        from app.services.alcance import es_central
        # Devuelve el resultado al código que llamó la función.
        return {'rol_actual':session.get('rol'), 'sesion_identificador':session.get('identificador'),
                'central_actual':es_central(), 'sucursal_actual':session.get('sucursal_nombre', 'Banco Central' if es_central() else 'Sin sucursal asignada'),
                'sucursal_id_actual':session.get('sucursal_id')}
    # Devuelve el resultado al código que llamó la función.
    return app
