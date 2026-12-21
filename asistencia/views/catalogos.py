"""Catálogos: altas, cambios y bajas de lo que usan los cálculos (solo rol admin)."""

from dataclasses import dataclass

from django.contrib import messages
from django.db.models import ProtectedError, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import catalogos as formas
from ..models import Configuracion, Departamento, DiaInhabil, Empleado, TipoAusentismo, Turno
from ..permisos import ADMIN, rol_requerido
from .comunes import paginar


@dataclass(frozen=True)
class Catalogo:
    clave: str
    titulo: str
    singular: str
    modelo: type
    form: type
    busqueda: tuple = ()
    relacionados: tuple = ()


CATALOGOS = {
    c.clave: c
    for c in (
        Catalogo(
            "departamentos", "Departamentos", "departamento", Departamento, formas.DepartamentoForm,
            ("clave", "nombre"),
        ),
        Catalogo("turnos", "Turnos", "turno", Turno, formas.TurnoForm, ("clave", "nombre")),
        Catalogo(
            "empleados", "Empleados", "empleado", Empleado, formas.EmpleadoForm,
            ("numero", "nombre", "puesto"), ("departamento", "turno"),
        ),
        Catalogo(
            "tipos", "Tipos de ausentismo", "tipo de ausentismo", TipoAusentismo, formas.TipoAusentismoForm,
            ("clave", "nombre"),
        ),
        Catalogo("dias-inhabiles", "Días inhábiles", "día inhábil", DiaInhabil, formas.DiaInhabilForm, ("descripcion",)),
    )
}


def _catalogo(clave):
    try:
        return CATALOGOS[clave]
    except KeyError:
        raise Http404 from None


def _contexto(catalogo=None, **extra):
    return {"seccion": "catalogos", "catalogos": CATALOGOS.values(), "catalogo": catalogo, **extra}


@rol_requerido(ADMIN)
def inicio(request):
    return redirect("catalogo", "departamentos")


@rol_requerido(ADMIN)
def lista(request, clave):
    catalogo = _catalogo(clave)
    q = request.GET.get("q", "").strip()
    qs = catalogo.modelo.objects.select_related(*catalogo.relacionados)
    for palabra in q.split():
        filtro = Q()
        for campo in catalogo.busqueda:
            filtro |= Q(**{f"{campo}__icontains": palabra})
        qs = qs.filter(filtro)
    return render(
        request,
        f"catalogos/tabla_{clave.replace('-', '_')}.html",
        _contexto(catalogo, q=q, pagina=paginar(request, qs)),
    )


@rol_requerido(ADMIN)
def editar(request, clave, pk=None):
    catalogo = _catalogo(clave)
    objeto = get_object_or_404(catalogo.modelo, pk=pk) if pk else catalogo.modelo()
    form = catalogo.form(request.POST or None, instance=objeto)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{catalogo.singular.capitalize()} guardado · {objeto}")
        return redirect("catalogo", clave)
    extra = {}
    if clave == "empleados" and objeto.pk:
        extra["historial"] = objeto.asignaciones.select_related("departamento", "turno").order_by("-desde")
    return render(request, "catalogos/formulario.html", _contexto(catalogo, form=form, objeto=objeto, **extra))


@rol_requerido(ADMIN)
@require_POST
def eliminar(request, clave, pk):
    catalogo = _catalogo(clave)
    objeto = get_object_or_404(catalogo.modelo, pk=pk)
    texto = str(objeto)
    try:
        objeto.delete()
    except ProtectedError:
        messages.error(
            request, f"No se puede eliminar «{texto}»: tiene registros que dependen de él. Mejor desactívalo."
        )
    else:
        messages.success(request, f"{catalogo.singular.capitalize()} eliminado · {texto}")
    return redirect("catalogo", clave)


@rol_requerido(ADMIN)
def configuracion(request):
    form = formas.ConfiguracionForm(request.POST or None, instance=Configuracion.actual())
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Configuración guardada")
        return redirect("catalogo_configuracion")
    return render(request, "catalogos/formulario.html", _contexto(form=form, es_configuracion=True))
