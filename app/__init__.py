"""Fábrica Flask y seguridad de sesiones."""
import os
import secrets
from pathlib import Path
from datetime import timedelta
from flask import Flask, session
from dotenv import load_dotenv
from app.config import Configuracion
from app.routes.publico.publico import publico_bp
from app.routes.administracion.central import central_bp
from app.routes.autenticacion.autenticacion import autenticacion_bp, token_csrf
from app.routes.administracion.empleados import empleados_bp
from app.routes.administracion.modulos import modulos_bp
from app.routes.portal_cliente.cliente import cliente_bp
from app.routes.operaciones.operaciones import operaciones_bp

ROOT=Path(__file__).resolve().parents[1]

def clave_permanente():
    """Genera una clave local una sola vez si .env no la especifica."""
    definida=os.getenv('FLASK_SECRET_KEY','').strip()
    if definida:return definida
    ruta=ROOT/'.flask_secret'
    if ruta.is_file():
        valor=ruta.read_text(encoding='utf-8').strip()
        if len(valor)>=32:return valor
    valor=secrets.token_hex(32)
    try:
        fd=os.open(str(ruta),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        # Administra el recurso mediante un contexto.
        with os.fdopen(fd,'w',encoding='utf-8') as archivo:archivo.write(valor+'\n')
    except FileExistsError:
        valor=ruta.read_text(encoding='utf-8').strip()
    return valor

def crear_app(configuracion=None):
    load_dotenv(ROOT/'.env',override=True)
    app=Flask(__name__)
    app.config.from_object(Configuracion)
    app.config.update(SECRET_KEY=clave_permanente(),JSON_AS_ASCII=False,
        SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2))
    if configuracion:app.config.update(configuracion)
    for bp in [publico_bp,central_bp,autenticacion_bp,empleados_bp,modulos_bp,cliente_bp,operaciones_bp]:
        app.register_blueprint(bp)
    app.jinja_env.globals['token_csrf']=token_csrf

    @app.template_filter('referencia_corta')
    def referencia_corta(valor,columna=''):
        import re
        if valor is None:return '—'
        valor=str(valor)
        if re.fullmatch(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}',valor):
            prefijo={'id_cliente_global':'CLI','id_empleado_global':'EMP',
                'id_cuenta_global':'CTA','id_movimiento_global':'MOV','id_transferencia_global':'TRF',
                'id_tarjeta_global':'TAR','id_credito_global':'CRE'}
            return prefijo.get(columna,'REF')+'-'+valor.replace('-','')[:10].upper()
        return valor

    @app.context_processor
    def contexto():
        from app.services.seguridad.alcance import es_central
        return {'rol_actual':session.get('rol'), 'sesion_identificador':session.get('identificador'),
                'central_actual':es_central(), 'sucursal_actual':session.get('sucursal_nombre', 'Banco Central' if es_central() else 'Sin sucursal asignada'),
                'sucursal_id_actual':session.get('sucursal_id')}
    return app
