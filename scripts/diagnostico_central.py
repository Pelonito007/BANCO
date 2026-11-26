"""Diagnóstico de solo lectura: no modifica tablas ni muestra registros."""
# Importa las dependencias necesarias para este módulo.
import sys
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Ejecuta sys.path.insert.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL

# Administra el recurso mediante un contexto.
with ConexionMySQL().abrir() as cn:
    # Actualiza cur.
    cur = cn.cursor()
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Ejecuta cur.execute.
        cur.execute('SHOW TABLES')
        # Actualiza tablas.
        tablas = [r[0] for r in cur.fetchall()]
        # Recorre los elementos de la colección.
        for tabla in tablas:
            # Ejecuta cur.execute.
            cur.execute('SHOW CREATE TABLE `' + tabla.replace('`', '``') + '`')
            # Ejecuta print.
            print(cur.fetchone()[1], ';\n', sep='')
    finally:
        # Ejecuta cur.close.
        cur.close()
