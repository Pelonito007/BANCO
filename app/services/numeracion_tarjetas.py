"""Identificadores de tarjetas de simulación, no números de redes de pago reales."""
# Importa las dependencias necesarias para este módulo.
import secrets
# Importa las dependencias necesarias para este módulo.
import re


# Define la función candidato.
def candidato(terminacion):
    # Evalúa la condición antes de continuar.
    if not re.fullmatch(r'[0-9]{4}', str(terminacion)):
        # Interrumpe la operación y comunica el error.
        raise ValueError('Terminación de tarjeta inválida')
    # Devuelve el resultado al código que llamó la función.
    return '99' + str(secrets.randbelow(10**10)).zfill(10) + str(terminacion)


# Define la función numero para tarjeta.
def numero_para_tarjeta(cur, tarjeta):
    """Solo llamar con tarjetas previamente autorizadas. El UNIQUE evita duplicados."""
    # Actualiza clave.
    clave = tarjeta['id_tarjeta_global']
    # Ejecuta cur.execute.
    cur.execute('SELECT numero_tarjeta FROM central_numeros_tarjeta WHERE id_tarjeta_global=%s', (clave,))
    # Actualiza fila.
    fila = cur.fetchone()
    # Evalúa la condición antes de continuar.
    if fila:
        # Devuelve el resultado al código que llamó la función.
        return fila['numero_tarjeta']
    # Recorre los elementos de la colección.
    for _ in range(10):
        # Actualiza numero.
        numero = candidato(tarjeta['ultimos_cuatro'])
        # Ejecuta cur.execute.
        cur.execute('''INSERT INTO central_numeros_tarjeta (id_tarjeta_global, numero_tarjeta)
                       VALUES (%s,%s) ON DUPLICATE KEY UPDATE id_tarjeta_global=id_tarjeta_global''', (clave,numero))
        # Ejecuta cur.execute.
        cur.execute('SELECT numero_tarjeta FROM central_numeros_tarjeta WHERE id_tarjeta_global=%s FOR UPDATE', (clave,))
        # Actualiza fila.
        fila = cur.fetchone()
        # Evalúa la condición antes de continuar.
        if fila:
            # Devuelve el resultado al código que llamó la función.
            return fila['numero_tarjeta']
    # Interrumpe la operación y comunica el error.
    raise ValueError('No se pudo asignar un número único de tarjeta')


# Define la función formatear.
def formatear(numero):
    # Evalúa la condición antes de continuar.
    if not re.fullmatch(r'[0-9]{16}', str(numero)):
        # Interrumpe la operación y comunica el error.
        raise ValueError('Número de tarjeta inválido')
    # Devuelve el resultado al código que llamó la función.
    return ' '.join(numero[i:i+4] for i in range(0,16,4))
