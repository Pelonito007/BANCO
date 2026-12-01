"""Panel compartido y restricciones por rol, sin bases de datos reales."""
from app import crear_app
from app.services.administracion.panel_service import PanelService
from app.routes.publico import publico
from mysql.connector import Error
import pytest

@pytest.mark.parametrize('rol,sede', [('ADMINISTRADOR',1),('GERENTE',1),('GERENTE',2),('CAJERO',1),('CAJERO',2)])
def test_accesos_por_rol(monkeypatch,rol,sede):
    monkeypatch.setattr(PanelService,'obtener_panel',lambda self:dict(sucursales=2,clientes=0,cuentas=0,transferencias=0,listado=[],conectado=True,error=None))
    def sin_bd(self): raise Error('prueba sin BD')
    monkeypatch.setattr(publico.ConexionMySQL,'abrir',sin_bd)
    c=crear_app({'TESTING':True,'SECRET_KEY':'test'}).test_client()
    # Administra el recurso mediante un contexto.
    with c.session_transaction() as s:
        s.update(usuario_id='1',rol=rol,sucursal_id=sede,sucursal_nombre='Sucursal Otay' if sede==2 else 'Banco Central')
    r=c.get('/',follow_redirects=True)
    assert r.status_code==200
    html=r.get_data(as_text=True)
    for texto in ('Accesos rápidos','Realizar depósito','Realizar retiro','Nueva transferencia','Consultar cuentas','Consultar saldos'):
        assert texto in html
    assert f'sucursal={sede}' in html
    for texto in ('Registrar cliente','Solicitar crédito','Consultar movimientos'):
        assert (texto in html)==(rol!='CAJERO')
    assert ('Gestionar créditos' in html)==(rol=='ADMINISTRADOR' or (rol=='GERENTE' and sede==1))
    if rol=='CAJERO':
        assert c.get('/banco/tarjetas').status_code==403
    if sede==2:
        assert c.get('/central/').status_code==403
        assert c.get('/sucursal/cuentas/buscar?sucursal=1&q=ab').status_code==403
