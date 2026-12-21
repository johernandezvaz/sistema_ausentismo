from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied

from .models import Departamento, PerfilUsuario

ADMIN, SUPERVISOR, CONSULTA = PerfilUsuario.Rol.values
GRUPO_ADMIN = "RH (admin)"


def rol_de(usuario):
    if usuario.is_superuser:
        return ADMIN
    perfil = getattr(usuario, "perfil", None)
    return perfil.rol if perfil else None


def departamentos_visibles(usuario):
    """Ids de los departamentos del supervisor; None significa todos."""
    if rol_de(usuario) != SUPERVISOR:
        return None
    return list(usuario.perfil.departamentos.values_list("pk", flat=True))


def rol_requerido(*roles):
    """Exige sesión y alguno de los roles; sin roles basta con tener uno asignado."""

    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            rol = rol_de(request.user)
            if rol is None or (roles and rol not in roles):
                raise PermissionDenied
            request.deptos = departamentos_visibles(request.user)
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador


def superadmin_requerido(vista):
    """Solo superusuarios: administran usuarios e importan datos."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def debe_cambiar_contrasena(usuario):
    perfil = getattr(usuario, "perfil", None) if usuario.is_authenticated else None
    return bool(perfil and perfil.debe_cambiar_contrasena)


def departamentos_para(request):
    """Departamentos que el usuario puede elegir en filtros y captura."""
    deptos = Departamento.objects.all()
    return deptos if request.deptos is None else deptos.filter(pk__in=request.deptos)


def sincronizar_acceso_admin(usuario):
    """El rol admin entra al admin de Django, sin administrar usuarios."""
    perfil = PerfilUsuario.objects.filter(usuario=usuario).first()
    es_admin = bool(perfil and perfil.rol == ADMIN)
    grupo, _ = Group.objects.get_or_create(name=GRUPO_ADMIN)
    if es_admin:
        grupo.permissions.set(
            Permission.objects.filter(content_type__app_label="asistencia").exclude(
                content_type__model="perfilusuario"
            )
        )
        usuario.groups.add(grupo)
    else:
        usuario.groups.remove(grupo)
    type(usuario).objects.filter(pk=usuario.pk).update(is_staff=es_admin or usuario.is_superuser)


def contexto(request):
    """Variables de rol para los templates."""
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return {}
    rol = rol_de(usuario)
    return {
        "rol": rol,
        "rol_nombre": "Super admin"
        if usuario.is_superuser
        else PerfilUsuario.Rol(rol).label
        if rol
        else "Sin rol",
        "puede_capturar": rol in (ADMIN, SUPERVISOR),
        "es_admin": rol == ADMIN,
        "es_superadmin": usuario.is_superuser,
    }
