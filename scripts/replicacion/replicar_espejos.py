"""Ejecutar en Central: sincronización cruzada de instantáneas de lectura."""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from contextlib import closing
from datetime import datetime
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from dotenv import load_dotenv
from sucursal_api.replicacion.espejo import capture,validate,encode,MAX_BYTES,CENTRAL_QUERIES
from app.services.replicacion.espejo_estado import actualizar,ROOT,REQUEST

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def remote(path, snapshot=None):
    url=os.environ['API_OTAY_URL'].rstrip('/')
    parsed=urlsplit(url)
    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('URL inválida')
    token=os.environ['BMT_MIRROR_TOKEN']
    if len(token)<32: raise ValueError('Token insuficiente')
    body=encode(snapshot).encode() if snapshot is not None else None
    req=Request(url+path,data=body,headers={'X-BMT-Mirror-Key':token,'Content-Type':'application/json'},method='PUT' if body is not None else 'GET')
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=25) as resp:
        raw=resp.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError('Tamaño excedido')
    return json.loads(raw)

def central_snapshot():
    from app.repositories.conexion.conexion_mysql import ConexionMySQL
    with ConexionMySQL().abrir() as db, closing(db.cursor()) as cur:
        db.start_transaction(consistent_snapshot=True,isolation_level='REPEATABLE READ',readonly=True)
        s=capture(cur,1,CENTRAL_QUERIES)
        db.rollback()
        return s

def save_otay(s):
    import mysql.connector
    counts=validate(s,2)
    with closing(mysql.connector.connect(host=os.getenv('DB_HOST','127.0.0.1'),port=int(os.getenv('DB_PORT','3306')),database='bmt_espejo_otay',user=os.environ['BMT_MIRROR_MYSQL_USER'],password=os.environ['BMT_MIRROR_MYSQL_PASSWORD'],connection_timeout=5)) as db, closing(db.cursor()) as cur:
        cur.execute('SELECT capturado,sha256 FROM instantanea WHERE origen=2 FOR UPDATE')
        old=cur.fetchone()
        if old and (datetime.fromisoformat(old[0])>datetime.fromisoformat(s['capturado']) or (old[0]==s['capturado'] and old[1]!=s['sha256'])):
            raise ValueError('Instantánea anterior o conflictiva')
        if old: cur.execute('UPDATE instantanea SET capturado=%s,sha256=%s,contenido=%s,recibido=CURRENT_TIMESTAMP WHERE origen=2',(s['capturado'],s['sha256'],encode(s)))
        else: cur.execute('INSERT INTO instantanea(origen,capturado,sha256,contenido) VALUES (2,%s,%s,%s)',(s['capturado'],s['sha256'],encode(s)))
        db.commit()
    return counts

def pull():
    s=remote('/api/espejo/otay'); counts=save_otay(s); return s,counts

def push():
    s=central_snapshot(); counts=validate(s,1); reply=remote('/api/espejo/central',s)
    if reply.get('estado')!='ok' or reply.get('sha256')!=s['sha256'] or reply.get('registros')!=counts: raise ValueError('Confirmación incorrecta')
    return s,counts

def cycle():
    ok=True
    for direction,fn in [('Otay → Central',pull),('Central → Otay',push)]:
        try:
            s,counts=fn(); actualizar(direction,True,{'registros':counts,'sha256':s['sha256'],'capturado':s['capturado']}); print(direction, 'OK',sum(counts.values()),flush=True)
        except Exception as exc:
            detail=f'HTTP {exc.code}' if isinstance(exc,HTTPError) else type(exc).__name__
            actualizar(direction,False,detail); print(direction,'ALERTA',detail,flush=True); ok=False
    return ok

def main():
    import fcntl
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--una-vez',action='store_true'); args=parser.parse_args()
    load_dotenv(Path(__file__).resolve().parents[2]/'.env',override=True)
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    with open(ROOT/'worker.lock','a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: print('Replicador ya activo'); return 2
        while True:
            REQUEST.unlink(missing_ok=True)
            ok=cycle()
            if args.una_vez: return 0 if ok else 1
            for _ in range(30):
                if REQUEST.exists(): break
                time.sleep(1)
if __name__=='__main__': sys.exit(main())
