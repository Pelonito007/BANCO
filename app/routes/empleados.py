"""Listado y alta de empleados mediante modal; acceso exclusivo Administrador."""
# Importa las dependencias necesarias para este módulo.
import logging
# Importa las dependencias necesarias para este módulo.
from flask import Blueprint, flash, redirect, render_template, request, url_for
# Importa las dependencias necesarias para este módulo.
from mysql.connector import Error, IntegrityError
# Importa las dependencias necesarias para este módulo.
from app.services.permisos import requiere_central
# Importa las dependencias necesarias para este módulo.
from app.services.empleados_service import EmpleadosService
# Importa las dependencias necesarias para este módulo.
from app.repositories.empleados_repository import EsquemaIncompatible
# Importa las dependencias necesarias para este módulo.
from app.routes.autenticacion import comprobar_csrf

# Actualiza log.
log = logging.getLogger(__name__)
# Actualiza empleados_bp.
empleados_bp = Blueprint("empleados", __name__, url_prefix="/central/empleados")


# Define la función  pantalla.
def _pantalla(form_data=None, abrir_modal=False):
    # Actualiza servicio.
    servicio = EmpleadosService()
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza empleados.
        empleados = servicio.repositorio.listar()
        # Actualiza error.
        error = None
    except (Error, OSError, EsquemaIncompatible) as exc:
        # Ejecuta log.exception.
        log.exception("No se pudo consultar empleados")
        # Actualiza empleados.
        empleados = []
        # Actualiza error.
        error = str(exc) if isinstance(exc, EsquemaIncompatible) else "No se pudo consultar la base de datos."
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Actualiza sucursales.
        sucursales = servicio.repositorio.sucursales()
    except (Error, OSError):
        # Ejecuta log.exception.
        log.exception("No se pudieron cargar sucursales")
        # Actualiza sucursales.
        sucursales = []
        # Ejecuta flash.
        flash("No se pudieron cargar las sucursales.", "error")
    # Devuelve el resultado al código que llamó la función.
    return render_template(
        "central/empleados.html", empleados=empleados, error=error,
        sucursales=sucursales, form_data=form_data or {}, abrir_modal=abrir_modal,
    )


# Define la función listado.
@empleados_bp.get("/")
@requiere_central
def listado():
    # Devuelve el resultado al código que llamó la función.
    return _pantalla(abrir_modal=request.args.get("modal") == "1")


# Define la función nuevo.
@empleados_bp.route("/nuevo", methods=["GET", "POST"])
@requiere_central
def nuevo():
    # Evalúa la condición antes de continuar.
    if request.method == "GET":
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for("empleados.listado", modal=1))
    # Evalúa la condición antes de continuar.
    if not comprobar_csrf():
        # Ejecuta flash.
        flash("Formulario caducado. Intenta nuevamente.", "error")
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for("empleados.listado", modal=1))
    # Ejecuta el bloque con manejo de excepciones.
    try:
        # Ejecuta EmpleadosService().registrar.
        EmpleadosService().registrar(request.form)
    except (ValueError, EsquemaIncompatible) as exc:
        # Ejecuta flash.
        flash(str(exc), "error")
    except IntegrityError:
        # Ejecuta flash.
        flash("No se pudo registrar: correo, usuario o relación duplicada/inválida.", "error")
    except (Error, OSError):
        # Ejecuta log.exception.
        log.exception("Error al registrar empleado")
        # Ejecuta flash.
        flash("No se pudo registrar el empleado en MySQL.", "error")
    else:
        # Ejecuta flash.
        flash("Empleado registrado correctamente.", "success")
        # Devuelve el resultado al código que llamó la función.
        return redirect(url_for("empleados.listado"))
    # Devolver el formulario abierto, reteniendo los datos no sensibles.
    datos = {clave: valor for clave, valor in request.form.items()
             if clave not in {"password", "confirmar_password", "_csrf"}}
    # Devuelve el resultado al código que llamó la función.
    return _pantalla(form_data=datos, abrir_modal=True)
