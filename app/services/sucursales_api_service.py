
"""Comunicación segura servidor-servidor con las sucursales.

Solo simulación académica: HTTPS/Tailscale recomendado; sin dinero real.
"""

# Importa las dependencias necesarias para este módulo.
import json
# Importa las dependencias necesarias para este módulo.
import os
# Importa las dependencias necesarias para este módulo.
from datetime import datetime
# Importa las dependencias necesarias para este módulo.
from urllib.request import Request, urlopen
# Importa las dependencias necesarias para este módulo.
from urllib.error import HTTPError, URLError

# Importa las dependencias necesarias para este módulo.
from app.repositories.conexion_mysql import ConexionMySQL


# Define la clase SucursalAPIError.
class SucursalAPIError(Exception):
    pass


# Define la clase SucursalesAPIService.
class SucursalesAPIService:

    # Define la función configuracion.
    def configuracion(self, id_sucursal):
        # El Banco Central es MySQL y no tiene API operativa local.
        nombre = {'2': 'OTAY'}.get(str(id_sucursal))

        # Evalúa la condición antes de continuar.
        if not nombre:
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError('Sucursal sin API configurada')

        # Actualiza url.
        url = os.getenv(f'API_{nombre}_URL', '').rstrip('/')
        # Actualiza token.
        token = os.getenv(f'API_{nombre}_TOKEN', '')

        # Evalúa la condición antes de continuar.
        if (
            not (url.startswith('http://') or url.startswith('https://'))
            or len(token) < 32
        ):
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError(
                'Configura URL y token de la sucursal en .env'
            )

        # Devuelve el resultado al código que llamó la función.
        return url, token

    # Define la función solicitar.
    def solicitar(self, sucursal, ruta, metodo='GET', datos=None, *, permitir_no_encontrada=False):
        # Actualiza (url, token).
        url, token = self.configuracion(sucursal)

        # Actualiza encabezado.
        encabezado = {
            'X-BMT-API-Key': token,
            'Content-Type': 'application/json'
        }

        # Actualiza cuerpo.
        cuerpo = json.dumps(datos).encode() if datos is not None else None

        # Actualiza req.
        req = Request(
            url + ruta,
            data=cuerpo,
            headers=encabezado,
            method=metodo
        )

        # Ejecuta el bloque con manejo de excepciones.
        try:
            # Administra el recurso mediante un contexto.
            with urlopen(req, timeout=8) as resp:
                # Actualiza respuesta.
                respuesta = json.load(resp)

            # Evalúa la condición antes de continuar.
            if (
                respuesta.get('id_sucursal') is not None
                and str(respuesta['id_sucursal']) != str(sucursal)
            ):
                # Interrumpe la operación y comunica el error.
                raise SucursalAPIError(
                    'La API respondió con otra sucursal'
                )

            # Devuelve el resultado al código que llamó la función.
            return respuesta

        except HTTPError as exc:
            # Evalúa la condición antes de continuar.
            if permitir_no_encontrada and exc.code == 404:
                # Devuelve el resultado al código que llamó la función.
                return None
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError(
                f'La API devolvió error HTTP {exc.code}'
            ) from exc

        except (URLError, OSError, TimeoutError, ValueError) as exc:
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError(
                'No se pudo verificar la respuesta de la sucursal. '
                'Revisa antes de reintentar.'
            ) from exc

    # Define la función sincronizar.
    def sincronizar(self, sucursal):

        # Actualiza respuesta.
        respuesta = self.solicitar(
            sucursal,
            '/api/sucursal/snapshot'
        )

        # Evalúa la condición antes de continuar.
        if str(respuesta.get('id_sucursal')) != str(sucursal):
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError(
                'El origen de la réplica no coincide '
                'con la sucursal solicitada'
            )

        # Actualiza registros.
        registros = respuesta.get('registros')

        # Evalúa la condición antes de continuar.
        if not isinstance(registros, dict):
            # Interrumpe la operación y comunica el error.
            raise SucursalAPIError('Snapshot inválido')

        # Actualiza mapa.
        mapa = [
            ('cuentas', 'replica_cuentas', 'id_cuenta_global'),
            ('movimientos', 'replica_movimientos', 'id_movimiento_global'),
            ('tarjetas', 'replica_tarjetas', 'id_tarjeta_global'),
            ('creditos', 'replica_creditos_tarjeta', 'id_credito_global')
        ]

        # Actualiza permitidos.
        permitidos = {
            'id_cuenta_global',
            'id_movimiento_global',
            'id_tarjeta_global',
            'id_cliente_global',
            'referencia_operacion',
            'id_credito_global',
            'id_tipo_movimiento',
            'monto',
            'saldo',
            'saldo_anterior',
            'saldo_posterior',
            'estatus',
            'tipo',
            'ultimos_cuatro',
            'fecha_vencimiento',
            'fecha_hora',
            'fecha_movimiento',
            'limite_credito',
            'saldo_utilizado',
            'fecha_corte',
            'estado',
            'numero_enmascarado'
        }

        # Actualiza conteo.
        conteo = {}

        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            # Actualiza cur.
            cur = cn.cursor(dictionary=True)

            # Ejecuta el bloque con manejo de excepciones.
            try:
                # Recorre los elementos de la colección.
                for clave, tabla, pk in mapa:

                    # Ejecuta cur.execute.
                    cur.execute(f'SHOW COLUMNS FROM `{tabla}`')

                    # Actualiza columnas.
                    columnas = {
                        r['Field']
                        for r in cur.fetchall()
                    }

                    # Actualiza filas.
                    filas = registros.get(clave, [])

                    # Evalúa la condición antes de continuar.
                    if not isinstance(filas, list) or len(filas) > 1000:
                        # Interrumpe la operación y comunica el error.
                        raise SucursalAPIError(
                            'Volumen de snapshot inválido'
                        )

                    # Recorre los elementos de la colección.
                    for registro in filas:

                        # Evalúa la condición antes de continuar.
                        if not isinstance(registro, dict):
                            # Interrumpe la operación y comunica el error.
                            raise SucursalAPIError(
                                'Registro de snapshot inválido'
                            )

                        # Evalúa la condición antes de continuar.
                        if not registro.get(pk):
                            # Interrumpe la operación y comunica el error.
                            raise SucursalAPIError(
                                'Identificador de réplica faltante'
                            )

                        # Copiar únicamente campos autorizados
                        # que también existan en la tabla MySQL.
                        data = {
                            k: v
                            for k, v in registro.items()
                            if k in columnas and k in permitidos
                        }

                        # CORRECCIÓN:
                        # SQL Server puede enviar fecha_hora,
                        # mientras que MySQL requiere fecha_movimiento.
                        if (
                            tabla == 'replica_movimientos'
                            and 'fecha_movimiento' in columnas
                        ):
                            # Actualiza fecha.
                            fecha = (
                                registro.get('fecha_movimiento')
                                or registro.get('fecha_hora')
                            )

                            # Evalúa la condición antes de continuar.
                            if not fecha:
                                # Interrumpe la operación y comunica el error.
                                raise SucursalAPIError(
                                    'El movimiento '
                                    f'{registro.get(pk)} '
                                    'no contiene fecha para sincronizar'
                                )

                            # Actualiza data['fecha_movimiento'].
                            data['fecha_movimiento'] = fecha

                        # Tarjetas: conservar únicamente
                        # los últimos cuatro caracteres.
                        if (
                            'ultimos_cuatro' in columnas
                            and registro.get('numero_enmascarado')
                        ):
                            # Actualiza data['ultimos_cuatro'].
                            data['ultimos_cuatro'] = (
                                str(registro['numero_enmascarado'])[-4:]
                            )

                        # Evalúa la condición antes de continuar.
                        if tabla=='replica_creditos_tarjeta' and registro.get('estado') in ('ACTIVO','BLOQUEADO','CANCELADO'):
                            # Actualiza data['estatus'].
                            data['estatus']=registro['estado']
                        # Identificar la sucursal de origen.
                        if 'id_sucursal' in columnas:
                            # Actualiza data['id_sucursal'].
                            data['id_sucursal'] = int(sucursal)

                        # Versión de réplica.
                        if 'version_dato' in columnas:
                            # Actualiza data['version_dato'].
                            data['version_dato'] = 1

                        # Marca de actualización.
                        if 'fecha_actualizacion_origen' in columnas:
                            # Actualiza data['fecha_actualizacion_origen'].
                            data['fecha_actualizacion_origen'] = datetime.now()

                        # Referencia del movimiento.
                        if (
                            'descripcion' in columnas
                            and registro.get('referencia_operacion')
                        ):
                            # Actualiza data['descripcion'].
                            data['descripcion'] = (
                                'Ref. '
                                + str(registro['referencia_operacion'])[:36]
                            )

                        # Créditos de tarjetas.
                        if (
                            'credito_utilizado' in columnas
                            and registro.get('saldo_utilizado') is not None
                        ):
                            # Actualiza data['credito_utilizado'].
                            data['credito_utilizado'] = (
                                registro['saldo_utilizado']
                            )

                        # Momento en que Central recibe la réplica.
                        if 'fecha_sincronizacion' in columnas:
                            # Actualiza data['fecha_sincronizacion'].
                            data['fecha_sincronizacion'] = datetime.now()

                        # Evalúa la condición antes de continuar.
                        if pk not in data:
                            # Interrumpe la operación y comunica el error.
                            raise SucursalAPIError(
                                'Identificador de réplica no válido'
                            )

                        # Actualiza claves.
                        claves = list(data.keys())

                        # Actualiza updates.
                        updates = [
                            k
                            for k in claves
                            if k != pk
                        ]

                        # Actualiza comando.
                        comando = (
                            f'INSERT INTO `{tabla}` ('
                            + ','.join(f'`{k}`' for k in claves)
                            + ') VALUES ('
                            + ','.join(['%s'] * len(claves))
                            + ')'
                        )

                        # Evalúa la condición antes de continuar.
                        if updates:
                            # Actualiza comando.
                            comando += (
                                ' ON DUPLICATE KEY UPDATE '
                                + ','.join(
                                    f'`{k}`=VALUES(`{k}`)'
                                    for k in updates
                                )
                            )

                        # Ejecuta cur.execute.
                        cur.execute(
                            comando,
                            tuple(data.values())
                        )

                    # Actualiza conteo[clave].
                    conteo[clave] = len(filas)

                # Solo confirmar si todas las tablas
                # se sincronizaron correctamente.
                cn.commit()

            except Exception:
                # Ejecuta cn.rollback.
                cn.rollback()
                # Interrumpe la operación y comunica el error.
                raise

            finally:
                # Ejecuta cur.close.
                cur.close()

        # Devuelve el resultado al código que llamó la función.
        return conteo
