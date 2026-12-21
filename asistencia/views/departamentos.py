from django.shortcuts import get_object_or_404, render

from ..permisos import departamentos_para, rol_requerido
from ..services.ausentismo import Ausentismo
from ..services.graficas import datos_graficas
from .comunes import contexto_filtros, maximo_pct, ordenar, paginar

CAMPOS = {"nombre", "plantilla", "programados", "ausencias", "pct", "del_total"}
CAMPOS_PERSONAS = {"nombre", "departamento", "programados", "ausencias", "eventos", "pct"}


@rol_requerido()
def lista(request):
    filtros, contexto = contexto_filtros(request)
    r = Ausentismo(filtros)
    filas, orden = ordenar(request, r.departamentos, CAMPOS, "-pct")
    return render(
        request,
        "departamentos/lista.html",
        {**contexto, "seccion": "departamentos", "r": r, "filas": filas, "orden": orden, "maximo": maximo_pct(filas)},
    )


@rol_requerido()
def detalle(request, pk):
    departamento = get_object_or_404(departamentos_para(request), pk=pk)
    filtros, contexto = contexto_filtros(request)
    filtros.departamento = departamento
    r = Ausentismo(filtros)
    personas, orden = ordenar(request, r.personas, CAMPOS_PERSONAS, "-ausencias")
    return render(
        request,
        "departamentos/detalle.html",
        {
            **contexto,
            "seccion": "departamentos",
            "departamento": departamento,
            "r": r,
            "graficas": datos_graficas(r),
            "orden": orden,
            "pagina": paginar(request, personas),
            "maximo": maximo_pct(personas),
            "max_turnos": maximo_pct(r.turnos),
        },
    )
