import copy
from datetime import datetime,timezone
from uuid import uuid4
import pytest
from sucursal_api.replicacion.espejo import digest, validate, capture, FIELDS, OTAY_QUERIES

def snapshot():
    data={'version':1,'origen':2,'capturado':datetime.now(timezone.utc).isoformat(),'registros':{k:[] for k in FIELDS}}
    data['registros']['cuentas']=[{'id_cuenta_global':str(uuid4()),'saldo':'100.00','estatus':'ACTIVA'}]
    return dict(data,sha256=digest(data))

def rehash(s):
    s['sha256']=digest({k:v for k,v in s.items() if k!='sha256'})

def test_valido(): assert validate(snapshot(),2)['cuentas']==1

def test_alterado():
    s=snapshot();s['registros']['cuentas'][0]['saldo']='999'
    with pytest.raises(ValueError): validate(s,2)

def test_origen():
    with pytest.raises(ValueError): validate(snapshot(),1)

def test_duplicado():
    s=snapshot();s['registros']['cuentas']*=2;rehash(s)
    with pytest.raises(ValueError): validate(s,2)

def test_campos_privados():
    s=snapshot();s['registros']['cuentas'][0]['password']='no';rehash(s)
    with pytest.raises(ValueError): validate(s,2)

def test_incompleto():
    s=snapshot();del s['registros']['creditos'];rehash(s)
    with pytest.raises(ValueError): validate(s,2)

def test_capture():
    class Cursor:
        def execute(self,sql): self.sql=sql
        def fetchmany(self,n): return [(str(uuid4()),'10.20','ACTIVA')] if self.sql==OTAY_QUERIES['cuentas'] else []
    assert validate(capture(Cursor(),2,OTAY_QUERIES),2)['cuentas']==1
