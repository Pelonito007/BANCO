"""Rutas de inicio y cierre de sesión. CSRF en formularios POST."""
# Importa las dependencias necesarias para este módulo.
import hmac
# Importa las dependencias necesarias para este módulo.
import logging
# Importa las dependencias necesarias para este módulo.
import secrets
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error
# Importa las dependencias necesarias para este módulo.
from app.services.autenticacion_service import AutenticacionService

# Actualiza log.
log=logging.getLogger(__name__)
# Actualiza autenticacion_bp.
autenticacion_bp=Blueprint('autenticacion', __name__, url_prefix='/acceso')

# Define la función token csrf.
def token_csrf():
    # Evalúa la condición antes de continuar.
    if '_csrf' not in session:
        # Actualiza session['_csrf'].
        session['_csrf']=secrets.token_urlsafe(32)
    # Devuelve el resultado al código que llamó la función.
    return session['_csrf']

# Define la función comprobar csrf.
def comprobar_csrf():
    # Actualiza esperado.
    esperado=session.get('_csrf', '')
    # Actualiza recibido.
    recibido=request.form.get('_csrf', '')
    # Devuelve el resultado al código que llamó la función.
    return bool(esperado and recibido and hmac.compare_digest(esperado,recibido))

# Define la función login.
@autenticacion_bp.route('/login',methods=['GET','POST'])
def login():
    # Evalúa la condición antes de continuar.
    if session.get('usuario_id'):
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('publico.inicio'))
    # Evalúa la condición antes de continuar.
    if request.method=='POST':
        # Evalúa la condición antes de continuar.
        if not comprobar_csrf():
            # Ejecuta flash.
            flash('Formulario caducado. Intenta nuevamente.','error')
            # Devuelve el resultado al código que llamó la función.
            return redirect(url_for('autenticacion.login'))
        # Actualiza identificador.
        identificador=request.form.get('identificador','').strip()
        # Actualiza password.
        password=request.form.get('password','')
        # Evalúa la condición antes de continuar.
        if not identificador or not password or len(identificador)>120:
            # Ejecuta flash.
            flash('Ingresa tu usuario/correo y contraseña.','error')
        else:
            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Actualiza autenticado.
                autenticado=AutenticacionService().validar(identificador,password)
            except (Error,OSError,ValueError):
                # Ejecuta log.exception.
                log.exception('No fue posible consultar la base de autenticación')
                # Ejecuta flash.
                flash('No se pudo consultar la base de datos. Revisa la conexión.','error')
            else:
                # Evalúa la condición antes de continuar.
                if autenticado:
                    # Ejecuta session.clear.
                    session.clear()
                    # Actualiza session['usuario_id'].
                    session['usuario_id']=autenticado['id']
                    # Actualiza session['rol'].
                    session['rol']=autenticado['rol']
                    # Actualiza session['identificador'].
                    session['identificador']=autenticado['identificador']
                    # Se recupera la sucursal del empleado en el servidor, no desde el formulario.
                    if autenticado['rol'] in ('GERENTE','CAJERO'):
                        # Ejecuta el bloque con manejo de excepciones.
                        try:
                            # Importa las dependencias necesarias para este módulo.
                            from app.repositories.conexion_mysql import ConexionMySQL
                            # Administra el recurso mediante un contexto.
                            with ConexionMySQL().abrir() as bd:
                                # Actualiza cr.
                                cr=bd.cursor(dictionary=True)
                                # Ejecuta cr.execute.
                                cr.execute('''SELECT e.id_sucursal, s.nombre AS sucursal_nombre
                                    FROM usuarios u JOIN directorio_empleados e
                                    ON e.id_empleado_global=u.id_empleado_global
                                    LEFT JOIN sucursales s ON s.id_sucursal=e.id_sucursal
                                    WHERE u.id_usuario=%s''',(autenticado['id'],))
                                # Actualiza fila.
                                fila=cr.fetchone();cr.close()
                                # Evalúa la condición antes de continuar.
                                if fila and int(fila['id_sucursal']) in (1,2):
                                    # Actualiza session['sucursal_id'].
                                    session['sucursal_id']=int(fila['id_sucursal'])
                                    # Actualiza session['sucursal_nombre'].
                                    session['sucursal_nombre']='Banco Central' if int(fila['id_sucursal'])==1 else 'Sucursal Otay'
                        except (Error,OSError):
                            # Ejecuta log.exception.
                            log.exception('No se pudo resolver sucursal de sesión')
                    elif autenticado['rol']=='ADMINISTRADOR':
                        # Actualiza session['sucursal_id'].
                        session['sucursal_id']=1
                        # Actualiza session['sucursal_nombre'].
                        session['sucursal_nombre']='Banco Central'
                    else:
                        # Actualiza session['sucursal_nombre'].
                        session['sucursal_nombre']='Portal del cliente'

                    # Actualiza session.permanent.
                    session.permanent=True
                    # Ejecuta el bloque con manejo de excepciones.
                    try:
                        # Ejecuta AutenticacionService().repositorio.actualizar_ultimo_acceso.
                        AutenticacionService().repositorio.actualizar_ultimo_acceso(autenticado['id'])
                    except (Error,OSError):
                        # Ejecuta log.warning.
                        log.warning('No fue posible actualizar último acceso')
                    # Devuelve el resultado al código que llamó la función.
                    return redirect(url_for('publico.inicio'))
                # Ejecuta flash.
                flash('Credenciales incorrectas o usuario deshabilitado.','error')
    # Devuelve el resultado al código que llamó la función.
    return render_template('auth/login.html',csrf=token_csrf())

# Define la función salir.
@autenticacion_bp.post('/salir')
def salir():
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():
        # Ejecuta flash.
        flash('La solicitud no es válida.','error')
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for('publico.inicio'))
    # Ejecuta session.clear.
    session.clear()
    # Devuelve el resultado al código que llamó la función.
    return redirect(url_for('autenticacion.login'))
