"""Autorización por rol y sucursal; la sucursal jamás procede de un formulario."""
from flask import session

SUCURSALES_OPERATIVAS = (1, 2)  # 1 Banco Central; 2 Otay


def es_central(rol=None, sucursal=None):
    rol = session.get('rol') if rol is None else rol
    sucursal = session.get('sucursal_id') if sucursal is None else sucursal
    return rol == 'ADMINISTRADOR' or (rol == 'GERENTE' and str(sucursal) == '1')


def sucursales_permitidas(rol=None, sucursal=None):
    rol = session.get('rol') if rol is None else rol
    sucursal = session.get('sucursal_id') if sucursal is None else sucursal
    if es_central(rol, sucursal):
        return SUCURSALES_OPERATIVAS
    if rol in ('GERENTE', 'CAJERO') and str(sucursal) in ('1','2'):
        return (int(sucursal),)
    return ()
