"""Crea el primer ADMINISTRADOR con datos ficticios de desarrollo.
Ejecutar desde la raíz: python -m scripts.administracion.crear_administrador
Nunca guarda contraseñas en archivos ni imprime hashes.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import getpass
import os
import uuid
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from app.repositories.conexion.conexion_mysql import ConexionMySQL

load_dotenv(Path(__file__).resolve().parents[2]/'.env',override=True)

def columnas(cursor, tabla):
    cursor.execute(f'SHOW COLUMNS FROM {tabla}')
    return {row[0] for row in cursor.fetchall()}

def main():
    print('=== BMT · Alta inicial del administrador (local) ===')
    correo=input('Correo para iniciar sesión: ').strip().lower()
    if '@' not in correo or len(correo)>120:
        print('Introduce un correo válido.');return
    contrasena=getpass.getpass('Contraseña nueva (mínimo 12 caracteres): ')
    confirma=getpass.getpass('Confirmar contraseña: ')
    if len(contrasena)<12 or contrasena!=confirma:
        print('La contraseña debe tener 12 caracteres como mínimo y coincidir.');return
    # Administra el recurso mediante un contexto.
    with ConexionMySQL().abrir() as con:
        cur=con.cursor()
        try:
            roles=columnas(cur,'roles')
            cur.execute("SELECT id_rol FROM roles WHERE UPPER(nombre)='ADMINISTRADOR' LIMIT 1")
            fila=cur.fetchone()
            if not fila:
                print('No existe rol ADMINISTRADOR. Regístralo primero en roles.');return
            id_rol=fila[0]
            campos=columnas(cur,'usuarios')
            email_col='correo_acceso' if 'correo_acceso' in campos else 'correo'
            cur.execute(f'SELECT 1 FROM usuarios WHERE {email_col}=%s LIMIT 1',(correo,))
            if cur.fetchone():
                print('Ya existe un usuario con ese correo. No se modificó.');return
            valores={email_col:correo,'password_hash':generate_password_hash(contrasena),'id_rol':id_rol,'tipo_usuario':'EMPLEADO'}
            if 'identidad_global' in campos:
                print('Tu esquema exige una identidad de empleado existente. Primero registra el empleado en la base de datos y utiliza su UUID.')
                identidad=input('UUID de empleado ya registrado: ').strip()
                if not identidad:
                    print('Cancelado.');return
                try: uuid.UUID(identidad)
                except ValueError:
                    print('UUID no válido.');return
                valores.update({'id_usuario':str(uuid.uuid4()),'identidad_global':identidad})
                if 'activo' in campos: valores['activo']=True
            else:
                if 'usuario' in campos: valores['usuario']=correo.split('@')[0]
                if 'estado' in campos:
                    cur.execute("SHOW COLUMNS FROM usuarios LIKE 'estado'")
                    tipo=cur.fetchone()[1].lower()
                    valores['estado']='ACTIVO' if ('char' in tipo or 'enum' in tipo) else 1
                if 'activo' in campos: valores['activo']=True
            cols=','.join(valores)
            placeholders=','.join(['%s']*len(valores))
            cur.execute(f'INSERT INTO usuarios ({cols}) VALUES ({placeholders})',tuple(valores.values()))
            con.commit()
            print('Administrador creado correctamente. Ya puedes entrar en /acceso/login.')
        finally:
            cur.close()
if __name__=='__main__':main()
