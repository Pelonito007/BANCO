"""Comprobación de áreas protegidas y salud."""
from app import crear_app
from app.services.administracion.panel_service import PanelService
DATOS={'sucursales':2,'clientes':0,'cuentas':0,'transferencias':0,'listado':[],'conectado':True,'error':None}
def test_dashboard_admin(monkeypatch):
    monkeypatch.setattr(PanelService,'obtener_panel',lambda self:DATOS)
    c=crear_app({'TESTING':True,'SECRET_KEY':'test'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:s['usuario_id']='1';s['rol']='ADMINISTRADOR'
    assert b'Panel general' in c.get('/central/').data
    assert c.get('/central/sucursales').status_code==200
def test_health():
    assert crear_app({'TESTING':True}).test_client().get('/api/salud').status_code==200
