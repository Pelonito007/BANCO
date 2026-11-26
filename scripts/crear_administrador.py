"""Crea el primer ADMINISTRADOR con datos ficticios de desarrollo.
Ejecutar desde la raíz: python scripts/crear_administrador.py
Nunca guarda contraseñas en archivos ni imprime hashes.
"""
# Importa las dependencias necesarias para este módulo.
import sys
# Importa las dependencias necesarias para este módulo.
from pathlib import Path
# Ejecuta sys.path.insert.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
# Importa las dependencias necesarias para este módulo.
import getpass
# Importa las dependencias necesarias para este módulo.
import os
# Importa las dependencias necesarias para este módulo.
import uuid
# Importa las dependencias necesarias para este módulo.
from dotenv import load_dotenv
# Importa las dependencias necesarias para este módulo.
from werkzeug.security import generate_password_hash
# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL

# Ejecuta load_dotenv.
load_dotenv(Path(__file__).resolve().parents[1]/'.env',override=True)

# Define la función columnas.
def columnas(cursor, tabla):
    # Ejecuta cursor.execute.
    cursor.execute(f'SHOW COLUMNS FROM {tabla}')
    # Devuelve el resultado al código que llamó la función.
    return {row[0] for row in cursor.fetchall()}

# Define la función main.
def main():
    # Ejecuta print.
    print('=== BMT · Alta inicial del administrador (local) ===')
    # Actualiza correo.
    correo=input('Correo para iniciar sesión: ').strip().lower()
    # Evalúa la condición antes de continuar.
    if '@' not in correo or len(correo)>120:
        # Ejecuta print.
        print('Introduce un correo válido.');return
    # Actualiza contrasena.
    contrasena=getpass.getpass('Contraseña nueva (mínimo 12 caracteres): ')
    # Actualiza confirma.
    confirma=getpass.getpass('Confirmar contraseña: ')
    # Evalúa la condición antes de continuar.
    if len(contrasena)<12 or contrasena!=confirma:
        # Ejecuta print.
        print('La contraseña debe tener 12 caracteres como mínimo y coincidir.');return
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as con:
        # Actualiza cur.
        cur=con.cursor()
        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Actualiza roles.
            roles=columnas(cur,'roles')
            # Ejecuta cur.execute.
            cur.execute("SELECT id_rol FROM roles WHERE UPPER(nombre)='ADMINISTRADOR' LIMIT 1")
            # Actualiza fila.
            fila=cur.fetchone()
            # Evalúa la condición antes de continuar.
            if not fila:
                # Ejecuta print.
                print('No existe rol ADMINISTRADOR. Regístralo primero en roles.');return
            # Actualiza id_rol.
            id_rol=fila[0]
            # Actualiza campos.
            campos=columnas(cur,'usuarios')
            # Actualiza email_col.
            email_col='correo_acceso' if 'correo_acceso' in campos else 'correo'
            # Ejecuta cur.execute.
            cur.execute(f'SELECT 1 FROM usuarios WHERE {email_col}=%s LIMIT 1',(correo,))
            # Evalúa la condición antes de continuar.
            if cur.fetchone():
                # Ejecuta print.
                print('Ya existe un usuario con ese correo. No se modificó.');return
            # Actualiza valores.
            valores={email_col:correo,'password_hash':generate_password_hash(contrasena),'id_rol':id_rol,'tipo_usuario':'EMPLEADO'}
            # Evalúa la condición antes de continuar.
            if 'identidad_global' in campos:
                # Ejecuta print.
                print('Tu esquema exige una identidad de empleado existente. Primero registra el empleado en la base de datos y utiliza su UUID.')
                # Actualiza identidad.
                identidad=input('UUID de empleado ya registrado: ').strip()
                # Evalúa la condición antes de continuar.
                if not identidad:
                    # Ejecuta print.
                    print('Cancelado.');return
                # Ejecuta el bloque con manejo de excepciones.
                try: uuid.UUID(identidad)
                except ValueError:
                    # Ejecuta print.
                    print('UUID no válido.');return
                # Ejecuta valores.update.
                valores.update({'id_usuario':str(uuid.uuid4()),'identidad_global':identidad})
                # Evalúa la condición antes de continuar.
                if 'activo' in campos: valores['activo']=True
            else:
                # Evalúa la condición antes de continuar.
                if 'usuario' in campos: valores['usuario']=correo.split('@')[0]
                # Evalúa la condición antes de continuar.
                if 'estado' in campos:
                    # Ejecuta cur.execute.
                    cur.execute("SHOW COLUMNS FROM usuarios LIKE 'estado'")
                    # Actualiza tipo.
                    tipo=cur.fetchone()[1].lower()
                    # Actualiza valores['estado'].
                    valores['estado']='ACTIVO' if ('char' in tipo or 'enum' in tipo) else 1
                # Evalúa la condición antes de continuar.
                if 'activo' in campos: valores['activo']=True
            # Actualiza cols.
            cols=','.join(valores)
            # Actualiza placeholders.
            placeholders=','.join(['%s']*len(valores))
            # Ejecuta cur.execute.
            cur.execute(f'INSERT INTO usuarios ({cols}) VALUES ({placeholders})',tuple(valores.values()))
            # Ejecuta con.commit.
            con.commit()
            # Ejecuta print.
            print('Administrador creado correctamente. Ya puedes entrar en /acceso/login.')
        finally:
            # Ejecuta cur.close.
            cur.close()
# Evalúa la condición antes de continuar.
if __name__=='__main__':main()
