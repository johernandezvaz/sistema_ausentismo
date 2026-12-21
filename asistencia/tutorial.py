"""Tutorial guiado del dashboard: versión y textos de cada paso.

Para que el tour vuelva a salir a todos (p. ej. al agregar una pestaña), sube TUTORIAL_VERSION.
Cada paso resalta los elementos con data-tour="<ancla>"; sin ancla se muestra centrado.
Si el ancla no existe en la página (permisos o datos vacíos), el paso se salta.
"""

from .permisos import ADMIN, SUPERVISOR, rol_de

TUTORIAL_VERSION = 1

# Condiciones: quién ve cada paso
TODOS = "todos"
CAPTURAN = "capturan"  # admin y supervisor (incluye super admin)
ADMINS = "admins"  # rol admin (incluye super admin)
SUPERADMIN = "superadmin"

PASOS = [
    {
        "titulo": "Bienvenido al Dashboard de Asistencia",
        "texto": "Te muestro en un minuto dónde está cada cosa. Puedes omitirlo y volver a verlo cuando quieras.",
    },
    # Menú lateral, en el mismo orden que base.html
    {
        "ancla": "nav-dashboard",
        "menu": True,
        "titulo": "Dashboard",
        "texto": "Resumen del ausentismo del periodo: por departamento, tipo, turno y persona.",
    },
    {
        "ancla": "nav-empleados",
        "menu": True,
        "titulo": "Empleados",
        "texto": "Busca a una persona y revisa su calendario e historial de ausencias.",
    },
    {
        "ancla": "nav-departamentos",
        "menu": True,
        "titulo": "Departamentos",
        "texto": "Compara el % de ausentismo entre departamentos y turnos.",
        "texto_supervisor": "Compara el % de ausentismo entre departamentos y turnos. "
        "Solo ves los departamentos que tienes asignados.",
    },
    {
        "ancla": "nav-incidencias",
        "menu": True,
        "titulo": "Incidencias",
        "texto": "Lista de faltas, permisos, vacaciones e incapacidades registradas, con quién las capturó.",
    },
    {
        "ancla": "nav-captura",
        "menu": True,
        "para": CAPTURAN,
        "titulo": "Captura diaria",
        "texto": "Marca de una vez a quienes faltaron hoy en un departamento.",
    },
    {
        "ancla": "nav-importar",
        "menu": True,
        "para": SUPERADMIN,
        "titulo": "Importar",
        "texto": "Carga empleados o incidencias desde Excel usando las plantillas.",
    },
    {
        "ancla": "nav-reporte",
        "menu": True,
        "titulo": "Reporte",
        "texto": "Descarga en Excel el resumen, el detalle por persona y las incidencias del periodo.",
    },
    {
        "ancla": "nav-usuarios",
        "menu": True,
        "para": SUPERADMIN,
        "titulo": "Usuarios",
        "texto": "Da de alta cuentas, asigna roles y restablece contraseñas.",
    },
    {
        "ancla": "nav-catalogos",
        "menu": True,
        "para": ADMINS,
        "titulo": "Catálogos",
        "texto": "Departamentos, turnos, tipos de ausentismo, días inhábiles y límites del semáforo.",
    },
    # Elementos del dashboard
    {
        "ancla": "periodo",
        "titulo": "Periodo",
        "texto": "Elige este mes, el anterior, 90 días, el año o un rango personalizado.",
    },
    {
        "ancla": "filtros",
        "todos_los_elementos": True,
        "titulo": "Filtros",
        "texto": "Acota por departamento, tipo de ausentismo o turno. Los filtros activos aparecen como chips que puedes quitar.",
    },
    {
        "ancla": "kpis",
        "titulo": "Indicadores",
        "texto": "Ausentismo general, días de ausencia, personas con ausencias y el departamento con mayor %.",
    },
    {
        "ancla": "semaforo",
        "titulo": "Semáforo",
        "texto": "Verde: en meta. Ámbar: en vigilancia. Rojo: fuera de meta. Los límites los define RH.",
        "texto_admin": "Verde: en meta. Ámbar: en vigilancia. Rojo: fuera de meta. Los límites se configuran en Catálogos.",
    },
    {
        "ancla": "alternar",
        "titulo": "Gráfica o tabla",
        "texto": "Cambia cada tarjeta entre la gráfica y la tabla con los números exactos.",
    },
    {
        "ancla": "excel",
        "titulo": "Descargar reporte",
        "texto": "Baja a Excel lo que estás viendo, con los mismos filtros.",
    },
    {
        "ancla": "ver-tutorial",
        "menu": True,
        "titulo": "¿Lo quieres repasar?",
        "texto": "Vuelve a abrir este recorrido desde «Ver tutorial», aquí en tu menú.",
    },
]


def _aplica(para, usuario, rol):
    if para == SUPERADMIN:
        return usuario.is_superuser
    if para == ADMINS:
        return rol == ADMIN
    if para == CAPTURAN:
        return rol in (ADMIN, SUPERVISOR)
    return rol is not None


def pasos_para(usuario):
    """Pasos que corresponden al rol, con el texto ya elegido."""
    rol = rol_de(usuario)
    pasos = []
    for paso in PASOS:
        if not _aplica(paso.get("para", TODOS), usuario, rol):
            continue
        texto = paso["texto"]
        if rol == ADMIN and "texto_admin" in paso:
            texto = paso["texto_admin"]
        elif rol == SUPERVISOR and "texto_supervisor" in paso:
            texto = paso["texto_supervisor"]
        pasos.append(
            {
                "ancla": paso.get("ancla", ""),
                "titulo": paso["titulo"],
                "texto": texto,
                "menu": paso.get("menu", False),
                "todos": paso.get("todos_los_elementos", False),
            }
        )
    return pasos


def debe_mostrarse(usuario):
    """Sale solo si ya no hay contraseña temporal y no ha visto la versión actual.

    Un superusuario sin perfil no tiene dónde guardarlo: no sale solo, pero puede abrirlo desde el menú.
    """
    perfil = getattr(usuario, "perfil", None)
    if perfil is None or perfil.debe_cambiar_contrasena:
        return False
    return (perfil.tutorial_version_vista or 0) < TUTORIAL_VERSION


def marcar_visto(usuario):
    from .models import PerfilUsuario

    return PerfilUsuario.objects.filter(usuario=usuario).update(tutorial_version_vista=TUTORIAL_VERSION)
