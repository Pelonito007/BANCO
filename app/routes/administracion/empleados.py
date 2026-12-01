"""Listado y alta de empleados mediante modal; acceso exclusivo Administrador."""
import logging
from flask import Blueprint, flash, redirect, render_template, request, url_for
from mysql.connector import Error, IntegrityError
from app.services.seguridad.permisos import requiere_central
from app.services.administracion.empleados_service import EmpleadosService
from app.repositories.administracion.empleados_repository import EsquemaIncompatible
from app.routes.autenticacion.autenticacion import comprobar_csrf

log = logging.getLogger(__name__)
empleados_bp = Blueprint("empleados", __name__, url_prefix="/central/empleados")


def _pantalla(form_data=None, abrir_modal=False):
    servicio = EmpleadosService()
    try:
        empleados = servicio.repositorio.listar()
        error = None
    except (Error, OSError, EsquemaIncompatible) as exc:
        log.exception("No se pudo consultar empleados")
        empleados = []
        error = str(exc) if isinstance(exc, EsquemaIncompatible) else "No se pudo consultar la base de datos."
    try:
        sucursales = servicio.repositorio.sucursales()
    except (Error, OSError):
        log.exception("No se pudieron cargar sucursales")
        sucursales = []
        flash("No se pudieron cargar las sucursales.", "error")
    return render_template(
        "central/empleados.html", empleados=empleados, error=error,
        sucursales=sucursales, form_data=form_data or {}, abrir_modal=abrir_modal,
    )


@empleados_bp.get("/")
@requiere_central
def listado():
    return _pantalla(abrir_modal=request.args.get("modal") == "1")


@empleados_bp.route("/nuevo", methods=["GET", "POST"])
@requiere_central
def nuevo():
    if request.method == "GET":
        return redirect(url_for("empleados.listado", modal=1))
    if not comprobar_csrf():
        flash("Formulario caducado. Intenta nuevamente.", "error")
        return redirect(url_for("empleados.listado", modal=1))
    try:
        EmpleadosService().registrar(request.form)
    except (ValueError, EsquemaIncompatible) as exc:
        flash(str(exc), "error")
    except IntegrityError:
        flash("No se pudo registrar: correo, usuario o relación duplicada/inválida.", "error")
    except (Error, OSError):
        log.exception("Error al registrar empleado")
        flash("No se pudo registrar el empleado en MySQL.", "error")
    else:
        flash("Empleado registrado correctamente.", "success")
        return redirect(url_for("empleados.listado"))
    # Devolver el formulario abierto, reteniendo los datos no sensibles.
    datos = {clave: valor for clave, valor in request.form.items()
             if clave not in {"password", "confirmar_password", "_csrf"}}
    return _pantalla(form_data=datos, abrir_modal=True)
