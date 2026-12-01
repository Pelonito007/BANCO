"""Vistas exclusivas del Administrador Central."""
from flask import Blueprint, render_template
from app.services.administracion.panel_service import PanelService
from app.services.seguridad.permisos import requiere_central
central_bp=Blueprint('central',__name__,url_prefix='/central')
@central_bp.get('/')
@requiere_central
def dashboard():
    return render_template('central/dashboard.html',datos=PanelService().obtener_panel())
@central_bp.get('/sucursales')
@requiere_central
def sucursales():
    return render_template('central/sucursales.html',datos=PanelService().obtener_panel())

from flask import abort, flash, redirect, url_for
from app.services.seguridad.permisos import requiere_rol
from app.routes.autenticacion.autenticacion import comprobar_csrf
from app.services.replicacion.espejo_estado import estado, solicitar
from datetime import datetime, timezone

@central_bp.get('/espejos')
@requiere_rol('ADMINISTRADOR')
def espejos():
    datos=estado()
    for info in datos['direcciones'].values():
        try:
            info['atrasado']=(datetime.now(timezone.utc)-datetime.fromisoformat(info['ultima_ok'])).total_seconds()>90
        except (KeyError,ValueError): info['atrasado']=True
    return render_template('central/espejos.html',datos=datos)

@central_bp.post('/espejos/sincronizar')
@requiere_rol('ADMINISTRADOR')
def espejos_sincronizar():
    if not comprobar_csrf(): abort(400)
    try:
        solicitar()
        flash('Solicitud registrada. El replicador de Central debe estar en ejecución.')
    except OSError:
        flash('No se pudo registrar la solicitud.')
    return redirect(url_for('central.espejos'))
