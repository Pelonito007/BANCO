#!/usr/bin/env python3
"""Detecta índices UNIQUE mal aplicados a un nombre de cliente.

Las personas se distinguen por UUID/CURP, no por nombre. La corrección es
optativa, explícita y solo elimina un UNIQUE cuyo único campo es `nombre` o
`nombre_completo`. Jamás elimina el índice único CURP o una clave compuesta.
"""
import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from app.repositories.conexion.conexion_mysql import ConexionMySQL


def indices_unicos_nombre(filas):
    indices = {}
    for fila in filas:
        if int(fila['Non_unique']) == 0 and fila['Key_name'] != 'PRIMARY':
            indices.setdefault(fila['Key_name'], []).append(fila['Column_name'])
    return [clave for clave, columnas in indices.items()
            if len(columnas) == 1 and columnas[0] in ('nombre', 'nombre_completo')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--aplicar', action='store_true', help='Eliminar solo UNIQUE de nombre individual')
    args = parser.parse_args()
    load_dotenv(RAIZ / ".env")
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as cn:
        cur = cn.cursor(dictionary=True)
        try:
            cur.execute('SHOW INDEX FROM directorio_clientes')
            encontrados = indices_unicos_nombre(cur.fetchall())
            if not encontrados:
                print('No hay UNIQUE únicamente sobre nombre/nombre_completo. Los nombres pueden repetirse.')
                print('Si ves un error, revisa el USUARIO o CORREO del acceso: ambos deben ser únicos.')
                return
            print('UNIQUE de nombre detectados:', ', '.join(encontrados))
            if not args.aplicar:
                print('Modo diagnóstico; usa --aplicar únicamente tras un respaldo MySQL.')
                return
            if input('Respaldo realizado. Escribe APLICAR para quitar solo esos índices: ') != 'APLICAR':
                print('Sin cambios.')
                return
            for nombre in encontrados:
                # Los nombres vienen exclusivamente de metadatos de MySQL;
                # escapamos backticks para no inyectar identificadores.
                seguro = nombre.replace('`', '``')
                cur.execute(f'ALTER TABLE `directorio_clientes` DROP INDEX `{seguro}`')
                print('Eliminado UNIQUE:', nombre)
        finally:
            cur.close()


if __name__ == '__main__':
    main()
