"""Pruebas sin acceso a MySQL; se simula el servicio de autenticación."""
# Importa las dependencias necesarias para este módulo.
from app import crear_app
# Importa las dependencias necesarias para este módulo.
from app.services.autenticacion_service import AutenticacionService

# Define la función test ruta central requiere login.
def test_ruta_central_requiere_login():
    # Actualiza client.
    client=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    # Actualiza r.
    r=client.get('/central/')
    # Comprueba el resultado esperado de la prueba.
    assert r.status_code==302 and '/acceso/login' in r.location

# Define la función test login y cerrar sesion.
def test_login_y_cerrar_sesion(monkeypatch):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(AutenticacionService,'validar',lambda self,u,p:{'id':'1','rol':'ADMINISTRADOR','identificador':u} if p=='prueba-segura' else None)
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr('app.repositories.usuarios_repository.UsuariosRepository.actualizar_ultimo_acceso',lambda self,id:None)
    # Importa las dependencias necesarias para este módulo.
    from app.services.panel_service import PanelService
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(PanelService,'obtener_panel',lambda self:{'sucursales':2,'clientes':0,'cuentas':0,'transferencias':0,'listado':[],'conectado':True,'error':None})
    # Actualiza c.
    c=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    # Ejecuta c.get.
    c.get('/acceso/login')
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s: token=s['_csrf']
    # Actualiza r.
    r=c.post('/acceso/login',data={'_csrf':token,'identificador':'admin@bmt.local','password':'prueba-segura'},follow_redirects=True)
    # Comprueba el resultado esperado de la prueba.
    assert r.status_code==200 and b'Panel general' in r.data
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s: token=s['_csrf']
    # Comprueba el resultado esperado de la prueba.
    assert c.post('/acceso/salir',data={'_csrf':token},follow_redirects=True).status_code==200
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/central/').status_code==302

# Define la función test roles bloqueados.
def test_roles_bloqueados():
    # Actualiza c.
    c=crear_app({'TESTING':True,'SECRET_KEY':'test-secret'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:s['usuario_id']='2';s['rol']='CAJERO'
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/central/').status_code==403
    # Comprueba el resultado esperado de la prueba.
    assert c.get('/mi-portal').status_code==200
