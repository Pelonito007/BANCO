"""Rutas públicas del portal V2."""
from app import crear_app

def test_inicio_redirige_al_login():
    app = crear_app({'TESTING': True, 'SECRET_KEY':'test'})
    r=app.test_client().get('/')
    assert r.status_code==302
    assert r.headers['Location'].endswith('/acceso/login')

def test_api_salud():
    app=crear_app({'TESTING':True})
    assert app.test_client().get('/api/salud').get_json()['estado']=='ok'
