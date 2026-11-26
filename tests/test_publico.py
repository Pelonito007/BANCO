"""Rutas públicas del portal V2."""
# Importa las dependencias necesarias para este módulo.
from app import crear_app

# Define la función test inicio redirige al login.
def test_inicio_redirige_al_login():
    # Actualiza app.
    app = crear_app({'TESTING': True, 'SECRET_KEY':'test'})
    # Actualiza r.
    r=app.test_client().get('/')
    # Comprueba el resultado esperado de la prueba.
    assert r.status_code==302
    # Comprueba el resultado esperado de la prueba.
    assert r.headers['Location'].endswith('/acceso/login')

# Define la función test api salud.
def test_api_salud():
    # Actualiza app.
    app=crear_app({'TESTING':True})
    # Comprueba el resultado esperado de la prueba.
    assert app.test_client().get('/api/salud').get_json()['estado']=='ok'
