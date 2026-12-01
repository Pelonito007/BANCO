"""Validación de negocio para alta de empleados y accesos."""
import re
from app.repositories.administracion.empleados_repository import EmpleadosRepository

class EmpleadosService:
    def __init__(self,repositorio=None):
        self.repositorio=repositorio or EmpleadosRepository()

    def registrar(self,formulario):
        campos={k:(formulario.get(k) or '').strip() for k in
                ('nombre','apellido_paterno','apellido_materno','puesto','correo','id_sucursal','usuario','rol')}
        if any(not campos[k] for k in ('nombre','apellido_paterno','puesto','correo')):
            raise ValueError('Completa nombre, apellido paterno, puesto y correo.')
        if any(len(campos[k])>100 for k in ('nombre','apellido_paterno','apellido_materno','puesto')):
            raise ValueError('Uno de los campos es demasiado largo.')
        if len(campos['correo'])>150 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',campos['correo']):
            raise ValueError('El correo electrónico no tiene un formato válido.')
        if not campos['id_sucursal'] or not campos['id_sucursal'].isdigit():
            raise ValueError('Selecciona la sucursal del empleado.')
        campos['id_sucursal']=int(campos['id_sucursal'])
        if campos['id_sucursal'] not in (1,2):
            raise ValueError('Solo están disponibles Banco Central y Otay.')
        campos['crear_usuario']=True  # Los empleados registrados desde este modal reciben acceso al portal.
        campos['password']=formulario.get('password','')
        confirmar_password=formulario.get('confirmar_password','')
        if campos['crear_usuario']:
            if campos['rol'] not in {'GERENTE','CAJERO'}:
                raise ValueError('Selecciona un rol Gerente o Cajero.')
            if not re.fullmatch(r'[A-Za-z0-9_.-]{4,60}',campos['usuario']):
                raise ValueError('El usuario debe tener entre 4 y 60 caracteres sin espacios.')
            if len(campos['password'])<12:
                raise ValueError('La contraseña debe tener al menos 12 caracteres.')
            if campos['password'] != confirmar_password:
                raise ValueError('Las contraseñas no coinciden. Escríbelas nuevamente.')
        return self.repositorio.crear(campos)
