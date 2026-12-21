from django.http import HttpResponse
from django.shortcuts import render

from ..permisos import rol_requerido
from ..services.ausentismo import Ausentismo
from ..services.filtros import leer_filtros
from ..services.reporte import crear_reporte
from .comunes import XLSX, contexto_filtros


@rol_requerido()
def reporte(request):
    filtros, contexto = contexto_filtros(request)
    r = Ausentismo(filtros)
    return render(
        request, "reporte.html", {**contexto, "seccion": "reporte", "r": r}
    )


@rol_requerido()
def excel(request):
    filtros = leer_filtros(request.GET, request.deptos)
    respuesta = HttpResponse(content_type=XLSX)
    nombre = f"ausentismo_{filtros.desde:%Y%m%d}_{filtros.hasta:%Y%m%d}.xlsx"
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
    crear_reporte(filtros).save(respuesta)
    return respuesta
