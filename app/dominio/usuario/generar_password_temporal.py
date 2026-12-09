"""Generación de contraseña temporal para el alta y el restablecimiento.

Decisión D-C: el sistema genera la contraseña y la muestra una sola vez.
La contraseña se arma con ``secrets`` (no ``random``), garantiza al menos
una mayúscula, una minúscula y un dígito, y cumple la política de
``validar_fortaleza_password``.
"""

import secrets
import string

from app.dominio.usuario.validar_password import validar_fortaleza_password

# Alfabeto sin caracteres ambiguos (0/O, 1/l/I) para que se pueda dictar
# por teléfono sin errores.
_MINUSCULAS = 'abcdefghijkmnopqrstuvwxyz'
_MAYUSCULAS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
_DIGITOS = '23456789'
_SIMBOLOS = '@#$%&*?'
_TODOS = _MINUSCULAS + _MAYUSCULAS + _DIGITOS + _SIMBOLOS


def generar_password_temporal(longitud: int = 16) -> str:
    """Genera una contraseña que cumple la política de fortaleza.

    Se asegura de incluir al menos un carácter de cada clase exigida y se
    baraja con ``secrets`` para no dejar el patrón en posiciones fijas.
    """
    if longitud < 12:
        raise ValueError('La contraseña temporal debe tener al menos 12 caracteres')

    caracteres = [
        secrets.choice(_MINUSCULAS),
        secrets.choice(_MAYUSCULAS),
        secrets.choice(_DIGITOS),
        secrets.choice(_SIMBOLOS),
    ]
    caracteres += [secrets.choice(_TODOS) for _ in range(longitud - len(caracteres))]

    # Barajado criptográficamente seguro (Fisher-Yates con secrets).
    for i in range(len(caracteres) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        caracteres[i], caracteres[j] = caracteres[j], caracteres[i]

    password = ''.join(caracteres)

    # Validación defensiva: la generación nunca debe producir una contraseña
    # que la política rechace.
    validar_fortaleza_password(password)

    return password
