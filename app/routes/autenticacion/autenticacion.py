"""Rutas de inicio y cierre de sesión. CSRF en formularios POST."""
import hmac
import logging
import secrets
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from mysql.connector import Error
from app.services.seguridad.autenticacion_service import AutenticacionService

log=logging.getLogger(__name__)
autenticacion_bp=Blueprint('autenticacion', __name__, url_prefix='/acceso')

def token_csrf():
    if '_csrf' not in session:
        session['_csrf']=secrets.token_urlsafe(32)
    return session['_csrf']

def comprobar_csrf():
    esperado=session.get('_csrf', '')
    recibido=request.form.get('_csrf', '')
    return bool(esperado and recibido and hmac.compare_digest(esperado,recibido))

@autenticacion_bp.route('/login',methods=['GET','POST'])
def login():
    if session.get('usuario_id'):
        return redirect(url_for('publico.inicio'))
    if request.method=='POST':
        if not comprobar_csrf():
            flash('Formulario caducado. Intenta nuevamente.','error')
            return redirect(url_for('autenticacion.login'))
        identificador=request.form.get('identificador','').strip()
        password=request.form.get('password','')
        if not identificador or not password or len(identificador)>120:
            flash('Ingresa tu usuario/correo y contraseña.','error')
        else:
            try:
                autenticado=AutenticacionService().validar(identificador,password)
            except (Error,OSError,ValueError):
                log.exception('No fue posible consultar la base de autenticación')
                flash('No se pudo consultar la base de datos. Revisa la conexión.','error')
            else:
                if autenticado:
                    session.clear()
                    session['usuario_id']=autenticado['id']
                    session['rol']=autenticado['rol']
                    session['identificador']=autenticado['identificador']
                    # Se recupera la sucursal del empleado en el servidor, no desde el formulario.
                    if autenticado['rol'] in ('GERENTE','CAJERO'):
                        try:
                            from app.repositories.conexion.conexion_mysql import ConexionMySQL
                            # Administra el recurso mediante un contexto.
                            with ConexionMySQL().abrir() as bd:
                                cr=bd.cursor(dictionary=True)
                                cr.execute('''SELECT e.id_sucursal, s.nombre AS sucursal_nombre
                                    FROM usuarios u JOIN directorio_empleados e
                                    ON e.id_empleado_global=u.id_empleado_global
                                    LEFT JOIN sucursales s ON s.id_sucursal=e.id_sucursal
                                    WHERE u.id_usuario=%s''',(autenticado['id'],))
                                fila=cr.fetchone();cr.close()
                                if fila and int(fila['id_sucursal']) in (1,2):
                                    session['sucursal_id']=int(fila['id_sucursal'])
                                    session['sucursal_nombre']='Banco Central' if int(fila['id_sucursal'])==1 else 'Sucursal Otay'
                        except (Error,OSError):
                            log.exception('No se pudo resolver sucursal de sesión')
                    elif autenticado['rol']=='ADMINISTRADOR':
                        session['sucursal_id']=1
                        session['sucursal_nombre']='Banco Central'
                    else:
                        session['sucursal_nombre']='Portal del cliente'

                    session.permanent=True
                    try:
                        AutenticacionService().repositorio.actualizar_ultimo_acceso(autenticado['id'])
                    except (Error,OSError):
                        log.warning('No fue posible actualizar último acceso')
                    return redirect(url_for('publico.inicio'))
                flash('Credenciales incorrectas o usuario deshabilitado.','error')
    return render_template('auth/login.html',csrf=token_csrf())

@autenticacion_bp.post('/salir')
def salir():
    if not comprobar_csrf():
        flash('La solicitud no es válida.','error')
        return redirect(url_for('publico.inicio'))
    session.clear()
    return redirect(url_for('autenticacion.login'))
