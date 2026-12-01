"""Comprueba en modo lectura las 14 tablas del Banco Central."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.repositories.conexion.conexion_mysql import ConexionMySQL
from app.repositories.operaciones.modulos_repository import MODULOS


def main():
    esperadas={cfg['tabla'] for cfg in MODULOS.values()}
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur=cn.cursor()
        try:
            cur.execute('SELECT DATABASE()')
            print('Base conectada:',cur.fetchone()[0])
            cur.execute('SHOW TABLES')
            encontradas={fila[0] for fila in cur.fetchall()}
            for nombre in sorted(esperadas):
                print(('OK      ' if nombre in encontradas else 'FALTA   ')+nombre)
            print('Total presentes:',len(esperadas & encontradas),'de',len(esperadas))
        finally:cur.close()

if __name__=='__main__':main()
