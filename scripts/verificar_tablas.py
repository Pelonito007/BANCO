"""Comprueba en modo lectura las 14 tablas del Banco Central."""
# Importa las dependencias necesarias para este módulo.
import sys
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Ejecuta sys.path.insert.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL
# Importa las dependencias necesarias para este módulo.
from app.repositories.modulos_repository import MODULOS


# Define la función main.
def main():
    # Actualiza esperadas.
    esperadas={cfg['tabla'] for cfg in MODULOS.values()}
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur=cn.cursor()
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('SELECT DATABASE()')
            # Ejecuta print.
            print('Base conectada:',cur.fetchone()[0])
            # Ejecuta cur.execute.
            cur.execute('SHOW TABLES')
            # Actualiza encontradas.
            encontradas={fila[0] for fila in cur.fetchall()}
            # Recorre los elementos de la colección.
            for nombre in sorted(esperadas):
                # Ejecuta print.
                print(('OK      ' if nombre in encontradas else 'FALTA   ')+nombre)
            # Ejecuta print.
            print('Total presentes:',len(esperadas & encontradas),'de',len(esperadas))
        finally:cur.close()

# Evalúa la condición antes de continuar.
if __name__=='__main__':main()
