"""Contraseñas: dos funciones para el resto del proyecto.

Un hash es una huella que permite comprobar una contraseña sin guardarla
como texto. No es cifrado reversible: no existe una función para recuperarla.
Werkzeug ya viene con Flask. Reutilizamos su implementación en lugar de
programar un algoritmo de seguridad propio.
"""

import bcrypt  # Solo comprueba hashes guardados por versiones anteriores.
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password):
    """Recibe una contraseña y devuelve la huella que se guardará en MySQL.

    La biblioteca añade un valor aleatorio (sal) a cada hash. Por eso dos
    cuentas con la misma contraseña no tienen la misma huella almacenada.
    """
    return generate_password_hash(password)


def verify_password(stored, password):
    """Devuelve True si la contraseña coincide con el hash almacenado.

    stored es el valor de usuarios.password_hash; password viene del formulario.
    Los prefijos $2y$, $2b$ y $2a$ identifican contraseñas antiguas en bcrypt.
    Las cuentas nuevas usan la función hash_password de este mismo archivo.
    """
    if stored.startswith(("$2y$", "$2b$", "$2a$")):
        try:
            # bcrypt antiguo solo consideraba los primeros 72 bytes.
            # Conservamos ese comportamiento únicamente para cuentas heredadas.
            return bcrypt.checkpw(password.encode()[:72], stored.encode())
        except ValueError:
            return False
    try:
        return check_password_hash(stored, password)
    except ValueError:
        # Un hash inválido debe rechazar el acceso, no detener la aplicación.
        return False
