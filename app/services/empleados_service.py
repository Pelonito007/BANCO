"""Validación de negocio para alta de empleados y accesos."""
# Importa las dependencias necesarias para este módulo.
import re
# Importa las dependencias necesarias para este módulo.
from app.repositories.empleados_repository import EmpleadosRepository

# Define la clase EmpleadosService.
class EmpleadosService:
    # Define la función   init  .
    def __init__(self,repositorio=None):
        # Actualiza self.repositorio.
        self.repositorio=repositorio or EmpleadosRepository()

    # Define la función registrar.
    def registrar(self,formulario):
        # Actualiza campos.
        campos={k:(formulario.get(k) or '').strip() for k in
                ('nombre','apellido_paterno','apellido_materno','puesto','correo','id_sucursal','usuario','rol')}
        # Evalúa la condición antes de continuar.
        if any(not campos[k] for k in ('nombre','apellido_paterno','puesto','correo')):
            # Interrumpe la operación y comunica el error.
            raise ValueError('Completa nombre, apellido paterno, puesto y correo.')
        # Evalúa la condición antes de continuar.
        if any(len(campos[k])>100 for k in ('nombre','apellido_paterno','apellido_materno','puesto')):
            # Interrumpe la operación y comunica el error.
            raise ValueError('Uno de los campos es demasiado largo.')
        # Evalúa la condición antes de continuar.
        if len(campos['correo'])>150 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',campos['correo']):
            # Interrumpe la operación y comunica el error.
            raise ValueError('El correo electrónico no tiene un formato válido.')
        # Evalúa la condición antes de continuar.
        if not campos['id_sucursal'] or not campos['id_sucursal'].isdigit():
            # Interrumpe la operación y comunica el error.
            raise ValueError('Selecciona la sucursal del empleado.')
        # Actualiza campos['id_sucursal'].
        campos['id_sucursal']=int(campos['id_sucursal'])
        # Evalúa la condición antes de continuar.
        if campos['id_sucursal'] not in (1,2):
            # Interrumpe la operación y comunica el error.
            raise ValueError('Solo están disponibles Banco Central y Otay.')
        # Actualiza campos['crear_usuario'].
        campos['crear_usuario']=True  # Los empleados registrados desde este modal reciben acceso al portal.
        # Actualiza campos['password'].
        campos['password']=formulario.get('password','')
        # Actualiza confirmar_password.
        confirmar_password=formulario.get('confirmar_password','')
        # Evalúa la condición antes de continuar.
        if campos['crear_usuario']:
            # Evalúa la condición antes de continuar.
            if campos['rol'] not in {'GERENTE','CAJERO'}:
                # Interrumpe la operación y comunica el error.
                raise ValueError('Selecciona un rol Gerente o Cajero.')
            # Evalúa la condición antes de continuar.
            if not re.fullmatch(r'[A-Za-z0-9_.-]{4,60}',campos['usuario']):
                # Interrumpe la operación y comunica el error.
                raise ValueError('El usuario debe tener entre 4 y 60 caracteres sin espacios.')
            # Evalúa la condición antes de continuar.
            if len(campos['password'])<12:
                # Interrumpe la operación y comunica el error.
                raise ValueError('La contraseña debe tener al menos 12 caracteres.')
            # Evalúa la condición antes de continuar.
            if campos['password'] != confirmar_password:
                # Interrumpe la operación y comunica el error.
                raise ValueError('Las contraseñas no coinciden. Escríbelas nuevamente.')
        # Devuelve el resultado al código que llamó la función.
        return self.repositorio.crear(campos)
