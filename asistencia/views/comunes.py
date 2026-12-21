from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

from ..models import TipoAusentismo, Turno
from ..permisos import departamentos_para
from ..services.filtros import leer_filtros

POR_PAGINA = 25
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

CAMPOS_FILA = {
    "nombre": lambda f: f.nombre.casefold(),
    "departamento": lambda f: f.departamento.casefold(),
    "plantilla": lambda f: f.plantilla,
    "programados": lambda f: f.programados,
    "ausencias": lambda f: f.ausencias,
    "eventos": lambda f: f.eventos,
    "pct": lambda f: -1 if f.pct is None else f.pct,
    "del_total": lambda f: f.pct_del_total or 0,
}


def contexto_filtros(request, **opciones):
    """Filtros de la URL y las opciones de sus controles."""
    filtros = leer_filtros(request.GET, request.deptos, **opciones)
    return filtros, {
        "filtros": filtros,
        "departamentos_opciones": departamentos_para(request),
        "tipos_opciones": TipoAusentismo.objects.all(),
        "turnos_opciones": Turno.objects.all(),
    }


def ordenar(request, filas, campos, defecto):
    """Ordena en memoria según ?orden=campo o -campo."""
    orden = request.GET.get("orden", "")
    if orden.lstrip("-") not in campos:
        orden = defecto
    return sorted(filas, key=CAMPOS_FILA[orden.lstrip("-")], reverse=orden.startswith("-")), orden


def paginar(request, elementos, por_pagina=POR_PAGINA):
    return Paginator(elementos, por_pagina).get_page(request.GET.get("pagina"))


def maximo_pct(filas):
    return max((f.pct or 0 for f in filas), default=0)


def ir_a_siguiente(request, defecto):
    """Regresa a ?next= solo si apunta a este mismo sitio."""
    destino = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(destino, {request.get_host()}, request.is_secure()):
        return redirect(destino)
    return redirect(defecto)
