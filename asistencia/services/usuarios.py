import secrets

from django.contrib.auth import get_user_model
from django.db import transaction

from ..models import PerfilUsuario

# Sin caracteres que se confunden al dictarlos (0/O, 1/l/I)
ALFABETO = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def generar_temporal(largo=12):
    while True:
        clave = "".join(secrets.choice(ALFABETO) for _ in range(largo))
        if any(c.isdigit() for c in clave) and any(c.isalpha() for c in clave):
            return clave


@transaction.atomic
def crear_usuario(usuario, rol, departamentos=()):
    """Guarda el usuario con su perfil y devuelve la contraseña temporal."""
    temporal = generar_temporal()
    usuario.set_password(temporal)
    usuario.save()
    perfil = PerfilUsuario.objects.create(usuario=usuario, rol=rol, debe_cambiar_contrasena=True)
    if rol == PerfilUsuario.Rol.SUPERVISOR:
        perfil.departamentos.set(departamentos)
    return temporal


@transaction.atomic
def restablecer_contrasena(usuario):
    """Asigna otra contraseña temporal; también cierra las sesiones abiertas del usuario."""
    temporal = generar_temporal()
    usuario.set_password(temporal)
    usuario.save(update_fields=["password"])
    PerfilUsuario.objects.filter(usuario=usuario).update(debe_cambiar_contrasena=True)
    return temporal


def restablecibles():
    """Las cuentas de super admin se administran por consola o por su dueño."""
    return get_user_model().objects.filter(is_superuser=False, perfil__isnull=False)
