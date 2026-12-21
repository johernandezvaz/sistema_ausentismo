from dataclasses import dataclass

from django.db import transaction
from django.db.models import Q

from ..models import Asignacion, Empleado, Incidencia, TipoAusentismo
from .calendario import Calendario


@dataclass
class FilaCaptura:
    empleado: Empleado
    incidencia: Incidencia | None = None

    @property
    def bloqueada(self):
        """Las incidencias de varios días se editan desde su propio formulario."""
        inc = self.incidencia
        return bool(inc and inc.fecha_inicio != inc.fecha_fin)

    @property
    def version(self):
        """Identifica el estado mostrado, para detectar cambios de otra persona."""
        inc = self.incidencia
        return f"{inc.pk}-{inc.actualizado.timestamp()}" if inc else ""


def filas_captura(departamento, fecha, cal=None):
    """Empleados del departamento que laboran ese día y cuántos descansan."""
    cal = cal or Calendario()
    asignaciones = (
        Asignacion.objects.filter(
            Q(hasta__isnull=True) | Q(hasta__gte=fecha),
            Q(empleado__fecha_baja__isnull=True) | Q(empleado__fecha_baja__gte=fecha),
            departamento=departamento,
            desde__lte=fecha,
            empleado__fecha_ingreso__lte=fecha,
        )
        .select_related("empleado")
        .order_by("empleado__nombre")
    )
    laboran = [a.empleado for a in asignaciones if cal.labora(a.turno_id, fecha)]
    incidencias = {
        i.empleado_id: i
        for i in Incidencia.objects.filter(
            empleado__in=laboran, fecha_inicio__lte=fecha, fecha_fin__gte=fecha
        ).select_related("tipo")
    }
    return [FilaCaptura(e, incidencias.get(e.pk)) for e in laboran], len(asignaciones) - len(laboran)


@transaction.atomic
def guardar_captura(departamento, fecha, datos, usuario):
    """Aplica la captura del día. Devuelve (incidencias marcadas, nombres en conflicto)."""
    cal = Calendario()
    filas, _ = filas_captura(departamento, fecha, cal)
    # Serializa capturas simultáneas del mismo departamento
    list(Empleado.objects.select_for_update().filter(pk__in=[f.empleado.pk for f in filas]).order_by("pk"))
    filas, _ = filas_captura(departamento, fecha, cal)
    tipos = {str(t.pk): t for t in TipoAusentismo.objects.all()}
    marcadas, conflictos = 0, []
    for fila in filas:
        pk, inc = fila.empleado.pk, fila.incidencia
        if f"tipo_{pk}" not in datos:
            continue
        # La fila cambió desde que se abrió la pantalla
        if datos.get(f"previa_{pk}", "") != fila.version:
            conflictos.append(fila.empleado.nombre)
            continue
        if fila.bloqueada:
            continue
        tipo = tipos.get(datos[f"tipo_{pk}"])
        comentario = datos.get(f"comentario_{pk}", "").strip()[:255]
        if not tipo:
            if inc:
                inc.delete()
            continue
        marcadas += 1
        if inc and (inc.tipo_id, inc.comentario) == (tipo.pk, comentario):
            continue
        inc = inc or Incidencia(
            empleado=fila.empleado, fecha_inicio=fecha, fecha_fin=fecha, registrado_por=usuario
        )
        inc.tipo, inc.comentario = tipo, comentario
        inc.save(cal=cal)
    return marcadas, conflictos
