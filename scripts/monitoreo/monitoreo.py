"""Comprueba una vez el portal BMT, MySQL Central y la API privada de Otay."""

import argparse
import json
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import urlopen

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))


def portal_disponible(puerto, host="127.0.0.1"):
    with urlopen(f"http://{host}:{puerto}/api/salud", timeout=5) as respuesta:
        datos = json.load(respuesta)
    return datos.get("estado") == "ok" and datos.get("servicio") == "banco-municipal-tijuana"


def mysql_disponible():
    from app.repositories.conexion.conexion_mysql import ConexionMySQL

    with ConexionMySQL().abrir() as conexion, closing(conexion.cursor()) as cursor:
        cursor.execute("SELECT 1")
        return cursor.fetchone()[0] == 1


def otay_disponible():
    from dotenv import load_dotenv
    from app.services.sucursales.sucursales_api_service import SucursalesAPIService

    load_dotenv(RAIZ / ".env", override=True)
    datos = SucursalesAPIService().solicitar(2, "/api/sucursal/salud")
    return (
        datos.get("estado") == "ok"
        and str(datos.get("id_sucursal")) == "2"
        and datos.get("motor") == "sqlserver"
    )


def comprobar(nombre, consulta, ayuda):
    inicio = perf_counter()
    detalle = ""
    try:
        correcto = consulta()
        if not correcto:
            detalle = "Respuesta inesperada."
    except Exception as exc:
        # Cada servicio se comprueba aunque falle el anterior. Solo se muestran
        # la clase de error o el estado HTTP, sin datos de conexión.
        correcto = False
        causa = exc.__cause__ or exc
        detalle = f"HTTP {causa.code}." if isinstance(causa, HTTPError) else f"{type(causa).__name__}."
    tiempo_ms = (perf_counter() - inicio) * 1000
    estado = "OK" if correcto else "ALERTA"
    print(f"{estado:6} {nombre:23} {tiempo_ms:7.0f} ms")
    if not correcto:
        print(f"       {detalle} {ayuda}")
    return correcto


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puerto-portal", type=int, default=5000,
                        help="Puerto local del portal Flask (predeterminado: 5000).")
    parser.add_argument("--host-portal", default="127.0.0.1", help="IP de escucha de Flask/Waitress")
    args = parser.parse_args()
    if not 1 <= args.puerto_portal <= 65535:
        parser.error("El puerto del portal debe estar entre 1 y 65535.")

    hora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"Banco Municipal de Tijuana | {hora}")
    resultados = [
        comprobar("Portal Flask", lambda: portal_disponible(args.puerto_portal, args.host_portal),
                  "Revisa si el portal está escuchando en el puerto indicado."),
        comprobar("MySQL Central", mysql_disponible,
                  "Revisa el servicio MySQL, las dependencias y el .env de Central."),
        comprobar("Otay API + SQL Server", otay_disponible,
                  "Revisa Tailscale, URL, token, API y SQL Server de Otay."),
    ]
    return 0 if all(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())