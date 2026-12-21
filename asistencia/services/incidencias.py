from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef, Q

from ..models import Incidencia, IncidenciaDia
from .calendario import Calendario, dias_laborables

MAX_DIAS_RANGO = 730


def buscar_traslape(empleado_id, inicio, fin, excluir=None):
    return (
        Incidencia.objects.filter(empleado_id=empleado_id, fecha_inicio__lte=fin, fecha_fin__gte=inicio)
        .exclude(pk=excluir)
        .select_related("tipo")
        .first()
    )


def validar(incidencia, cal=None):
    """Valida rango, vigencia del empleado, traslapes y que haya días laborables."""
    emp, inicio, fin = incidencia.empleado, incidencia.fecha_inicio, incidencia.fecha_fin
    if fin < inicio:
        raise ValidationError({"fecha_fin": "La fecha fin no puede ser anterior a la fecha inicio."})
    if (fin - inicio).days >= MAX_DIAS_RANGO:
        raise ValidationError({"fecha_fin": f"El rango no puede exceder {MAX_DIAS_RANGO} días."})
    if inicio < emp.fecha_ingreso:
        raise ValidationError({"fecha_inicio": f"El empleado ingresó el {emp.fecha_ingreso:%d/%m/%Y}."})
    if emp.fecha_baja and fin > emp.fecha_baja:
        raise ValidationError({"fecha_fin": f"El empleado causó baja el {emp.fecha_baja:%d/%m/%Y}."})
    otra = buscar_traslape(emp.pk, inicio, fin, incidencia.pk)
    if otra:
        raise ValidationError({"fecha_inicio": f"Se traslapa con otra incidencia: {otra.tipo}, {otra.rango}."})
    if not dias_laborables(emp, inicio, fin, cal):
        raise ValidationError({"fecha_inicio": "El rango no tiene días laborables para el turno del empleado."})


def _filas(incidencia, cal):
    dias = dias_laborables(incidencia.empleado, incidencia.fecha_inicio, incidencia.fecha_fin, cal)
    return [
        IncidenciaDia(
            empleado_id=incidencia.empleado_id,
            fecha=fecha,
            tipo_id=incidencia.tipo_id,
            incidencia=incidencia,
            departamento_id=departamento,
            turno_id=turno,
        )
        for fecha, departamento, turno in dias
    ]


def generar_dias(incidencia, cal=None):
    """Regenera las filas por día y actualiza el total de días."""
    filas = _filas(incidencia, cal or Calendario())
    incidencia.detalle.all().delete()
    IncidenciaDia.objects.bulk_create(filas)
    incidencia.dias = len(filas)
    Incidencia.objects.filter(pk=incidencia.pk).update(dias=incidencia.dias)


@transaction.atomic
def recalcular(incidencias, cal=None):
    """Regenera en bloque los días cuando cambia el calendario, el turno o la vigencia."""
    incidencias = list(incidencias.select_related("empleado").prefetch_related("empleado__asignaciones"))
    if not incidencias:
        return
    cal = cal or Calendario()
    filas = []
    for inc in incidencias:
        nuevas = _filas(inc, cal)
        inc.dias = len(nuevas)
        filas += nuevas
    IncidenciaDia.objects.filter(incidencia__in=[i.pk for i in incidencias]).delete()
    IncidenciaDia.objects.bulk_create(filas, batch_size=2000)
    Incidencia.objects.bulk_update(incidencias, ["dias"], batch_size=1000)


def visibles(departamentos):
    """Incidencias con días en los departamentos dados (None = todos)."""
    if departamentos is None:
        return Incidencia.objects.all()
    en_depto = IncidenciaDia.objects.filter(incidencia=OuterRef("pk"), departamento__in=departamentos)
    return Incidencia.objects.filter(Exists(en_depto) | Q(dias=0, empleado__departamento__in=departamentos))


def es_editable(incidencia, departamentos):
    """Un supervisor solo modifica incidencias que caen por completo en sus departamentos."""
    if departamentos is None:
        return True
    deptos = {d.departamento_id for d in incidencia.detalle.all()} or {incidencia.empleado.departamento_id}
    return deptos <= set(departamentos)
