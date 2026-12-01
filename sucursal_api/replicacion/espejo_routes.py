"""Rutas privadas separadas de las operaciones monetarias."""
import hmac
import os
import json
from contextlib import closing
from flask import request, jsonify
try:
    from .espejo import capture, validate, encode, OTAY_QUERIES, MAX_BYTES
except ImportError:
    from replicacion.espejo import capture, validate, encode, OTAY_QUERIES, MAX_BYTES

def instalar(app, conexion):
    def autorizado():
        token = os.getenv('BMT_MIRROR_TOKEN','')
        return len(token)>=32 and hmac.compare_digest(token.encode(),request.headers.get('X-BMT-Mirror-Key','').encode())

    @app.get('/api/espejo/otay')
    def espejo_otay():
        if not autorizado(): return jsonify(error='No autorizado'),401
        try:
            with conexion() as db, closing(db.cursor()) as cur:
                cur.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
                cur.execute('SET LOCK_TIMEOUT 5000')
                result = capture(cur, 2, OTAY_QUERIES)
                db.rollback()
            return app.response_class(encode(result), mimetype='application/json')
        except Exception:
            return jsonify(error='No se pudo obtener instantánea completa'),503

    @app.put('/api/espejo/central')
    def espejo_central():
        if not autorizado(): return jsonify(error='No autorizado'),401
        if request.content_length is None or request.content_length > MAX_BYTES:
            return jsonify(error='Tamaño inválido'),413
        if not request.is_json: return jsonify(error='JSON requerido'),415
        try:
            s = json.loads(request.get_data())
            counts = validate(s,1)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
            return jsonify(error='Instantánea inválida'),400
        try:
            import pyodbc
            from datetime import datetime
            with closing(pyodbc.connect(os.environ['BMT_MIRROR_ODBC_CONNECTION_STRING'],timeout=5,autocommit=False)) as db, closing(db.cursor()) as cur:
                cur.execute('SELECT DB_NAME()')
                if cur.fetchone()[0].lower()!='bmt_espejo_central': raise ValueError('Destino incorrecto')
                cur.execute('SET LOCK_TIMEOUT 5000')
                cur.execute('SELECT capturado,sha256 FROM dbo.instantanea WITH (UPDLOCK,HOLDLOCK) WHERE origen=1')
                old=cur.fetchone()
                if old and (datetime.fromisoformat(old[0])>datetime.fromisoformat(s['capturado']) or (old[0]==s['capturado'] and old[1]!=s['sha256'])):
                    db.rollback(); return jsonify(error='Instantánea anterior o conflictiva'),409
                if old:
                    cur.execute('UPDATE dbo.instantanea SET capturado=?,sha256=?,contenido=?,recibido=SYSUTCDATETIME() WHERE origen=1',s['capturado'],s['sha256'],encode(s))
                else:
                    cur.execute('INSERT INTO dbo.instantanea(origen,capturado,sha256,contenido) VALUES (1,?,?,?)',s['capturado'],s['sha256'],encode(s))
                db.commit()
            return jsonify(estado='ok',sha256=s['sha256'],registros=counts)
        except Exception:
            return jsonify(error='No se pudo guardar espejo Central'),503
