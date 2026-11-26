#!/usr/bin/env python3
"""Detecta índices UNIQUE mal aplicados a un nombre de cliente.

Las personas se distinguen por UUID/CURP, no por nombre. La corrección es
optativa, explícita y solo elimina un UNIQUE cuyo único campo es `nombre` o
`nombre_completo`. Jamás elimina el índice único CURP o una clave compuesta.
"""
# Importa las dependencias necesarias para este módulo.
import argparse
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Importa las dependencias necesarias para este módulo.
import sys

# Importa las dependencias necesarias para este módulo.
from dotenv import load_dotenv

# Actualiza RAIZ.
RAIZ = Path(__file__).resolve().parents[1]
# Ejecuta sys.path.insert.
sys.path.insert(0, str(RAIZ))
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL


# Define la función indices unicos nombre.
def indices_unicos_nombre(filas):
    # Actualiza indices.
    indices = {}
    # Recorre los elementos de la colección.
    for fila in filas:
        # Evalúa la condición antes de continuar.
        if int(fila['Non_unique']) == 0 and fila['Key_name'] != 'PRIMARY':
            # Ejecuta indices.setdefault(fila['Key_name'], []).append.
            indices.setdefault(fila['Key_name'], []).append(fila['Column_name'])
    # Devuelve el resultado al código que llamó la función.
    return [clave for clave, columnas in indices.items()
            if len(columnas) == 1 and columnas[0] in ('nombre', 'nombre_completo')]


# Define la función main.
def main():
    # Actualiza parser.
    parser = argparse.ArgumentParser(description=__doc__)
    # Ejecuta parser.add_argument.
    parser.add_argument('--aplicar', action='store_true', help='Eliminar solo UNIQUE de nombre individual')
    # Actualiza args.
    args = parser.parse_args()
    # Ejecuta load_dotenv.
    load_dotenv(RAIZ / ".env")
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        # Actualiza cur.
        cur = cn.cursor(dictionary=True)
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Ejecuta cur.execute.
            cur.execute('SHOW INDEX FROM directorio_clientes')
            # Actualiza encontrados.
            encontrados = indices_unicos_nombre(cur.fetchall())
            # Evalúa la condición antes de continuar.
            if not encontrados:
                # Ejecuta print.
                print('No hay UNIQUE únicamente sobre nombre/nombre_completo. Los nombres pueden repetirse.')
                # Ejecuta print.
                print('Si ves un error, revisa el USUARIO o CORREO del acceso: ambos deben ser únicos.')
                # Devuelve el resultado al código que llamó la función.
                return
            # Ejecuta print.
            print('UNIQUE de nombre detectados:', ', '.join(encontrados))
            # Evalúa la condición antes de continuar.
            if not args.aplicar:
                # Ejecuta print.
                print('Modo diagnóstico; usa --aplicar únicamente tras un respaldo MySQL.')
                # Devuelve el resultado al código que llamó la función.
                return
            # Evalúa la condición antes de continuar.
            if input('Respaldo realizado. Escribe APLICAR para quitar solo esos índices: ') != 'APLICAR':
                # Ejecuta print.
                print('Sin cambios.')
                # Devuelve el resultado al código que llamó la función.
                return
            # Recorre los elementos de la colección.
            for nombre in encontrados:
                # Los nombres vienen exclusivamente de metadatos de MySQL;
                # escapamos backticks para no inyectar identificadores.
                seguro = nombre.replace('`', '``')
                # Ejecuta cur.execute.
                cur.execute(f'ALTER TABLE `directorio_clientes` DROP INDEX `{seguro}`')
                # Ejecuta print.
                print('Eliminado UNIQUE:', nombre)
        finally:
            # Ejecuta cur.close.
            cur.close()


# Evalúa la condición antes de continuar.
if __name__ == '__main__':
    # Ejecuta main.
    main()
