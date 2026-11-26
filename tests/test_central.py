"""Comprobación de áreas protegidas y salud."""
# Importa las dependencias necesarias para este módulo.
from app import crear_app
# Importa las dependencias necesarias para este módulo.
from app.services.panel_service import PanelService
# Actualiza DATOS.
DATOS={'sucursales':2,'clientes':0,'cuentas':0,'transferencias':0,'listado':[],'conectado':True,'error':None}
# Define la función test dashboard admin.
def test_dashboard_admin(monkeypatch):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(PanelService,'obtener_panel',lambda self:DATOS)
    # Actualiza c.
    c=crear_app({'TESTING':True,'SECRET_KEY':'test'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:s['usuario_id']='1';s['rol']='ADMINISTRADOR'
    # Comprueba el resultado esperado de la prueba.
    assert b'Panel general' in c.get('/central/').data
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/central/sucursales').status_code==200
# Define la función test health.
def test_health():
    # Comprueba el resultado esperado de la prueba.
    assert crear_app({'TESTING':True}).test_client().get('/api/salud').status_code==200
