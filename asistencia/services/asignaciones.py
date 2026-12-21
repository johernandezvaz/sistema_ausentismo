from django.utils import timezone

from ..models import Asignacion
from .calendario import UN_DIA
from .incidencias import recalcular


def sincronizar(empleado, previo=None, vigente_desde=None, cal=None):
    """Mantiene el historial de departamento/turno y recalcula las incidencias afectadas."""
    historial = list(empleado.asignaciones.order_by("desde"))
    if not historial:
        _crear(empleado, empleado.fecha_ingreso)
        return

    cambio = previo and (previo["fecha_ingreso"], previo["fecha_baja"]) != (
        empleado.fecha_ingreso,
        empleado.fecha_baja,
    )
    historial = _ajustar_ingreso(empleado, historial)
    actual = historial[-1]
    es_mismo = _destino(actual) == _destino(empleado)

    if not es_mismo:
        _reasignar(empleado, historial, vigente_desde or timezone.localdate())
        cambio = True
    elif vigente_desde and len(historial) > 1 and vigente_desde != actual.desde:
        # Corrección de la fecha del último cambio
        actual.delete()
        _reasignar(empleado, historial[:-1], vigente_desde)
        cambio = True

    if cambio:
        recalcular(empleado.incidencias.all(), cal)


def _destino(obj):
    return obj.departamento_id, obj.turno_id


def _crear(empleado, desde):
    Asignacion.objects.create(
        empleado=empleado, departamento_id=empleado.departamento_id, turno_id=empleado.turno_id, desde=desde
    )


def _ajustar_ingreso(empleado, historial):
    """El primer tramo empieza siempre en la fecha de ingreso."""
    ingreso = empleado.fecha_ingreso
    vigentes = [a for a in historial if a.hasta is None or a.hasta >= ingreso]
    for asig in historial:
        if asig not in vigentes:
            asig.delete()
    if vigentes[0].desde != ingreso:
        vigentes[0].desde = ingreso
        vigentes[0].save()
    return vigentes


def _reasignar(empleado, historial, desde):
    """Reemplaza el historial a partir de `desde` con el departamento y turno actuales."""
    for asig in historial:
        if asig.desde >= desde:
            asig.delete()
    anteriores = [a for a in historial if a.desde < desde]
    if not anteriores:
        _crear(empleado, empleado.fecha_ingreso)
        return
    ultima = anteriores[-1]
    es_mismo = _destino(ultima) == _destino(empleado)
    ultima.hasta = None if es_mismo else desde - UN_DIA
    ultima.save()
    if not es_mismo:
        _crear(empleado, desde)
