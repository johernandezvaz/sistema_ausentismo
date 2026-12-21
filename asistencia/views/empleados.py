from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render

from ..permisos import ADMIN, SUPERVISOR, rol_requerido
from ..services import empleados as servicio
from ..services import incidencias
from ..services.ausentismo import Ausentismo
from .comunes import contexto_filtros, maximo_pct, ordenar, paginar

CAMPOS = {"nombre", "departamento", "programados", "ausencias", "eventos", "pct"}


@rol_requerido()
def lista(request):
    filtros, contexto = contexto_filtros(request)
    q = request.GET.get("q", "").strip()
    personas = Ausentismo(filtros).personas
    if q:
        palabras = q.casefold().split()
        personas = [p for p in personas if all(w in f"{p.numero} {p.nombre}".casefold() for w in palabras)]
    personas, orden = ordenar(request, personas, CAMPOS, "nombre")
    return render(
        request,
        "empleados/lista.html",
        {
            **contexto,
            "seccion": "empleados",
            "q": q,
            "orden": orden,
            "pagina": paginar(request, personas),
            "maximo": maximo_pct(personas),
        },
    )


@rol_requerido()
def detalle(request, pk):
    empleado = get_object_or_404(
        servicio.visibles(request.deptos).select_related("departamento", "turno"), pk=pk
    )
    filtros, contexto = contexto_filtros(request)
    filtros.departamento = None
    r = Ausentismo(filtros, empleado)
    meses, tipos_calendario = servicio.calendario_periodo(empleado, filtros)
    historial = (
        incidencias.visibles(request.deptos)
        .filter(empleado=empleado, fecha_inicio__lte=filtros.hasta, fecha_fin__gte=filtros.desde)
        .select_related("tipo", "registrado_por", "empleado")
        .prefetch_related("detalle")
    )
    if filtros.tipo:
        historial = historial.filter(tipo=filtros.tipo)
    historial = list(historial)
    for inc in historial:
        inc.editable = incidencias.es_editable(inc, request.deptos)
    return render(
        request,
        "empleados/detalle.html",
        {
            **contexto,
            "seccion": "empleados",
            "empleado": empleado,
            "r": r,
            "persona": r.personas[0] if r.personas else None,
            "meses": meses,
            "tipos_calendario": tipos_calendario,
            "historial": historial,
            "asignaciones": empleado.asignaciones.select_related("departamento", "turno").order_by("-desde"),
        },
    )


@rol_requerido(ADMIN, SUPERVISOR)
def buscar(request):
    encontrados = servicio.buscar(request.deptos, request.GET.get("q", "")[:80])
    return JsonResponse(
        {
            "resultados": [
                {
                    "id": e.pk,
                    "texto": str(e),
                    "detalle": e.departamento.nombre + ("" if e.activo else " · baja"),
                }
                for e in encontrados
            ]
        }
    )
