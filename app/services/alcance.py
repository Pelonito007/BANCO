"""Autorización por rol y sucursal; la sucursal jamás procede de un formulario."""
# Importa las dependencias necesarias para este módulo.
from flask import session

# Actualiza SUCURSALES_OPERATIVAS.
SUCURSALES_OPERATIVAS = (1, 2)  # 1 Banco Central; 2 Otay


# Define la función es central.
def es_central(rol=None, sucursal=None):
    # Actualiza rol.
    rol = session.get('rol') if rol is None else rol
    # Actualiza sucursal.
    sucursal = session.get('sucursal_id') if sucursal is None else sucursal
    # Devuelve el resultado al código que llamó la función.
    return rol == 'ADMINISTRADOR' or (rol == 'GERENTE' and str(sucursal) == '1')


# Define la función sucursales permitidas.
def sucursales_permitidas(rol=None, sucursal=None):
    # Actualiza rol.
    rol = session.get('rol') if rol is None else rol
    # Actualiza sucursal.
    sucursal = session.get('sucursal_id') if sucursal is None else sucursal
    # Evalúa la condición antes de continuar.
    if es_central(rol, sucursal):
        # Devuelve el resultado al código que llamó la función.
        return SUCURSALES_OPERATIVAS
    # Evalúa la condición antes de continuar.
    if rol in ('GERENTE', 'CAJERO') and str(sucursal) in ('1','2'):
        # Devuelve el resultado al código que llamó la función.
        return (int(sucursal),)
    # Devuelve el resultado al código que llamó la función.
    return ()
