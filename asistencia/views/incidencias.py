from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Exists, OuterRef, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from ..forms.incidencia import IncidenciaForm
from ..models import Incidencia, IncidenciaDia
from ..permisos import ADMIN, SUPERVISOR, rol_requerido
from ..services import empleados
from ..services import incidencias as servicio
from ..services.calendario import dias_laborables
from .comunes import contexto_filtros, ir_a_siguiente, paginar


@rol_requerido()
def lista(request):
    # Incluye incidencias futuras del mes, p. ej. vacaciones programadas
    filtros, contexto = contexto_filtros(request, hasta_hoy=False)
    q = request.GET.get("q", "").strip()
    qs = servicio.visibles(filtros.departamentos).filter(
        fecha_inicio__lte=filtros.hasta, fecha_fin__gte=filtros.desde
    )
    if filtros.tipo:
        qs = qs.filter(tipo=filtros.tipo)
    if filtros.turno:
        qs = qs.filter(Exists(IncidenciaDia.objects.filter(incidencia=OuterRef("pk"), turno=filtros.turno)))
    for palabra in q.split():
        qs = qs.filter(Q(empleado__nombre__icontains=palabra) | Q(empleado__numero__icontains=palabra))
    qs = qs.select_related("empleado__departamento", "tipo", "registrado_por").prefetch_related(
        "detalle__departamento"
    )
    pagina = paginar(request, qs)
    for inc in pagina:
        inc.editable = servicio.es_editable(inc, request.deptos)
        inc.departamentos = sorted({d.departamento.nombre for d in inc.detalle.all()})
    return render(
        request, "incidencias/lista.html", {**contexto, "seccion": "incidencias", "q": q, "pagina": pagina}
    )


@rol_requerido(ADMIN, SUPERVISOR)
def editar(request, pk=None):
    incidencia = _editable(request, pk) if pk else Incidencia(registrado_por=request.user)
    inicial = {}
    if not pk and request.GET.get("empleado", "").isdecimal():
        inicial["empleado"] = request.GET["empleado"]
    form = IncidenciaForm(
        request.POST or None, instance=incidencia, initial=inicial, departamentos=request.deptos
    )
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError:
            form.add_error(None, "Alguien acaba de registrar una incidencia en esas fechas. Revisa y vuelve a guardar.")
        else:
            messages.success(request, f"Incidencia guardada · {_dias(incidencia.dias)}")
            return ir_a_siguiente(request, "incidencias")
    return render(
        request,
        "incidencias/formulario.html",
        {
            "seccion": "incidencias",
            "form": form,
            "incidencia": incidencia,
            "empleado": _empleado_elegido(request, form),
            "siguiente": request.POST.get("next") or request.GET.get("next", ""),
        },
    )


@rol_requerido(ADMIN, SUPERVISOR)
@require_POST
def eliminar(request, pk):
    incidencia = _editable(request, pk)
    texto = str(incidencia)
    incidencia.delete()
    messages.success(request, f"Incidencia eliminada · {texto}")
    return ir_a_siguiente(request, "incidencias")


@rol_requerido(ADMIN, SUPERVISOR)
def contar_dias(request):
    """Días laborables del rango y el motivo si no se puede registrar."""
    datos = request.GET
    try:
        inicio, fin = parse_date(datos.get("inicio", "")), parse_date(datos.get("fin", ""))
    except ValueError:
        inicio = fin = None
    pk = datos.get("empleado", "")
    if not (inicio and fin and pk.isdecimal()):
        return JsonResponse({"dias": None})
    empleado = get_object_or_404(empleados.visibles(request.deptos), pk=pk)
    actual = datos.get("incidencia", "")
    incidencia = Incidencia(
        pk=int(actual) if actual.isdecimal() else None, empleado=empleado, fecha_inicio=inicio, fecha_fin=fin
    )
    try:
        servicio.validar(incidencia)
    except ValidationError as e:
        return JsonResponse({"dias": None, "error": " ".join(e.messages)})
    return JsonResponse({"dias": len(dias_laborables(empleado, inicio, fin))})


def _editable(request, pk):
    qs = servicio.visibles(request.deptos).select_related("empleado", "tipo").prefetch_related("detalle")
    incidencia = get_object_or_404(qs, pk=pk)
    if not servicio.es_editable(incidencia, request.deptos):
        raise PermissionDenied
    return incidencia


def _empleado_elegido(request, form):
    valor = form["empleado"].value()
    if not valor or not str(valor).isdecimal():
        return None
    return empleados.visibles(request.deptos).filter(pk=valor).first()


def _dias(n):
    return f"{n} día{'' if n == 1 else 's'} laborable{'' if n == 1 else 's'}"
