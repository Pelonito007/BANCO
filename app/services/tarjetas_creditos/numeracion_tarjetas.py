"""Identificadores de tarjetas de simulación, no números de redes de pago reales."""
import secrets
import re


def candidato(terminacion):
    if not re.fullmatch(r'[0-9]{4}', str(terminacion)):
        raise ValueError('Terminación de tarjeta inválida')
    return '99' + str(secrets.randbelow(10**10)).zfill(10) + str(terminacion)


def numero_para_tarjeta(cur, tarjeta):
    """Solo llamar con tarjetas previamente autorizadas. El UNIQUE evita duplicados."""
    clave = tarjeta['id_tarjeta_global']
    cur.execute('SELECT numero_tarjeta FROM central_numeros_tarjeta WHERE id_tarjeta_global=%s', (clave,))
    fila = cur.fetchone()
    if fila:
        return fila['numero_tarjeta']
    for _ in range(10):
        numero = candidato(tarjeta['ultimos_cuatro'])
        cur.execute('''INSERT INTO central_numeros_tarjeta (id_tarjeta_global, numero_tarjeta)
                       VALUES (%s,%s) ON DUPLICATE KEY UPDATE id_tarjeta_global=id_tarjeta_global''', (clave,numero))
        cur.execute('SELECT numero_tarjeta FROM central_numeros_tarjeta WHERE id_tarjeta_global=%s FOR UPDATE', (clave,))
        fila = cur.fetchone()
        if fila:
            return fila['numero_tarjeta']
    raise ValueError('No se pudo asignar un número único de tarjeta')


def formatear(numero):
    if not re.fullmatch(r'[0-9]{16}', str(numero)):
        raise ValueError('Número de tarjeta inválido')
    return ' '.join(numero[i:i+4] for i in range(0,16,4))
