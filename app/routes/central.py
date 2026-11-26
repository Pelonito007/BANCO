"""Vistas exclusivas del Administrador Central."""
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint, render_template
# Importa las dependencias necesarias para este módulo.
from app.services.panel_service import PanelService
# Importa las dependencias necesarias para este módulo.
from app.services.permisos import requiere_central
# Actualiza central_bp.
central_bp=Blueprint('central',__name__,url_prefix='/central')
# Define la función dashboard.
@central_bp.get('/')
@requiere_central
def dashboard():
    # Devuelve el resultado al código que llamó la función.
    return render_template('central/dashboard.html',datos=PanelService().obtener_panel())
# Define la función sucursales.
@central_bp.get('/sucursales')
@requiere_central
def sucursales():
    # Devuelve el resultado al código que llamó la función.
    return render_template('central/sucursales.html',datos=PanelService().obtener_panel())
