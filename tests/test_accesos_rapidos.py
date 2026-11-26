"""Panel compartido y restricciones por rol, sin bases de datos reales."""
# Importa las dependencias necesarias para este módulo.
from app import crear_app
# Importa las dependencias necesarias para este módulo.
from app.services.panel_service import PanelService
# Importa las dependencias necesarias para este módulo.
from app.routes import publico
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error
# Importa las dependencias necesarias para este módulo.
import pytest

# Define la función test accesos por rol.
@pytest.mark.parametrize('rol,sede', [('ADMINISTRADOR',1),('GERENTE',1),('GERENTE',2),('CAJERO',1),('CAJERO',2)])
def test_accesos_por_rol(monkeypatch,rol,sede):
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(PanelService,'obtener_panel',lambda self:dict(sucursales=2,clientes=0,cuentas=0,transferencias=0,listado=[],conectado=True,error=None))
    # Define la función sin bd.
    def sin_bd(self): raise Error('prueba sin BD')
    # Ejecuta monkeypatch.setattr.
    monkeypatch.setattr(publico.ConexionMySQL,'abrir',sin_bd)
    # Actualiza c.
    c=crear_app({'TESTING':True,'SECRET_KEY':'test'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:
        # Ejecuta s.update.
        s.update(usuario_id='1',rol=rol,sucursal_id=sede,sucursal_nombre='Sucursal Otay' if sede==2 else 'Banco Central')
    # Actualiza r.
    r=c.get('/',follow_redirects=True)
    # Comprueba el resultado esperado de la prueba.
    assert r.status_code==200
    # Actualiza html.
    html=r.get_data(as_text=True)
    # Recorre los elementos de la colección.
    for texto in ('Accesos rápidos','Realizar depósito','Realizar retiro','Nueva transferencia','Consultar cuentas','Consultar saldos'):
        # Comprueba el resultado esperado de la prueba.
        assert texto in html
    # Comprueba el resultado esperado de la prueba.
    assert f'sucursal={sede}' in html
    # Recorre los elementos de la colección.
    for texto in ('Registrar cliente','Solicitar crédito','Consultar movimientos'):
        # Comprueba el resultado esperado de la prueba.
        assert (texto in html)==(rol!='CAJERO')
    # Comprueba el resultado esperado de la prueba.
    assert ('Gestionar créditos' in html)==(rol=='ADMINISTRADOR' or (rol=='GERENTE' and sede==1))
    # Evalúa la condición antes de continuar.
    if rol=='CAJERO':
        # Comprueba el resultado esperado de la prueba.
        assert c.get('/banco/tarjetas').status_code==403
    # Evalúa la condición antes de continuar.
    if sede==2:
        # Comprueba el resultado esperado de la prueba.
        assert c.get('/central/').status_code==403
        # Comprueba el resultado esperado de la prueba.
        assert c.get('/sucursal/cuentas/buscar?sucursal=1&q=ab').status_code==403
