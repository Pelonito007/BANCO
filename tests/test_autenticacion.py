"""Pruebas sin acceso a MySQL; se simula el servicio de autenticación."""
from app import crear_app
from app.services.seguridad.autenticacion_service import AutenticacionService

def test_ruta_central_requiere_login():
    client=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    r=client.get('/central/')
    assert r.status_code==302 and '/acceso/login' in r.location

def test_login_y_cerrar_sesion(monkeypatch):
    monkeypatch.setattr(AutenticacionService,'validar',lambda self,u,p:{'id':'1','rol':'ADMINISTRADOR','identificador':u} if p=='prueba-segura' else None)
    monkeypatch.setattr('app.repositories.administracion.usuarios_repository.UsuariosRepository.actualizar_ultimo_acceso',lambda self,id:None)
    from app.services.administracion.panel_service import PanelService
    monkeypatch.setattr(PanelService,'obtener_panel',lambda self:{'sucursales':2,'clientes':0,'cuentas':0,'transferencias':0,'listado':[],'conectado':True,'error':None})
    c=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    c.get('/acceso/login')
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s: token=s['_csrf']
    r=c.post('/acceso/login',data={'_csrf':token,'identificador':'admin@bmt.local','password':'prueba-segura'},follow_redirects=True)
    assert r.status_code==200 and b'Panel general' in r.data
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s: token=s['_csrf']
    assert c.post('/acceso/salir',data={'_csrf':token},follow_redirects=True).status_code==200
    assert c.get('/central/').status_code==302

def test_roles_bloqueados():
    c=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:s['usuario_id']='2';s['rol']='CAJERO'
    assert c.get('/central/').status_code==403
    assert c.get('/mi-portal').status_code==200
