
"""Comunicación segura servidor-servidor con las sucursales.

Solo simulación académica: HTTPS/Tailscale recomendado; sin dinero real.
"""

import json
import os
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from app.repositories.conexion.conexion_mysql import ConexionMySQL


class SucursalAPIError(Exception):
    pass


class SucursalesAPIService:

    def configuracion(self, id_sucursal):
        # El Banco Central es MySQL y no tiene API operativa local.
        nombre = {'2': 'OTAY'}.get(str(id_sucursal))

        if not nombre:
            raise SucursalAPIError('Sucursal sin API configurada')

        url = os.getenv(f'API_{nombre}_URL', '').rstrip('/')
        token = os.getenv(f'API_{nombre}_TOKEN', '')

        if (
            not (url.startswith('http://') or url.startswith('https://'))
            or len(token) < 32
        ):
            raise SucursalAPIError(
                'Configura URL y token de la sucursal en .env'
            )

        return url, token

    def solicitar(self, sucursal, ruta, metodo='GET', datos=None, *, permitir_no_encontrada=False):
        url, token = self.configuracion(sucursal)

        encabezado = {
            'X-BMT-API-Key': token,
            'Content-Type': 'application/json'
        }

        cuerpo = json.dumps(datos).encode() if datos is not None else None

        req = Request(
            url + ruta,
            data=cuerpo,
            headers=encabezado,
            method=metodo
        )

        try:
            # Administra el recurso mediante un contexto.
            with urlopen(req, timeout=8) as resp:
                respuesta = json.load(resp)

            if (
                respuesta.get('id_sucursal') is not None
                and str(respuesta['id_sucursal']) != str(sucursal)
            ):
                raise SucursalAPIError(
                    'La API respondió con otra sucursal'
                )

            return respuesta

        except HTTPError as exc:
            if permitir_no_encontrada and exc.code == 404:
                return None
            raise SucursalAPIError(
                f'La API devolvió error HTTP {exc.code}'
            ) from exc

        except (URLError, OSError, TimeoutError, ValueError) as exc:
            raise SucursalAPIError(
                'No se pudo verificar la respuesta de la sucursal. '
                'Revisa antes de reintentar.'
            ) from exc

    def sincronizar(self, sucursal):

        respuesta = self.solicitar(
            sucursal,
            '/api/sucursal/snapshot'
        )

        if str(respuesta.get('id_sucursal')) != str(sucursal):
            raise SucursalAPIError(
                'El origen de la réplica no coincide '
                'con la sucursal solicitada'
            )

        registros = respuesta.get('registros')

        if not isinstance(registros, dict):
            raise SucursalAPIError('Snapshot inválido')

        mapa = [
            ('cuentas', 'replica_cuentas', 'id_cuenta_global'),
            ('movimientos', 'replica_movimientos', 'id_movimiento_global'),
            ('tarjetas', 'replica_tarjetas', 'id_tarjeta_global'),
            ('creditos', 'replica_creditos_tarjeta', 'id_credito_global')
        ]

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

        conteo = {}

        # Administra el recurso mediante un contexto.
        with ConexionMySQL().abrir() as cn:
            cur = cn.cursor(dictionary=True)

            try:
                for clave, tabla, pk in mapa:

                    cur.execute(f'SHOW COLUMNS FROM `{tabla}`')

                    columnas = {
                        r['Field']
                        for r in cur.fetchall()
                    }

                    filas = registros.get(clave, [])

                    if not isinstance(filas, list) or len(filas) > 1000:
                        raise SucursalAPIError(
                            'Volumen de snapshot inválido'
                        )

                    for registro in filas:

                        if not isinstance(registro, dict):
                            raise SucursalAPIError(
                                'Registro de snapshot inválido'
                            )

                        if not registro.get(pk):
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
                            fecha = (
                                registro.get('fecha_movimiento')
                                or registro.get('fecha_hora')
                            )

                            if not fecha:
                                raise SucursalAPIError(
                                    'El movimiento '
                                    f'{registro.get(pk)} '
                                    'no contiene fecha para sincronizar'
                                )

                            data['fecha_movimiento'] = fecha

                        # Tarjetas: conservar únicamente
                        # los últimos cuatro caracteres.
                        if (
                            'ultimos_cuatro' in columnas
                            and registro.get('numero_enmascarado')
                        ):
                            data['ultimos_cuatro'] = (
                                str(registro['numero_enmascarado'])[-4:]
                            )

                        if tabla=='replica_creditos_tarjeta' and registro.get('estado') in ('ACTIVO','BLOQUEADO','CANCELADO'):
                            data['estatus']=registro['estado']
                        # Identificar la sucursal de origen.
                        if 'id_sucursal' in columnas:
                            data['id_sucursal'] = int(sucursal)

                        # Versión de réplica.
                        if 'version_dato' in columnas:
                            data['version_dato'] = 1

                        # Marca de actualización.
                        if 'fecha_actualizacion_origen' in columnas:
                            data['fecha_actualizacion_origen'] = datetime.now()

                        # Referencia del movimiento.
                        if (
                            'descripcion' in columnas
                            and registro.get('referencia_operacion')
                        ):
                            data['descripcion'] = (
                                'Ref. '
                                + str(registro['referencia_operacion'])[:36]
                            )

                        # Créditos de tarjetas.
                        if (
                            'credito_utilizado' in columnas
                            and registro.get('saldo_utilizado') is not None
                        ):
                            data['credito_utilizado'] = (
                                registro['saldo_utilizado']
                            )

                        # Momento en que Central recibe la réplica.
                        if 'fecha_sincronizacion' in columnas:
                            data['fecha_sincronizacion'] = datetime.now()

                        if pk not in data:
                            raise SucursalAPIError(
                                'Identificador de réplica no válido'
                            )

                        claves = list(data.keys())

                        updates = [
                            k
                            for k in claves
                            if k != pk
                        ]

                        comando = (
                            f'INSERT INTO `{tabla}` ('
                            + ','.join(f'`{k}`' for k in claves)
                            + ') VALUES ('
                            + ','.join(['%s'] * len(claves))
                            + ')'
                        )

                        if updates:
                            comando += (
                                ' ON DUPLICATE KEY UPDATE '
                                + ','.join(
                                    f'`{k}`=VALUES(`{k}`)'
                                    for k in updates
                                )
                            )

                        cur.execute(
                            comando,
                            tuple(data.values())
                        )

                    conteo[clave] = len(filas)

                # Solo confirmar si todas las tablas
                # se sincronizaron correctamente.
                cn.commit()

            except Exception:
                cn.rollback()
                raise

            finally:
                cur.close()

        return conteo
