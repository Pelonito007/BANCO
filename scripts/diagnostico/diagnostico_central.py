"""Diagnóstico de solo lectura: no modifica tablas ni muestra registros."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.repositories.conexion.conexion_mysql import ConexionMySQL

# Administra el recurso mediante un contexto.
with ConexionMySQL().abrir() as cn:
    cur = cn.cursor()
    try:
        cur.execute('SHOW TABLES')
        tablas = [r[0] for r in cur.fetchall()]
        for tabla in tablas:
            cur.execute('SHOW CREATE TABLE `' + tabla.replace('`', '``') + '`')
            print(cur.fetchone()[1], ';\n', sep='')
    finally:
        cur.close()
