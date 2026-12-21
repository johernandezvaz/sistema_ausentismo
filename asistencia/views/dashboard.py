from django.shortcuts import render

from ..permisos import rol_requerido
from ..services.ausentismo import Ausentismo
from ..services.graficas import datos_graficas
from ..tutorial import debe_mostrarse, pasos_para
from .comunes import contexto_filtros, maximo_pct


@rol_requerido()
def dashboard(request):
    filtros, contexto = contexto_filtros(request)
    r = Ausentismo(filtros)
    top = r.top_personas()
    return render(
        request,
        "dashboard.html",
        {
            **contexto,
            "seccion": "dashboard",
            "r": r,
            "graficas": datos_graficas(r),
            "top": top,
            "max_top": maximo_pct(top),
            "max_depto": maximo_pct(r.departamentos),
            "max_turnos": maximo_pct(r.turnos),
            "tutorial": {
                "pasos": pasos_para(request.user),
                "abrir": debe_mostrarse(request.user) or "tutorial" in request.GET,
            },
        },
    )
